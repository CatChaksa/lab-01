# ЗВІТ
## з лабораторної роботи №2

**Тема:** Маршрути, схеми Pydantic і механізм залежностей
**Дисципліна:** Технології серверного програмування та API
**Варіант:** 7
**Предметна область:** Насіннєва лабораторія

**Виконавець:** Кухарська Ганна
**Група:** 51-381
**Викладач:** Кльонов Дмитро Михайлович
**Рік:** 2026

**Посилання на репозиторій (гілка lab-02):** https://github.com/CatChaksa/lab-01/tree/lab-02
**Посилання на Pull Request:** https://github.com/CatChaksa/lab-01/pull/1

---

## 1. Сутності та маршрути

**Головна сутність:** Сорт рослини (Cultivar)
**Пов'язана сутність:** Висадка партії (Planting)

**Маршрути для Cultivar:**
*   `GET /api/v1/cultivars` — 200, вхід: Query (limit, offset), вихід: `list[CultivarPublic]`
*   `GET /api/v1/cultivars/{id}` — 200, вхід: Path, вихід: `CultivarPublic`
*   `POST /api/v1/cultivars` — 201, вхід: `CultivarCreate`, вихід: `CultivarPublic`
*   `PATCH /api/v1/cultivars/{id}` — 200, вхід: `CultivarUpdate`, вихід: `CultivarPublic`
*   `DELETE /api/v1/cultivars/{id}` — 204, вхід: Path, вихід: `None`

**Маршрути для Planting (захищені на рівні роутера):**
*   `GET /api/v1/plantings` — 200, вхід: Query, вихід: `list[PlantingPublic]`
*   `GET /api/v1/plantings/{id}` — 200, вхід: Path, вихід: `PlantingPublic`
*   `POST /api/v1/plantings` — 201, вхід: `PlantingCreate`, вихід: `PlantingPublic`
*   `PATCH /api/v1/plantings/{id}` — 200, вхід: `PlantingUpdate`, вихід: `PlantingPublic`
*   `DELETE /api/v1/plantings/{id}` — 204, вхід: Path, вихід: `None`

## 2. Схеми Pydantic головної сутності (Cultivar)

```python
from pydantic import BaseModel, Field, ConfigDict, field_validator

class CultivarBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=2, max_length=100,
        examples=["Пшениця озима Миронівська"],
        description="Назва сорту рослини"
    )
    crop_type: str = Field(
        min_length=3, max_length=50,
        examples=["Пшениця"],
        description="Культура (пшениця, кукурудза, соняшник тощо)"
    )
    vegetation_days: int = Field(
        ge=30, le=365,
        examples=[280],
        description="Вегетаційний період у днях. ge=30 (не менше місяця), le=365 (не більше року)"
    )
    registration_number: str = Field(
        pattern=r"^\d{6,10}$",
        examples=["12345678"],
        description="Реєстраційний номер сорту (6-10 цифр)"
    )

    @field_validator("name", "crop_type")
    @classmethod
    def normalize_string(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Поле не може складатися лише з пробілів")
        return v

class CultivarCreate(CultivarBase):
    pass

class CultivarUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(None, min_length=2, max_length=100)
    # ... (інші поля аналогічно)

class CultivarPublic(CultivarBase):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    id: int
```

Пояснення до меж: min_length=2 — відхиляє назви з однієї літери. ge=30, le=365 — вегетаційний період не може бути меншим за місяць або більшим за рік. pattern=r"^\d{6,10}$" — реєстраційний номер має бути виключно цифрами (6-10 символів).

## 3. Спільні залежності

```python
from typing import Annotated, AsyncIterator
from fastapi import Depends, Header, HTTPException, Query
from app.repos.memory import cultivars_db
from app.repos.cultivar import CultivarRepo

async def get_repo() -> AsyncIterator[CultivarRepo]:
    """Залежність, що надає репозиторій та гарантує прибирання."""
    repo = CultivarRepo(store=cultivars_db)
    try:
        yield repo
    finally:
        pass

RepoDep = Annotated[CultivarRepo, Depends(get_repo)]

async def get_current_user(x_token: str | None = Header(None, alias="X-Token")) -> str:
    """Заглушка поточного користувача."""
    if not x_token:
        raise HTTPException(status_code=401, detail="Заголовок X-Token відсутній")
    return f"user-{x_token}"

CurrentUser = Annotated[str, Depends(get_current_user)]

def pagination_params(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)) -> dict:
    return {"limit": limit, "offset": offset}

Pagination = Annotated[dict[str, int], Depends(pagination_params)]
```

