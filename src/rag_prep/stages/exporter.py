from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from pathlib import Path

from rag_prep.config import PipelineConfig
from rag_prep.models import PipelineDiagnostics, PreparedDocument
from rag_prep.utils import sha256_bytes

logger = logging.getLogger("rag_prep.exporter")


class DatasetExporter:
    def __init__(self, config: PipelineConfig) -> None:
        self.config = config
        self.out_dir = Path(config.paths.prepared_dir)

    def export(
        self, documents: list[PreparedDocument], diagnostics: PipelineDiagnostics
    ) -> dict[str, str]:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        diagnostics.documents_exported = len(documents)

        serialized_docs = [doc.to_dict() for doc in documents]

        json_path = self.out_dir / self.config.export.json_filename
        jsonl_path = self.out_dir / self.config.export.jsonl_filename
        manifest_path = self.out_dir / self.config.export.manifest_filename

        # 1. Экспорт в JSON (детерминированный вывод без volatile-полей)
        json_content = json.dumps(
            serialized_docs, ensure_ascii=False, indent=self.config.export.indent
        )
        json_path.write_text(json_content + "\n", encoding="utf-8")

        # 2. Экспорт в JSONL (один документ на строку — стандарт для embedding pipelines)
        jsonl_lines = [json.dumps(item, ensure_ascii=False) for item in serialized_docs]
        jsonl_content = "\n".join(jsonl_lines) + ("\n" if jsonl_lines else "")
        jsonl_path.write_text(jsonl_content, encoding="utf-8")

        dataset_sha256 = sha256_bytes(jsonl_content.encode("utf-8"))

        # 3. Экспорт manifest.json с диагностикой запуска и контрольной суммой датасета
        manifest = {
            "pipeline_version": "1.0.0",
            "executed_at_utc": datetime.now(timezone.utc).isoformat(),
            "dataset_sha256": dataset_sha256,
            "artifacts": {
                "json": str(json_path.as_posix()),
                "jsonl": str(jsonl_path.as_posix()),
            },
            "statistics": {
                "files_discovered": diagnostics.files_discovered,
                "files_loaded": diagnostics.files_loaded,
                "elements_parsed": diagnostics.elements_parsed,
                "dropped_low_quality": diagnostics.dropped_low_quality,
                "exact_duplicates_removed": diagnostics.exact_duplicates_removed,
                "near_duplicates_removed": diagnostics.near_duplicates_removed,
                "documents_exported": diagnostics.documents_exported,
            },
            "diagnostics": {
                "parse_errors_count": len(diagnostics.parse_errors),
                "parse_errors": diagnostics.parse_errors,
                "duplicates": diagnostics.duplicate_details,
            },
            "config_snapshot": self.config.to_dict(),
        }
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=self.config.export.indent) + "\n",
            encoding="utf-8",
        )

        logger.info(
            "Экспорт завершён: %d документов -> %s, %s (sha256=%s)",
            len(documents),
            json_path.as_posix(),
            jsonl_path.as_posix(),
            dataset_sha256[:12],
        )
        return {
            "json": str(json_path),
            "jsonl": str(jsonl_path),
            "manifest": str(manifest_path),
        }