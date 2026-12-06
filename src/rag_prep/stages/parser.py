from __future__ import annotations

import csv
import io
import json
import logging
import re
from typing import Any

from rag_prep.models import ParsedElement, PipelineDiagnostics, RawDocument

logger = logging.getLogger("rag_prep.parser")


class DocumentParser:
    def parse_all(
        self, raw_docs: list[RawDocument], diagnostics: PipelineDiagnostics
    ) -> list[ParsedElement]:
        parsed_elements: list[ParsedElement] = []

        for doc in raw_docs:
            try:
                elements = self._parse_single(doc)
                parsed_elements.extend(elements)
                logger.info("Распарсен %s -> %d секций/элементов", doc.source, len(elements))
            except Exception as exc:
                err_msg = f"{type(exc).__name__}: {exc}"
                logger.error("Ошибка парсинга файла %s: %s", doc.source, err_msg)
                diagnostics.parse_errors.append(
                    {"source": doc.source, "file_type": doc.file_type, "error": err_msg}
                )

        diagnostics.elements_parsed = len(parsed_elements)
        return parsed_elements

    def _parse_single(self, doc: RawDocument) -> list[ParsedElement]:
        ftype = doc.file_type.lower()
        if ftype in {"txt", "md"}:
            return self._parse_text_or_markdown(doc)
        if ftype in {"html", "htm"}:
            return self._parse_html(doc)
        if ftype == "json":
            return self._parse_json(doc)
        if ftype == "csv":
            return self._parse_csv(doc)
        if ftype == "pdf":
            return self._parse_pdf(doc)
        raise ValueError(f"Неизвестный тип файла для парсинга: {ftype}")

    def _decode_text(self, raw_bytes: bytes) -> str:
        for encoding in ("utf-8-sig", "utf-8", "cp1251"):
            try:
                return raw_bytes.decode(encoding)
            except UnicodeDecodeError:
                continue
        return raw_bytes.decode("utf-8", errors="replace")

    def _parse_text_or_markdown(self, doc: RawDocument) -> list[ParsedElement]:
        text = self._decode_text(doc.raw_bytes)
        lines = text.splitlines()

        elements: list[ParsedElement] = []
        current_hierarchy: list[str] = []
        buffer: list[str] = []

        def flush_buffer() -> None:
            if not buffer:
                return
            block = "\n".join(buffer).strip()
            if block:
                section = current_hierarchy[-1] if current_hierarchy else "general"
                elements.append(
                    ParsedElement(
                        text=block,
                        source=doc.source,
                        file_type=doc.file_type,
                        source_hash=doc.source_hash,
                        section=section,
                        hierarchy=list(current_hierarchy),
                        element_type="section_block",
                    )
                )
            buffer.clear()

        heading_re = re.compile(r"^(#{1,4})\s+(.+)$")
        for line in lines:
            match = heading_re.match(line.strip())
            if match:
                flush_buffer()
                level = len(match.group(1))
                title = match.group(2).strip()
                current_hierarchy = current_hierarchy[: level - 1] + [title]
            else:
                buffer.append(line)

        flush_buffer()
        return elements

    def _parse_html(self, doc: RawDocument) -> list[ParsedElement]:
        from bs4 import BeautifulSoup

        html_text = self._decode_text(doc.raw_bytes)
        soup = BeautifulSoup(html_text, "html.parser")

        # Удаляем служебные и навигационные блоки до извлечения текста
        for tag_name in ("script", "style", "nav", "footer", "header", "aside", "noscript", "form"):
            for tag in soup.find_all(tag_name):
                tag.decompose()

        noise_markers = ("cookie", "banner", "menu", "sidebar", "popup", "advertisement")
        for tag in list(soup.find_all(True)):
            if getattr(tag, "attrs", None) is None:
                continue
            classes = " ".join(tag.get("class") or []).lower()
            tag_id = str(tag.get("id") or "").lower()
            if any(marker in classes or marker in tag_id for marker in noise_markers):
                tag.decompose()

        root = soup.find("main") or soup.find("article") or soup.body or soup
        elements: list[ParsedElement] = []
        current_hierarchy: list[str] = []
        buffer: list[str] = []

        def flush_html() -> None:
            if not buffer:
                return
            block = "\n".join(buffer).strip()
            if block:
                section = current_hierarchy[-1] if current_hierarchy else "general"
                elements.append(
                    ParsedElement(
                        text=block,
                        source=doc.source,
                        file_type=doc.file_type,
                        source_hash=doc.source_hash,
                        section=section,
                        hierarchy=list(current_hierarchy),
                        element_type="html_section",
                    )
                )
            buffer.clear()

        for el in root.find_all(["h1", "h2", "h3", "h4", "p", "li", "pre", "blockquote"]):
            if el.name in {"h1", "h2", "h3", "h4"}:
                flush_html()
                level = int(el.name[1])
                title = el.get_text(" ", strip=True)
                if title:
                    current_hierarchy = current_hierarchy[: level - 1] + [title]
            else:
                # Избегаем дублирования вложенных <p> внутри <li>
                if el.name == "p" and el.find_parent("li") is not None:
                    continue
                txt = el.get_text(" ", strip=True)
                if txt:
                    prefix = "- " if el.name == "li" else ""
                    buffer.append(f"{prefix}{txt}")

        flush_html()
        return elements

    def _parse_json(self, doc: RawDocument) -> list[ParsedElement]:
        raw_text = self._decode_text(doc.raw_bytes)
        payload = json.loads(raw_text)

        records: list[Any]
        if isinstance(payload, list):
            records = payload
        elif isinstance(payload, dict):
            # Если ответ API обёрнут в ключ items/data/results — разворачиваем список
            for key in ("items", "data", "results", "records"):
                if isinstance(payload.get(key), list):
                    records = payload[key]
                    break
            else:
                records = [payload]
        else:
            records = [{"value": payload}]

        elements: list[ParsedElement] = []
        for idx, record in enumerate(records, start=1):
            if isinstance(record, dict):
                section = str(
                    record.get("section")
                    or record.get("title")
                    or record.get("category")
                    or f"record_{idx}"
                )
                lines = [f"{k}: {self._format_json_value(v)}" for k, v in record.items()]
                text = "\n".join(lines)
            else:
                section = f"record_{idx}"
                text = f"value: {record}"

            elements.append(
                ParsedElement(
                    text=text,
                    source=doc.source,
                    file_type=doc.file_type,
                    source_hash=doc.source_hash,
                    section=section,
                    hierarchy=[section],
                    element_type="json_record",
                )
            )
        return elements

    def _format_json_value(self, value: Any) -> str:
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)
        return str(value)

    def _parse_csv(self, doc: RawDocument) -> list[ParsedElement]:
        raw_text = self._decode_text(doc.raw_bytes)
        sample = raw_text[:2048]
        delimiter = ";" if sample.count(";") > sample.count(",") else ","

        reader = csv.DictReader(io.StringIO(raw_text), delimiter=delimiter)
        if not reader.fieldnames:
            raise ValueError("CSV-файл не содержит заголовков колонок")

        elements: list[ParsedElement] = []
        for idx, row in enumerate(reader, start=1):
            # Сохраняем названия колонок для каждой ячейки, чтобы не терять контекст строки
            lines = [
                f"{col.strip()}: {(val or '').strip()}"
                for col, val in row.items()
                if col is not None and (val or "").strip()
            ]
            if not lines:
                continue

            section = f"row_{idx}"
            elements.append(
                ParsedElement(
                    text="\n".join(lines),
                    source=doc.source,
                    file_type=doc.file_type,
                    source_hash=doc.source_hash,
                    section=section,
                    hierarchy=[section],
                    element_type="csv_row",
                )
            )
        return elements

    def _parse_pdf(self, doc: RawDocument) -> list[ParsedElement]:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(doc.raw_bytes))
        elements: list[ParsedElement] = []
        for page_idx, page in enumerate(reader.pages, start=1):
            page_text = page.extract_text() or ""
            if page_text.strip():
                elements.append(
                    ParsedElement(
                        text=page_text,
                        source=doc.source,
                        file_type=doc.file_type,
                        source_hash=doc.source_hash,
                        section=f"page_{page_idx}",
                        hierarchy=[f"page_{page_idx}"],
                        page_number=page_idx,
                        element_type="pdf_page",
                    )
                )
        return elements