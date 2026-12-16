# ЗВІТ
## з лабораторної роботи №8

**Тема:** Модульні та наскрізні тести сервісу
**Дисципліна:** Технології серверного програмування та API
**Варіант:** 7
**Предметна область:** Насіннєва лабораторія

**Виконавець:** Кухарська Ганна
**Група:** 51-381
**Викладач:** Кльонов Дмитро Михайлович
**Рік:** 2026

**Посилання на гілку lab-08-tests:** https://github.com/CatChaksa/lab-01/tree/lab-08
**Посилання на Pull Request:** https://github.com/CatChaksa/lab-01/pull/7

---

## 1. Список критичного шляху (tests/CRITICAL.md)

| Маршрут | Чого коштує помилка | Який тест покриває |
| :--- | :--- | :--- |
| `POST /api/v1/auth/register` | Створення акаунта з хешем пароля | `test_auth_register` |
| `POST /api/v1/auth/token` | Видача токенів | `test_auth_login` |
| `POST /api/v1/cultivars` | Створення сорту | `test_cultivar_create` |
| `POST /api/v1/plantings` | Створення висадки | `test_planting_create` |
| `PATCH /api/v1/plantings/{id}` | Оновлення висадки | `test_planting_update` |
| `DELETE /api/v1/plantings/{id}` | Видалення висадки | `test_planting_delete` |
| `GET /api/v1/plantings/{id}` | Читання чужої висадки → BOLA/IDOR | `test_foreign_planting_not_found` |

---

## 2. Опис каркаса (tests/conftest.py)

**Три фікстури:**
*   `engine` (scope=`session`) — рушій для тестової бази `seed_lab_test`, створює схему один раз через `Base.metadata.create_all`.
*   `db` (scope=`function`) — сесія з відкатом зовнішньої транзакції (`join_transaction_mode="create_savepoint"`), після тесту `rollback`.
*   `client` (scope=`function`) — ASGI-клієнт із підміною `get_session` на ту саму сесію.

**Перевірка DSN:** `assert TEST_DSN.endswith("_test"), "база не тестова"`.

**Ізоляція:** перед кожним тестом `TRUNCATE TABLE ... RESTART IDENTITY CASCADE`.

---

## 3. Доказ незалежності тестів

```text
uv run pytest tests/test_isolation.py -v
tests/test_isolation.py::test_isolation_second PASSED
tests/test_isolation.py::test_isolation_first PASSED
2 passed in 0.25s
```

* Поодинці: uv run pytest tests/test_isolation.py::test_isolation_first -v → 1 passed.
* У випадковому порядку: -p randomly → 2 passed.
* У зворотному порядку: -p no:randomly + -k → 2 passed.

---

## 4. Права доступу (матриця)

| Маршрут |	Роль |	Очікуваний код |	Реалізовано параметризацією |
| :--- | :--- | :--- | :--- |
| GET /api/v1/plantings/{id} |	owner |	200 |	test_planting_access_matrix[owner] |
| GET | /api/v1/plantings/{id} |	stranger |	404 |	test_planting_access_matrix[stranger] |
| GET | /api/v1/plantings/{id} |	admin |	200 |	test_planting_access_matrix[admin] |
| PATCH | /api/v1/plantings/{id} |	owner / stranger / admin |	200 / 404 / 200 |	те саме |
| DELETE /api/v1/plantings/{id} |	owner / stranger / admin |	204 / 404 / 204 |	те саме |
| GET /api/v1/plantings (колекція) |	owner / stranger / admin |	1 / 0 / ≥1	| test_cross_user_collection_isolation |
| Будь-який захищений маршрут |	анонім |	401 |	test_anonymous_401 |

Реалізовано: 3 параметризовані випадки (owner, stranger, admin) + анонім + ізоляція колекції = 5 тестів.

---

## 5. Протокол експерименту з трьома зіпсованими рядками

**Експеримент 1:** зламали межу vegetation_days (29 → 422, 30 → 201)
* Що змінено: у CultivarBase замінили ge=30 на ge=29.
* Команда: uv run pytest tests/test_bounds.py -v
* Який тест почервонів: test_cultivar_vegetation_days_bounds[29-нижче] — assert 201 == 422
* Повернули назад → тест зелений.

