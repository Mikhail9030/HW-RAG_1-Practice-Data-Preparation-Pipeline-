from __future__ import annotations

from rag_prep.models import NormalizedElement, PreparedDocument


class DocumentStructurer:
    def structure_all(self, elements: list[NormalizedElement]) -> list[PreparedDocument]:
        structured: list[PreparedDocument] = []

        for el in elements:
            # Детерминированный ID зависит только от хешей исходника и контента
            document_id = f"doc_{el.source_hash[:10]}_{el.content_hash[:10]}"

            metadata = {
                "source": el.source,
                "file_type": el.file_type,
                "document_id": document_id,
                "section": el.section,
                "page_number": el.page_number,
                "hierarchy": el.hierarchy,
                "element_type": el.element_type,
                "source_hash": el.source_hash,
                "content_hash": el.content_hash,
                "quality_score": el.quality_score,
                "token_stats": el.token_stats,
                "lineage": {
                    "source_file": el.source,
                    "source_hash": el.source_hash,
                    "stages_passed": [*el.lineage_stages, "structured"],
                },
            }

            structured.append(PreparedDocument(text=el.text, metadata=metadata))

        return structured