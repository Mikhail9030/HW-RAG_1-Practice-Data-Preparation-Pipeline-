from __future__ import annotations

import logging
import re

from rag_prep.config import CleaningConfig
from rag_prep.models import CleanedElement, ParsedElement, PipelineDiagnostics

logger = logging.getLogger("rag_prep.cleaner")


class TextCleaner:
    CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b\ufeff\ufffd]")
    HYPHEN_BREAK_RE = re.compile(r"([А-Яа-яЁёA-Za-z])-\s*\n\s*([А-Яа-яЁёA-Za-z])")
    OCR_GARBAGE_RE = re.compile(r"[|~^`]{2,}|[_=]{4,}")
    MULTI_SPACE_RE = re.compile(r"[ \t]+")
    MULTI_NEWLINE_RE = re.compile(r"\n{3,}")

    def __init__(self, config: CleaningConfig) -> None:
        self.config = config
        self.boilerplate_regexes = [
            re.compile(pattern) for pattern in config.boilerplate_patterns
        ]

    def clean_all(
        self, elements: list[ParsedElement], diagnostics: PipelineDiagnostics
    ) -> list[CleanedElement]:
        cleaned: list[CleanedElement] = []

        for el in elements:
            cleaned_text, noise_ratio = self._clean_text(el.text)
            quality_score = self._compute_quality_score(cleaned_text, noise_ratio)

            if len(cleaned_text) < self.config.min_chars or quality_score < self.config.min_quality_score:
                diagnostics.dropped_low_quality += 1
                logger.info(
                    "Отброшен фрагмент из %s (section=%s, len=%d, quality=%.2f)",
                    el.source,
                    el.section,
                    len(cleaned_text),
                    quality_score,
                )
                continue

            cleaned.append(
                CleanedElement(
                    text=cleaned_text,
                    source=el.source,
                    file_type=el.file_type,
                    source_hash=el.source_hash,
                    section=el.section,
                    hierarchy=el.hierarchy,
                    page_number=el.page_number,
                    element_type=el.element_type,
                    quality_score=round(quality_score, 4),
                    noise_ratio=round(noise_ratio, 4),
                    lineage_stages=[*el.lineage_stages, "cleaned"],
                )
            )

        return cleaned

    def _clean_text(self, text: str) -> tuple[str, float]:
        original_len = max(len(text), 1)
        text = text.replace("\r\n", "\n").replace("\r", "\n")

        # Удаляем управляющие символы и характерный OCR-мусор
        text = self.CONTROL_CHARS_RE.sub("", text)
        text = self.OCR_GARBAGE_RE.sub(" ", text)

        # Склеиваем слова, разорванные переносом строки при верстке/OCR
        text = self.HYPHEN_BREAK_RE.sub(r"\1\2", text)

        cleaned_lines: list[str] = []
        for raw_line in text.splitlines():
            line = self.MULTI_SPACE_RE.sub(" ", raw_line).strip()
            if not line:
                cleaned_lines.append("")
                continue

            if self.config.remove_boilerplate and any(
                rx.match(line) for rx in self.boilerplate_regexes
            ):
                continue

            cleaned_lines.append(line)

        result = "\n".join(cleaned_lines)
        result = self.MULTI_NEWLINE_RE.sub("\n\n", result).strip()

        removed_chars = max(0, original_len - len(result))
        noise_ratio = min(1.0, removed_chars / original_len)
        return result, noise_ratio

    def _compute_quality_score(self, text: str, noise_ratio: float) -> float:
        if not text:
            return 0.0

        valid_chars = sum(1 for ch in text if ch.isalnum() or ch.isspace() or ch in ".,:;!?()-/\"'")
        valid_ratio = valid_chars / len(text)

        tokens = re.findall(r"\w+", text.lower())
        if not tokens:
            return 0.0
        lexical_diversity = min(1.0, (len(set(tokens)) / len(tokens)) * 1.4)

        score = 0.50 * valid_ratio + 0.35 * lexical_diversity + 0.15 * (1.0 - noise_ratio)
        return max(0.0, min(1.0, score))