**Експеримент 2:** зламали умову власника в PlantingRepository.get_by_id
* Що змінено: прибрали if not is_admin: stmt = stmt.where(Planting.owner_id == user_id).
* Команда: uv run pytest tests/test_access_matrix.py -v
* Який тест почервонів: test_planting_access_matrix[stranger] — assert 200 == 404 (сторонній користувач побачив чужу висадку).
* Повернули назад → тест зелений.

**Експеримент 3:** зламали commit у PlantingRepository.create (прибрали flush)
* Що змінено: прибрали await self.session.flush() у create.
* Команда: uv run pytest tests/test_critical_path.py -v
* Який тест почервонів: test_planting_create — assert total == 1 (у базі 0 рядків, бо не було flush).
* Повернули назад → тест зелений.

---

## 6. Звіт покриття --cov=app --cov-branch

```text
---------- coverage: platform win32, python 3.14.11-final-0 -----------
Name                                    Stmts   Miss Branch BrPart  Cover   Missing
----------------------------------------------------------------------------------------
app\api\auth.py                            82     30     16      3    56%   103, 138-139, 142, 173, 194-223, 247-258
app\api\auth_deps.py                       35      9     10      4    67%   26, 28-30, 34, 36, 44-46
app\api\cultivar.py                        76     28     20      3    57%   65-84, 118, 180->193, 189, 221-231, 253-255
app\api\cultivar_v2.py                     27      5      2      0    76%   69-73
app\api\planting.py                        54      2     10      2    94%   153, 157
app\core\security.py                       31      3      2      1    88%   20-21, 27
app\errors.py                              46      1      0      0    98%   84
app\main.py                                46      7      2      0    85%   48-49, 108-110, 121, 126
app\repositories\cultivar.py               32     13      6      0    50%   24-30, 33-38
app\repositories\planting.py               38      1     10      1    96%   33
app\schemas\cultivar.py                    25      1      2      1    93%   36
app\services\external_check.py             13      4      0      0    69%   15-18
----------------------------------------------------------------------------------------
TOTAL                                     652    107     80     15    79%
Required test coverage of 70.0% reached. Total coverage: 79.23%
35 passed in 9.40s
```

Два числа покриття: рядки — 79.23%, гілки — 79%.

**Свідомо непокриті місця:**
1. app/api/auth.py (refresh/logout, 194-223, 247-258) — складні сценарії ротації refresh-токенів, які вимагають окремого тесту з маніпуляцією часом; залишено на майбутнє.
2. app/repositories/cultivar.py (50%) — CRUD-методи, які не є критичним шляхом (оновлення/видалення сорту).
3. app/services/external_check.py (69%) — реальний HTTP-виклик (HttpExternalCheck), який у тестах підміняється моком; перевіряти його сенсу немає.

---

## 7. Висновок

У ході написання та запуску автоматизованих тестів для вебсервісу було виявлено суттєвий дефект у глобальному обробнику винятків on_app_error (модуль app/main.py) для винятку DependencyUnavailable (503 Service Unavailable). За контрактом API у разі таймауту або недоступності зовнішнього сервісу перевірки реєстраційних кодів відповідь зі статусом 503 мала містити HTTP-заголовок Retry-After із рекомендованим часом повторної спроби. Проте в обробнику помилок AppError інструкція return problem(...) виконувалася до перевірки атрибута retry_after та встановлення заголовка response.headers["Retry-After"]. У результаті блок формування заголовка був недосяжним кодом, і клієнт отримував відповідь 503 без обов’язкового заголовка Retry-After.

Ручна перевірка через Swagger UI не виявляла цей дефект із двох причин. По-перше, у браузерному інтерфейсі Swagger UI розробник зазвичай перевіряє «щасливий шлях» (успішне створення запису зі статусом 201) або типові помилки валідації вхідних даних (422), а не аварійні стани зовнішніх мережевих залежностей на кшталт httpx.ReadTimeout. Відтворити таймаут стороннього HTTP-шлюзу вручну без підміни залежності або вимкнення мережі практично неможливо, а за відсутності мережі запит падав із необробленою помилкою з’єднання (ConnectError) до спрацювання таймера очікування. По-друге, під час ручного тестування через Swagger UI увага зазвичай зосереджується на HTTP-статусі та JSON-тілі відповіді (detail, status, type), тоді як відсутність окремого службового заголовка Retry-After у списку заголовків відповіді легко залишається непоміченою без автоматизованої перевірки assert "Retry-After" in res.headers.