from __future__ import annotations

import logging
import re

from rag_prep.config import DeduplicationConfig
from rag_prep.models import NormalizedElement, PipelineDiagnostics

logger = logging.getLogger("rag_prep.deduplicator")


class DocumentDeduplicator:
    def __init__(self, config: DeduplicationConfig) -> None:
        self.config = config

    def deduplicate(
        self, elements: list[NormalizedElement], diagnostics: PipelineDiagnostics
    ) -> list[NormalizedElement]:
        unique_elements: list[NormalizedElement] = []
        seen_hashes: dict[str, str] = {}
        indexed_shingles: list[tuple[NormalizedElement, set[str], object | None]] = []

        for el in elements:
            # 1. Exact duplicate detection (SHA-256)
            if self.config.exact_dedup and el.content_hash in seen_hashes:
                diagnostics.exact_duplicates_removed += 1
                original_source = seen_hashes[el.content_hash]
                diagnostics.duplicate_details.append(
                    {
                        "type": "exact",
                        "dropped_source": el.source,
                        "dropped_section": el.section,
                        "matched_source": original_source,
                        "similarity": 1.0,
                    }
                )
                logger.info(
                    "Удалён точный дубликат: %s [%s] (совпадает с %s)",
                    el.source,
                    el.section,
                    original_source,
                )
                continue

            # 2. Near-duplicate detection (MinHash + Jaccard verification)
            shingles = self._build_shingles(el.text)
            minhash = self._create_minhash(shingles)

            if self.config.near_dedup and shingles:
                matched_el, similarity = self._find_near_duplicate(
                    shingles, minhash, indexed_shingles
                )
                if matched_el is not None:
                    diagnostics.near_duplicates_removed += 1
                    diagnostics.duplicate_details.append(
                        {
                            "type": "near",
                            "dropped_source": el.source,
                            "dropped_section": el.section,
                            "matched_source": matched_el.source,
                            "similarity": round(similarity, 4),
                        }
                    )
                    logger.info(
                        "Удалён near-duplicate (sim=%.2f): %s [%s] ~ %s [%s]",
                        similarity,
                        el.source,
                        el.section,
                        matched_el.source,
                        matched_el.section,
                    )
                    continue

            seen_hashes[el.content_hash] = el.source
            indexed_shingles.append((el, shingles, minhash))
            el.lineage_stages.append("deduplicated")
            unique_elements.append(el)

        return unique_elements

    def _build_shingles(self, text: str) -> set[str]:
        tokens = re.findall(r"\w+", text.lower())
        k = self.config.shingle_size
        if len(tokens) < k:
            return {" ".join(tokens)} if tokens else set()
        return {" ".join(tokens[i : i + k]) for i in range(len(tokens) - k + 1)}

    def _create_minhash(self, shingles: set[str]):
        try:
            from datasketch import MinHash

            mh = MinHash(num_perm=self.config.num_perm)
            for s in shingles:
                mh.update(s.encode("utf-8"))
            return mh
        except ImportError:
            return None

    def _find_near_duplicate(
        self,
        shingles: set[str],
        minhash,
        indexed_shingles: list[tuple[NormalizedElement, set[str], object | None]],
    ) -> tuple[NormalizedElement | None, float]:
        threshold = self.config.similarity_threshold
        for existing_el, existing_shingles, existing_mh in indexed_shingles:
            if not existing_shingles:
                continue

            if minhash is not None and existing_mh is not None:
                est_sim = minhash.jaccard(existing_mh)
                if est_sim < threshold * 0.85:
                    continue

            union_len = len(shingles | existing_shingles)
            if union_len == 0:
                continue
            exact_jaccard = len(shingles & existing_shingles) / union_len
            if exact_jaccard >= threshold:
                return existing_el, exact_jaccard

        return None, 0.0