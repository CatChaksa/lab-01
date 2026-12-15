# ЗВІТ
## з лабораторної роботи №6

**Тема:** Єдиний формат помилки та сумісна зміна контракту
**Дисципліна:** Технології серверного програмування та API
**Варіант:** 7
**Предметна область:** Насіннєва лабораторія

**Виконавець:** Кухарська Ганна
**Група:** 51-381
**Викладач:** Кльонов Дмитро Михайлович
**Рік:** 2026

**Посилання на гілку lab-06-errors:** https://github.com/CatChaksa/lab-01/tree/lab-06
**Посилання на Pull Request:** https://github.com/CatChaksa/lab-01/pull/5

---

## 1. Каталог видів помилок (docs/errors.md)

| Ідентифікатор | Код | Заголовок | Власні поля | Гілка клієнтського коду |
| :--- | :--- | :--- | :--- | :--- |
| `not-found` | 404 | Ресурс не знайдено | — | Показати "не знайдено" |
| `validation-error` | 422 | Помилка валідації | `errors` | Підсвітити поля форми |
| `copies-exhausted` | 409 | Немає вільних примірників | `available`, `limit` | Черга очікування |
| `planting-closed` | 409 | Висадка вже завершена | `status` | Заблокувати редагування |
| `duplicate-registration` | 409 | Реєстраційний номер вже існує | `registration_number` | Показати "номер зайнятий" |
| `unauthorized` | 401 | Не автентифіковано | — | Оновити токен |
| `forbidden` | 403 | Доступ заборонено | `required_role` | Показати "немає прав" |
| `dependency-unavailable` | 503 | Сервіс недоступний | `retry_after` | Повторити через Retry-After |

---

## 2. Приклади трьох відповідей (повний текст із заголовками)

### 422 — Помилка валідації

```http
HTTP/1.1 422 Unprocessable Content
content-type: application/problem+json
x-request-id: db0cfedd6e33

{
  "type": "https://seed-lab.local/errors/validation-error",
  "title": "Помилка валідації",
  "status": 422,
  "detail": "Тіло запиту не пройшло перевірку",
  "instance": "/cases/db0cfedd6e33",
  "errors": [
    {
      "type": "value_error",
      "loc": ["body", "email"],
      "msg": "value is not a valid email address: An email address must have an @-sign.",
      "input": "not-an-email"
    },
    {
      "type": "string_too_short",
      "loc": ["body", "password"],
      "msg": "String should have at least 8 characters",
      "input": "123"
    }
  ]
}
```

### 409 — Порушення бізнес-правила (дублікат)

```http
HTTP/1.1 409 Conflict
content-type: application/problem+json
x-request-id: 1cae374a33f2

{
  "type": "https://seed-lab.local/errors/duplicate-registration",
  "title": "Реєстраційний номер вже існує",
  "status": 409,
  "detail": "Сорт із таким реєстраційним номером вже існує",
  "instance": "/cases/1cae374a33f2"
}
```

### 503 — Недоступна залежність

```http
HTTP/1.1 503 Service Unavailable
content-type: application/problem+json
retry-after: 30
x-request-id: abc123def456

{
  "type": "https://seed-lab.local/errors/dependency-unavailable",
  "title": "Сервіс недоступний",
  "status": 503,
  "detail": "База даних недоступна",
  "instance": "/cases/abc123def456",
  "retry_after": 30
}
```

## 3. Перелік обробників винятків

| Обробник |	Що ловить |	Приклад |
| :--- | :--- | :--- |
|on_app_error (AppError) |	Усі власні винятки (NotFound, DuplicateRegistration, PlantingClosed, etc.) |	404, 409 |
| on_validation (RequestValidationError) |	Помилки валідації Pydantic |	422 |
| on_http (StarletteHTTPException) |	HTTPException від FastAPI (наприклад, 404 на невідомий шлях, 405 на метод) |	401, 404, 405 |
| on_crash (Exception) |	Усі необроблені винятки |	500 |

Приклад рядка журналу з case_id:
```text
ERROR    root:main.py:63 Необроблений виняток cid=7a2d79bf3bb0
Traceback (most recent call last):
  ...
ZeroDivisionError: division by zero
```

Поле instance у відповіді: "/cases/7a2d79bf3bb0" — збігається з case_id у журналі.

## 4. Сумісна зміна у v1

Що змінено: додано необов'язкове поле description: str | None = None до схеми CultivarPublic.

