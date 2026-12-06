from __future__ import annotations

import logging
from pathlib import Path

from rag_prep.config import LoaderConfig
from rag_prep.models import PipelineDiagnostics, RawDocument
from rag_prep.utils import sha256_bytes

logger = logging.getLogger("rag_prep.loader")


class DocumentLoader:
    def __init__(self, raw_dir: str | Path, config: LoaderConfig) -> None:
        self.raw_dir = Path(raw_dir)
        self.config = config
        self.allowed_exts = {ext.lower() for ext in config.allowed_extensions}

    def load(self, diagnostics: PipelineDiagnostics) -> list[RawDocument]:
        if not self.raw_dir.exists():
            raise FileNotFoundError(f"Директория входных данных не найдена: {self.raw_dir}")

        iterator = self.raw_dir.rglob("*") if self.config.recursive else self.raw_dir.glob("*")
        # Сортировка по относительному POSIX-пути гарантирует детерминированный порядок запуска
        files = sorted(
            (p for p in iterator if p.is_file()),
            key=lambda p: p.relative_to(self.raw_dir).as_posix(),
        )
        diagnostics.files_discovered = len(files)

        documents: list[RawDocument] = []
        for file_path in files:
            ext = file_path.suffix.lower()
            rel_source = file_path.relative_to(self.raw_dir).as_posix()

            if ext not in self.allowed_exts:
                logger.warning("Пропущен файл с неподдерживаемым расширением: %s", rel_source)
                continue

            raw_bytes = file_path.read_bytes()
            doc = RawDocument(
                source=rel_source,
                abs_path=str(file_path.resolve()),
                file_type=ext.lstrip("."),
                size_bytes=len(raw_bytes),
                source_hash=sha256_bytes(raw_bytes),
                raw_bytes=raw_bytes,
            )
            documents.append(doc)
            logger.info("Загружен файл: %s (%s, %d байт)", rel_source, doc.file_type, doc.size_bytes)

        diagnostics.files_loaded = len(documents)
        return documents