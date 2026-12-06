from __future__ import annotations

import logging
import re
import unicodedata

from rag_prep.config import NormalizationConfig
from rag_prep.models import CleanedElement, NormalizedElement
from rag_prep.utils import sha256_text

logger = logging.getLogger("rag_prep.normalizer")


class TextNormalizer:
    SENTENCE_SPLIT_RE = re.compile(r"[.!?]+(?:\s+|$)")
    WORD_TOKEN_RE = re.compile(r"\b\w+(?:[-./]\w+)*\b")

    def __init__(self, config: NormalizationConfig) -> None:
        self.config = config
        self._nlp = self._init_spacy() if config.use_spacy else None

    def _init_spacy(self):
        try:
            import spacy

            nlp = spacy.blank("xx")
            nlp.add_pipe("sentencizer")
            logger.info("Инициализирован spaCy sentencizer для нормализации")
            return nlp
        except Exception as exc:
            logger.warning("spaCy недоступен (%s), используется встроенный анализатор", exc)
            return None

    def normalize_all(self, elements: list[CleanedElement]) -> list[NormalizedElement]:
        normalized: list[NormalizedElement] = []

        for el in elements:
            norm_text = unicodedata.normalize(self.config.unicode_form, el.text)
            norm_text = norm_text.replace("\r\n", "\n").replace("\r", "\n").strip()

            if self.config.lowercase:
                norm_text = norm_text.lower()

            stats = self._compute_token_stats(norm_text)
            content_hash = sha256_text(norm_text)

            normalized.append(
                NormalizedElement(
                    text=norm_text,
                    source=el.source,
                    file_type=el.file_type,
                    source_hash=el.source_hash,
                    content_hash=content_hash,
                    section=el.section,
                    hierarchy=el.hierarchy,
                    page_number=el.page_number,
                    element_type=el.element_type,
                    quality_score=el.quality_score,
                    noise_ratio=el.noise_ratio,
                    token_stats=stats,
                    lineage_stages=[*el.lineage_stages, "normalized"],
                )
            )

        return normalized

    def _compute_token_stats(self, text: str) -> dict[str, int]:
        if self._nlp is not None:
            doc = self._nlp(text)
            words = [t.text for t in doc if not t.is_space and not t.is_punct]
            sentences = list(doc.sents)
            return {
                "char_count": len(text),
                "word_count": len(words),
                "sentence_count": max(1, len(sentences)),
            }

        words = self.WORD_TOKEN_RE.findall(text)
        sentences = [s for s in self.SENTENCE_SPLIT_RE.split(text) if s.strip()]
        return {
            "char_count": len(text),
            "word_count": len(words),
            "sentence_count": max(1, len(sentences)),
        }