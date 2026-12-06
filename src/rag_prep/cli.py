from __future__ import annotations

import argparse
from pathlib import Path

from rag_prep.config import load_config
from rag_prep.pipeline import RagPreparationPipeline
from rag_prep.utils import setup_logger


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rag_prep",
        description="Deterministic RAG data preparation pipeline",
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config/default.yaml",
        help="Путь к YAML-конфигурации пайплайна (по умолчанию: config/default.yaml)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    config = load_config(Path(args.config))
    setup_logger(config.paths.log_file)

    pipeline = RagPreparationPipeline(config)
    pipeline.run()
    return 0