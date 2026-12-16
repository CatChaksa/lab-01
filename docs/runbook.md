# Runbook: Seed Laboratory Service (Lab 10)

## 1. Запуск і перевірка працездатності
- **Локальний запуск (через uv):**
```bash
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- **Запуск у Docker (Linux / Windows із WSL2):**
```bash
docker build -t seed-lab:lab10 .
docker run -d --name seed-lab-10 -p 8000:8000 seed-lab:lab10
```

*Примітка про середовище: На локальній машині розробки (Windows без системного компонента VirtualMachinePlatform / WSL2) запуск Docker Engine заблоковано на рівні ОС, тому верифікація проводилася через uv run uvicorn.*

- **Healthcheck:** GET /health -> очікувана відповідь 200 OK ({"status":"ok"}).

- **Метрики Prometheus:** GET /metrics (приховано з OpenAPI/Swagger).

## 2. Діагностика інцидентів за логами та метриками
1. Трасування запиту за X-Request-ID:
* Кожен запит отримує або прокидає заголовок X-Request-ID.
* Для пошуку всіх подій конкретного запиту фільтрувати JSON-логи за полем "request_id".

2. Непередбачені помилки (500 Internal Server Error):
* Глобальний обробник on_crash логує подію з рівнем error, стектрейсом (exc_info=True) та request_id, повертаючи клієнту відповідь у форматі RFC 9457 (application/problem+json).
* Перевірити останні 5xx у логах та динаміку http_requests_total_total{status_code=~"5.."}.

3. Деградація часу відповіді (SeedLabHighLatencyP95):
* Перевірити розбивку http_request_duration_seconds_bucket за path і method.
* Перевірити метрику db_pool_in_use на вичерпання пулу з'єднань із БД.

## 3. Фінальний чекліст готовності (Lab 10)
[x] Структуроване JSON-логування (structlog) із UTC-мітками часу та рекурсивною цензурою секретів.

[x] Наскрізна кореляція запитів через RequestIdMiddleware та X-Request-ID.

[x] Глобальний перехоплювач винятків із відповідями у стандарті RFC 9457 (Problem Details).

[x] Експорт метрик Prometheus (http_requests_total, http_request_duration_seconds, db_pool_in_use) на /metrics.

[x] Багатоетапний Dockerfile із не-root користувачем appuser, .dockerignore та HEALTHCHECK.

[x] Правила алертів Prometheus (monitoring/alerts.yml) та операційний runbook (docs/runbook.md).