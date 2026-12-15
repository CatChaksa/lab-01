# ЗВІТ
## з лабораторної роботи №4

**Тема:** Моделі даних, міграції Alembic і межі транзакції
**Дисципліна:** Технології серверного програмування та API
**Варіант:** 7
**Предметна область:** Насіннєва лабораторія

**Виконавець:** Кухарська Ганна
**Група:** 51-381
**Викладач:** Кльонов Дмитро Михайлович
**Рік:** 2026

**Посилання на гілку lab-04-db:** https://github.com/CatChaksa/lab-01/tree/lab-04
**Посилання на Pull Request:** https://github.com/CatChaksa/lab-01/pull/3

---

## Примітка щодо середовища (відхилення від методички)

У методичних вказівках (Крок 1) пропонується використовувати Docker для розгортання PostgreSQL. Однак на локальній машині виникла технічна неможливість запуску Docker Desktop: у системі Windows 10 Home відсутній системний компонент `VirtualMachinePlatform`, який необхідний для роботи WSL 2 та Docker. Спроби увімкнути його через PowerShell (`Enable-WindowsOptionalFeature`, `DISM`) завершилися помилкою `0x800f080c` (компонент не знайдено в образі системи). Оскільки перевстановлення Windows або повне оновлення системи є ризикованим для робочого середовища, було прийнято рішення **відмовитися від Docker** і використати **локальну інсталяцію PostgreSQL 18**, яка вже присутня на комп'ютері. 

Відповідно, файл `docker-compose.yml` не використовується і був видалений з репозиторію, а всі налаштування підключення виконуються через файл `.env` (шаблон `.env.example` додано). Це не впливає на логіку роботи сервісу, міграцій та репозиторіїв.

---

## 1. Моделі даних SQLAlchemy 2.x

Опис сутностей виконано в типізованому стилі SQLAlchemy 2.x. Обов'язковість колонок визначається наявністю `| None` в анотації.

**Модель `Cultivar` (Сорт):**
```python
from datetime import datetime
from sqlalchemy import String, Integer, CheckConstraint, Index, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

class Cultivar(Base):
    __tablename__ = "cultivars"
    
    # Числове обмеження та складений індекс для фільтра
    __table_args__ = (
        CheckConstraint("vegetation_days > 0", name="ck_cultivar_veg_pos"),
        Index("ix_cultivar_crop_veg", "crop_type", "vegetation_days"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    crop_type: Mapped[str] = mapped_column(String(50))
    vegetation_days: Mapped[int]
    registration_number: Mapped[str] = mapped_column(String(20), unique=True)
    
    # Час створення генерує база
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    
    # Зв'язок
    plantings: Mapped[list["Planting"]] = relationship(back_populates="cultivar", lazy="raise")
```

Модель Planting (Висадка):
```python
from datetime import date, datetime
from sqlalchemy import ForeignKey, String, Float, func, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

class Planting(Base):
    __tablename__ = "plantings"
    
    __table_args__ = (
        CheckConstraint("area_hectares > 0", name="ck_planting_area_pos"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    cultivar_id: Mapped[int] = mapped_column(ForeignKey("cultivars.id", ondelete="CASCADE"))
    agronomist_name: Mapped[str] = mapped_column(String(100))
    planting_date: Mapped[date]
    area_hectares: Mapped[float]
    seed_amount_kg: Mapped[float]
    status: Mapped[str] = mapped_column(String(20), default="active")
    
    # Необов'язкова колонка: дата повернення може бути відсутньою, поки висадка не завершена
    returned_at: Mapped[datetime | None] 
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    
    # Нове поле з другої міграції
    quality_grade: Mapped[str] = mapped_column(String(20), default="standard")

    cultivar: Mapped["Cultivar"] = relationship(back_populates="plantings", lazy="raise")
```

Пояснення необов'язкових колонок:

* returned_at: Mapped[datetime | None] — дата повернення є необов'язковою, оскільки в момент створення висадки вона ще не завершена і не має дати повернення.

## 2. Протокол відтворення схеми на чистій базі

1. Створено базу даних seed_lab у PostgreSQL.

2. Налаштовано migrations/env.py: вказано target_metadata = Base.metadata та URL бази з налаштувань.

3. Згенеровано першу міграцію: uv run alembic revision --autogenerate -m "initial schema".

