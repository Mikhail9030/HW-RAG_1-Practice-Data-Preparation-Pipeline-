from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import yaml


@dataclass
class PathsConfig:
    raw_dir: str = "data/raw"
    prepared_dir: str = "data/prepared"
    log_file: str = "data/prepared/pipeline.log"


@dataclass
class LoaderConfig:
    allowed_extensions: list[str] = field(
        default_factory=lambda: [".txt", ".md", ".html", ".htm", ".json", ".csv", ".pdf"]
    )
    recursive: bool = True


@dataclass
class CleaningConfig:
    min_chars: int = 25
    min_quality_score: float = 0.45
    remove_boilerplate: bool = True
    boilerplate_patterns: list[str] = field(default_factory=list)


@dataclass
class NormalizationConfig:
    unicode_form: str = "NFC"
    lowercase: bool = False
    use_spacy: bool = False


@dataclass
class DeduplicationConfig:
    exact_dedup: bool = True
    near_dedup: bool = True
    similarity_threshold: float = 0.80
    shingle_size: int = 3
    num_perm: int = 128


@dataclass
class ExportConfig:
    json_filename: str = "dataset.json"
    jsonl_filename: str = "dataset.jsonl"
    manifest_filename: str = "manifest.json"
    indent: int = 2


@dataclass
class PipelineConfig:
    paths: PathsConfig = field(default_factory=PathsConfig)
    loader: LoaderConfig = field(default_factory=LoaderConfig)
    cleaning: CleaningConfig = field(default_factory=CleaningConfig)
    normalization: NormalizationConfig = field(default_factory=NormalizationConfig)
    deduplication: DeduplicationConfig = field(default_factory=DeduplicationConfig)
    export: ExportConfig = field(default_factory=ExportConfig)

    def to_dict(self) -> dict[str, Any]:
        return {
            "paths": self.paths.__dict__,
            "loader": self.loader.__dict__,
            "cleaning": self.cleaning.__dict__,
            "normalization": self.normalization.__dict__,
            "deduplication": self.deduplication.__dict__,
            "export": self.export.__dict__,
        }


def load_config(config_path: str | Path) -> PipelineConfig:
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Файл конфигурации не найден: {path}")

    with path.open("r", encoding="utf-8") as f:
        raw: dict[str, Any] = yaml.safe_load(f) or {}

    return PipelineConfig(
        paths=PathsConfig(**raw.get("paths", {})),
        loader=LoaderConfig(**raw.get("loader", {})),
        cleaning=CleaningConfig(**raw.get("cleaning", {})),
        normalization=NormalizationConfig(**raw.get("normalization", {})),
        deduplication=DeduplicationConfig(**raw.get("deduplication", {})),
        export=ExportConfig(**raw.get("export", {})),
    )