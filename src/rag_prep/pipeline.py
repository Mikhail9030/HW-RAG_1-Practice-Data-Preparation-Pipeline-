from __future__ import annotations

import logging

from rag_prep.config import PipelineConfig
from rag_prep.models import PipelineDiagnostics
from rag_prep.stages import (
    DatasetExporter,
    DocumentDeduplicator,
    DocumentLoader,
    DocumentParser,
    DocumentStructurer,
    TextCleaner,
    TextNormalizer,
)

logger = logging.getLogger("rag_prep.pipeline")


class RagPreparationPipeline:
    def __init__(self, config: PipelineConfig) -> None:
        self.config = config
        self.loader = DocumentLoader(config.paths.raw_dir, config.loader)
        self.parser = DocumentParser()
        self.cleaner = TextCleaner(config.cleaning)
        self.normalizer = TextNormalizer(config.normalization)
        self.deduplicator = DocumentDeduplicator(config.deduplication)
        self.structurer = DocumentStructurer()
        self.exporter = DatasetExporter(config)

    def run(self) -> PipelineDiagnostics:
        diagnostics = PipelineDiagnostics()
        logger.info("Запуск пайплайна подготовки данных для RAG")

        raw_docs = self.loader.load(diagnostics)
        parsed = self.parser.parse_all(raw_docs, diagnostics)
        cleaned = self.cleaner.clean_all(parsed, diagnostics)
        normalized = self.normalizer.normalize_all(cleaned)
        deduplicated = self.deduplicator.deduplicate(normalized, diagnostics)
        structured = self.structurer.structure_all(deduplicated)
        self.exporter.export(structured, diagnostics)

        logger.info(
            "Пайплайн завершён. Итоговых документов: %d | Exact дублей: %d | Near дублей: %d | Ошибок парсинга: %d",
            diagnostics.documents_exported,
            diagnostics.exact_duplicates_removed,
            diagnostics.near_duplicates_removed,
            len(diagnostics.parse_errors),
        )
        return diagnostics