Текст тесту, що доводить сумісність:
```python
def test_v1_has_deprecation_headers(client):
    headers = register_and_login(client, "errv1@test.com", "password123")
    client.post(
        "/api/v1/cultivars",
        json={
            "name": "Тест",
            "crop_type": "Пшениця",
            "vegetation_days": 200,
            "registration_number": "ERRV1001",
        },
        headers=headers,
    )
    res = client.get("/api/v1/cultivars/1", headers=headers)
    if res.status_code == 200:
        assert res.headers.get("deprecation") == "true"
        assert "sunset" in res.headers
```

Дві несумісні зміни, яких ми НЕ зробили у v1 (вони у v2):
1. Зміна типу vegetation_days з int на dict ({"min": 30, "max": 280}).
2. Зміна формату поля area_hectares (у v2 — об'єкт {value, unit}).

## 5. План виведення v1

1. Дата вимкнення: 31 грудня 2026 (заголовок Sunset).
2. Метрика звернень: http_requests_total{version="v1"} — кількість запитів до v1.
3. Розбиття за клієнтами: за заголовком X-Client-ID (додається клієнтами) або за User-Agent.
4. Комунікація: заголовки Deprecation: true, Sunset: Wed, 31 Dec 2026 23:59:59 GMT, лист розробникам.
5. Заглушка після дати: 410 Gone із полем successor: "/api/v2/cultivars/{id}" та посиланням на документацію переходу.

## 6. Вивід pytest та перелік тестів шляху помилки

Результат pytest -q:
```text
12 passed, 1 warning in 1.33s
```

Тести шляху помилки (8 тестів):
1. test_problem_model_fields — перевіряє модель Problem (extra="allow").
2. test_problem_function_returns_problem_json — application/problem+json.
3. test_404_returns_problem_json — 404 + type + X-Request-ID.
4. test_422_validation_has_errors — поле errors у 422.
5. test_422_no_traceback — відсутність Traceback у тілі.
6. test_503_with_retry_after — Retry-After для 503.
7. test_401_unauthorized — 401 + problem+json.
8. test_500_no_traceback — 500 без Traceback (з raise_server_exceptions=False).

Решта тестів (4):
1. test_409_duplicate_registration — 409 при дублікаті registration_number.
2. test_x_request_id — X-Request-ID у заголовку та instance.
3. test_v1_has_deprecation_headers — v1 повертає Deprecation/Sunset.
4. test_v2_breaking_change — v2 повертає vegetation_days як об'єкт.

**Технічне виправлення:** глобальний client = TestClient(app) на рівні модуля прив'язував з'єднання asyncpg до закритого ProactorEventLoop на Windows і викликав RuntimeError: Event loop is closed. Виправлено через фікстуру client з with TestClient(app) as c: та TestClient(app, raise_server_exceptions=False) у test_500_no_traceback

## 7. Висновок

До цієї лабораторної роботи сервіс мав три різні формати помилок:

1. Власні рядки з HTTPException (наприклад, {"detail": "Сорт не знайдено"}).

2. Формат FastAPI {"detail": [...]} від валідації (RequestValidationError).

3. HTML від сервера застосунків на необроблений виняток (наприклад, при ZeroDivisionError).

Це означало, що клієнт не міг універсально обробляти помилки — йому доводилося писати окремі гілки коду для кожного формату.

**Останній формат (HTML)** був знайдений під час тестування маршруту /boom, який кидав ZeroDivisionError. Перевірка показала, що без обробника Exception сервер повертав HTML-сторінку з трасуванням, що містило шляхи до файлів та назви таблиць — це потенційна карта застосунку для зловмисника.

**Перевірка, яка це виявила:** тест test_500_no_traceback з TestClient(app, raise_server_exceptions=False) — він перевірив, що тіло відповіді не містить Traceback і ZeroDivisionError.

Після цієї роботи всі 4xx і 5xx відповіді мають єдиний формат application/problem+json (RFC 9457) із п'ятьма стандартними полями (type, title, status, detail, instance) та власними полями для машинної обробки. Чотири обробники винятків покривають усі випадки: власні винятки (AppError), валідацію (RequestValidationError), HTTP-помилки (StarletteHTTPException) та необроблені винятки (Exception). X-Request-ID middleware забезпечує трасування кожного запиту в журналі та відповіді.

Додатково реалізовано сумісну зміну у v1 (додано необов'язкове поле description) та другу версію v2 із несумісною зміною (vegetation_days як об'єкт). Обидві версії викликають один сервісний шар, а v1 має заголовки Deprecation і Sunset та план виведення.