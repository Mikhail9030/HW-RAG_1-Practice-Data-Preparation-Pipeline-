from __future__ import annotations

import json
from pathlib import Path


def main() -> None:
    raw_dir = Path("data/raw")
    raw_dir.mkdir(parents=True, exist_ok=True)

    samples: dict[str, str | bytes] = {
        "01_rag_architecture.md": (
            "# Архитектура корпоративного RAG\n\n"
            "## Хранилище векторов\n"
            "Для хранения плотных эмбеддингов используется PostgreSQL 16 с расширением pgvector 0.7 и индексом HNSW.\n\n"
            "## Гибридный поиск\n"
            "Комбинация BM25 и семантического поиска повышает полноту retrieval на технических запросах.\n"
        ),
        "02_support_policy.txt": (
            "Компания предоставляет услуги технической поддержки корпоративных клиентов в режиме 24/7 по соглашению SLA 99.9%."
        ),
        # Точный дубликат файла 02_support_policy.txt
        "03_support_policy_exact_copy.txt": (
            "Компания предоставляет услуги технической поддержки корпоративных клиентов в режиме 24/7 по соглашению SLA 99.9%."
        ),
        # Near-duplicate файла 02_support_policy.txt
        "04_support_policy_near_dup.txt": (
            "Компания предоставляет услуги ИТ-поддержки корпоративных клиентов в режиме 24/7 по соглашению SLA 99.9%."
        ),
        "05_kb_portal.html": (
            "<!DOCTYPE html><html><head><title>База знаний</title></head><body>"
            "<nav>Главная | О компании | Контакты</nav>"
            "<div id='cookie-banner'>Принять все cookie</div>"
            "<article><h1>Настройка API-шлюза</h1>"
            "<p>Для авторизации запросов передавайте заголовок X-API-Key и версию протокола API v2.4.</p>"
            "<ul><li>Таймаут соединения: 5000 мс</li><li>Лимит запросов: 120 RPM</li></ul>"
            "</article><footer>© 2026 Все права защищены</footer></body></html>"
        ),
        "06_incidents_report.csv": (
            "ticket_id,service,city,year,count,status\n"
            "INC-101,AuthService,Москва,2026,150,resolved\n"
            "INC-102,BillingAPI,Алматы,2026,42,investigating\n"
        ),
        "07_api_endpoints.json": json.dumps(
            {
                "items": [
                    {
                        "title": "Поиск по базе знаний",
                        "endpoint": "/api/v2/search",
                        "method": "POST",
                        "description": "Выполняет векторный поиск по индексированным документам.",
                    },
                    {
                        "title": "Статус индексации",
                        "endpoint": "/api/v2/ingest/status",
                        "method": "GET",
                        "description": "Возвращает прогресс обработки пакета документов.",
                    },
                ]
            },
            ensure_ascii=False,
            indent=2,
        ),
        "08_ocr_scan_noisy.txt": (
            "||| ~~~ Инструк-\nция по резервному копированию кластера Kubernetes 1.30.\n"
            "Снимки состояния etcd выполняются каждые 6 часов в объектное хранилище S3.\u200b\ufffd"
        ),
        # Файл только с шумом и boilerplate (должен быть отброшен по quality_score)
        "09_noise_only.txt": "||| ~~~ ___ === \nПринять все cookie\n© 2026 Все права защищены",
        # Намеренно повреждённый PDF для проверки логирования parse_errors без остановки пайплайна
        "10_corrupted_manual.pdf": b"%PDF-1.7-BROKEN-BINARY-STREAM",
    }

    for filename, content in samples.items():
        target = raw_dir / filename
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8")

    print(f"Сгенерировано {len(samples)} тестовых файлов в {raw_dir.resolve()}")


if __name__ == "__main__":
    main()