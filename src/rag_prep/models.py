from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class RawDocument:
    source: str
    abs_path: str
    file_type: str
    size_bytes: int
    source_hash: str
    raw_bytes: bytes


@dataclass
class ParsedElement:
    text: str
    source: str
    file_type: str
    source_hash: str
    section: str = "general"
    hierarchy: list[str] = field(default_factory=list)
    page_number: int | None = None
    element_type: str = "paragraph"
    lineage_stages: list[str] = field(default_factory=lambda: ["loaded", "parsed"])


@dataclass
class CleanedElement:
    text: str
    source: str
    file_type: str
    source_hash: str
    section: str
    hierarchy: list[str]
    page_number: int | None
    element_type: str
    quality_score: float
    noise_ratio: float
    lineage_stages: list[str]


@dataclass
class NormalizedElement:
    text: str
    source: str
    file_type: str
    source_hash: str
    content_hash: str
    section: str
    hierarchy: list[str]
    page_number: int | None
    element_type: str
    quality_score: float
    noise_ratio: float
    token_stats: dict[str, int]
    lineage_stages: list[str]


@dataclass
class PreparedDocument:
    text: str
    metadata: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "metadata": self.metadata,
        }


@dataclass
class PipelineDiagnostics:
    files_discovered: int = 0
    files_loaded: int = 0
    elements_parsed: int = 0
    parse_errors: list[dict[str, str]] = field(default_factory=list)
    dropped_low_quality: int = 0
    exact_duplicates_removed: int = 0
    near_duplicates_removed: int = 0
    duplicate_details: list[dict[str, Any]] = field(default_factory=list)
    documents_exported: int = 0