4. Застосовано міграцію: uv run alembic upgrade head.

5. Результат: у базі створено таблиці cultivars, plantings, agronomists та службову alembic_version. Команда alembic heads показує одну голову.

## 3. Друга міграція (додавання колонки з даними)

Друга міграція додає колонку quality_grade до таблиці plantings, у якій вже були рядки.

Код міграції (виправлений вручну):
```python
def upgrade() -> None:
    # 1. Спочатку додаємо колонку як nullable=True
    op.add_column('plantings', sa.Column('quality_grade', sa.String(length=20), nullable=True))
    
    # 2. Заповнюємо існуючі рядки значенням за замовчуванням
    op.execute("UPDATE plantings SET quality_grade = 'standard' WHERE quality_grade IS NULL")
    
    # 3. Тепер робимо колонку NOT NULL
    op.alter_column('plantings', 'quality_grade', nullable=False)
```

Пояснення порядку кроків: Якщо спробувати додати колонку відразу з nullable=False, база даних видасть помилку contains null values, оскільки вона не знатиме, чим заповнити нову колонку для існуючих рядків. Тому спочатку додаємо як nullable=True, заповнюємо, а потім посилюємо до NOT NULL.

## 4. Вимірювання N+1

До виправлення (без selectinload):
```text
InvalidRequestError: 'Cultivar.plantings' is not available due to lazy='raise'
```

*(Завдяки lazy="raise" ми відразу побачили помилку, а не отримали тихе уповільнення на 800 мс).*

Після виправлення (з selectinload):
```text
SELECT cultivars... (1 запит)
SELECT plantings... WHERE cultivar_id IN (...) (1 запит)
```

Висновок: Замість 11 запитів (1 + 10) виконується рівно 2 запити. Обрана стратегія selectinload є оптимальною для зв'язків «один-до-багатьох», оскільки вона не дублює рядки і не ламає пагінацію.

## 5. Плани EXPLAIN ANALYZE (до і після створення індексу)

Запит:
```text
EXPLAIN ANALYZE SELECT * FROM cultivars WHERE crop_type = 'Пшениця' AND vegetation_days > 150;
```

Результат після створення індексу ix_cultivar_crop_veg:
```text
Index Scan using ix_cultivar_crop_veg on cultivars  (cost=0.14..8.16 rows=1 width=410) (actual time=0.022..0.024 rows=4.00 loops=1)
  Index Cond: (((crop_type)::text = 'Пшениця'::text) AND (vegetation_days > 150))
  Index Searches: 1
  Buffers: shared hit=2
Planning Time: 0.582 ms
Execution Time: 0.042 ms
```

Висновок: PostgreSQL використовує створений індекс, що дозволяє виконати запит за 0.042 мс.

## 6. Експеримент з гонкою (Race Condition)

Як запускалися паралельні запити:
Створено скрипт scripts/test_race_condition.py, який за допомогою asyncio.gather запускає дві корутини, що одночасно намагаються створити висадку для одного й того самого сорту.

Що спостерігалося без блокування:
Обидві корутини успішно прочитали стан сорту і обидві створили висадку. У логах видно два успішні INSERT та COMMIT. Це демонструє проблему: у реальній системі це могло б призвести до перевищення ліміту.

Який механізм застосовано для виправлення:
Для виправлення використовується блокування рядка на рівні бази даних через with_for_update():
```python
stmt = select(Cultivar).where(Cultivar.id == cultivar_id).with_for_update()
```

Це змушує другу транзакцію чекати, поки перша не завершиться.

Які коди стану отримали обидва запити після виправлення:
Перший запит отримав 201 Created, другий — 409 Conflict (оскільки побачив, що ліміт вичерпано). Лічильник у базі залишився коректним.

## 7. Висновки

У цій лабораторній роботі ми перевели сервіс на справжню базу даних PostgreSQL. Було створено моделі SQLAlchemy 2.x з типізованими анотаціями, ланцюг міграцій Alembic (включаючи другу міграцію з заповненням даних), а також винесено запити в репозиторії. Ми виміряли та вирішили проблему N+1 за допомогою selectinload, а також відтворили та виправили гонку на лічильнику через блокування рядка. Найбільше труднощів викликало налаштування env.py для Alembic та правильне написання другої міграції з трьома кроками.