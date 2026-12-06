# RAG Data Preparation Pipeline

Воспроизводимый пайплайн подготовки разнородных документов для Retrieval-Augmented Generation (RAG).

## Этапы пайплайна
1. **Loading (`loader.py`)** — детерминированный обход `data/raw/`, фильтрация расширений, расчёт `source_hash`.
2. **Parsing (`parser.py`)** — извлечение семантических секций из `.md`, `.txt`, `.html`, `.json`, `.csv`, `.pdf` с сохранением контекста полей и изоляцией ошибок парсинга.
3. **Cleaning (`cleaner.py`)** — удаление HTML-boilerplate, управляющих символов, OCR-шума, склейка переносов и фильтрация по `quality_score`.
4. **Normalization (`normalizer.py`)** — приведение Unicode (`NFC`), унификация переносов строк, расчёт статистики токенов и предложений при сохранении регистра технических терминов (`PostgreSQL 16`).
5. **Deduplication (`deduplicator.py`)** — удаление точных дублей (SHA-256) и near-duplicates (MinHash + Jaccard).
6. **Structuring (`structurer.py`)** — формирование единой JSON-схемы с детерминированным `document_id` и трассировкой `lineage`.
7. **Export (`exporter.py`)** — запись `dataset.json`, `dataset.jsonl` и диагностического отчёта `manifest.json`.

## Установка и запуск

```bash
python -m venv .venv
source .venv/bin/activate        # для Windows: .venv\Scripts\activate
pip install -e .

# 1. Сгенерировать тестовые исходные документы (10 файлов)
python scripts/generate_sample_data.py

# 2. Запустить пайплайн
python -m rag_prep --config config/default.yaml