**Фрагмент обробника до і після:**

До (без залежностей):
Обробник виконує 5 обов'язків: 1) створює CultivarRepo(), 2) вручну перевіряє заголовок X-Token, 3) вручну парсить limit та offset, 4) викликає бізнес-логіку, 5) формує відповідь.

```python
async def create_cultivar(request: Request, data: CultivarCreate):
    x_token = request.headers.get("X-Token")
    if not x_token:
        raise HTTPException(401)
    repo = CultivarRepo()
    # ... бізнес-логіка
```

Після (із залежностями):
Обробник виконує лише 1 обов'язок — бізнес-логіку. Усе інше бере на себе FastAPI.

```python
async def create_cultivar(
    data: CultivarCreate, 
    repo: RepoDep,        # готовий репозиторій
    user: CurrentUser,    # вже перевірений токен
    response: Response
) -> dict:
    # Тільки бізнес-логіка:
    new_cultivar = repo.create(data.model_dump())
    response.headers["Location"] = f"/api/v1/cultivars/{new_cultivar['id']}"
    return new_cultivar
```

## 4. Протоколи перевірки

1. Успішне створення (201 Created + Location):
```text
HTTP/1.1 201 Created
Response headers:
content-length: 125
content-type: application/json
date: Sat,12 Dec 2026 15:19:08 GMT
location: /api/v1/cultivars/1
server: uvicorn

Response body:
{"id":1,"name":"Тестовий сорт","crop_type":"Пшениця","vegetation_days":200,"registration_number":"123456"}
```

2. Порушення межі (422 Unprocessable Entity):
```text
HTTP/1.1 422 Unprocessable Entity
Response headers:
content-length: 454
content-type: application/json
server: uvicorn
 
Response body:
{
  "detail": [
    {
      "type": "string_too_short",
      "loc": ["body", "name"],
      "msg": "String should have at least 2 characters",
      "input": "А",
      "ctx": {"min_length": 2}
    },
    {
      "type": "less_than_equal",
      "loc": ["body", "vegetation_days"],
      "msg": "Input should be less than or equal to 365",
      "input": 400,
      "ctx": {"le": 365}
    },
    {
      "type": "string_pattern_mismatch",
      "loc": ["body", "registration_number"],
      "msg": "String should match pattern '^\\d{6,10}$'",
      "input": "abc",
      "ctx": {"pattern": "^\\d{6,10}$"}
    }
  ]
}
```

3. Часткове оновлення (PATCH):
```text
Запит: PATCH /api/v1/cultivars/1 з тілом {"vegetation_days": 250}

Відповідь:
HTTP/1.1 200 OK
content-type: application/json

Response body:
{"id":1,"name":"Тестовий сорт","crop_type":"Пшениця","vegetation_days":250,"registration_number":"123456"}
```

## 5. Тести

Результат виконання `pytest -q`:
```text
12 passed in 0.76s
```

Тест заборонених імпортів:

На коректному коді: тест test_layer_imports проходить успішно (входить до 12 passed).

Після навмисного порушення: якщо додати from fastapi import HTTPException у файл app/services/cultivar.py, тест падає з повідомленням:

```text
AssertionError: assert 'fastapi' not in content
'fastapi' is contained here:
from fastapi import HTTPException
1 failed, 11 passed in 1.09s
```

## 6. Висновки

Цього тижня перевірка даних перейшла з коду обробників у схеми Pydantic (валідатори, межі полів) та залежності (перевірка токена, отримання репозиторію). Найбільше труднощів викликало налаштування правильного розділення схем на вхід і вихід (щоб registration_number був у базовому класі), а також написання тестів для перевірки шарів.
