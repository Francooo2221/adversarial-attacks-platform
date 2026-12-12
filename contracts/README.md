# Kontrakty między usługami

Backend i worker nie współdzielą kodu — komunikują się przez RabbitMQ, wspólny wolumen `/shared`
i jeden wewnętrzny endpoint HTTP. Ten katalog jest jedynym źródłem prawdy dla kształtu tych danych.

| Schemat | Producent | Konsument |
|---|---|---|
| `task_payload.schema.json` | backend `TaskService.create_task` | worker `execute_task` → `run_evaluation` / `run_training` |
| `task_result.schema.json` | worker `results.write_result` | backend `TaskService._enrich`, `ReportService` |
| `register_model.schema.json` | worker `backend_client.register_trained_model` | backend `POST /api/internal/custom-models` |

`examples/` zawiera przykładowe dokumenty; testy obu stron sprawdzają, że:
- dane produkowane przez daną usługę przechodzą walidację schematu,
- każdy przykład jest poprawnie obsługiwany przez usługę-konsumenta.

Testy: `backend/tests/contract/`, `worker/tests/contract/`. Zmiana pola po jednej stronie wymaga
aktualizacji schematu i przykładów — inaczej testy kontraktowe drugiej strony przestaną przechodzić.
