# Критичний шлях (Насіннєва лабораторія)

| Маршрут | Чого коштує помилка | Який тест покриває |
| :--- | :--- | :--- |
| `POST /api/v1/auth/register` | Створення акаунта з хешем пароля; помилка → користувач не може увійти | `test_auth_register` |
| `POST /api/v1/auth/token` | Видача токенів; помилка → жоден захищений маршрут не працює | `test_auth_login` |
| `POST /api/v1/cultivars` | Створення сорту; помилка → втрата довідкових даних | `test_cultivar_create` |
| `POST /api/v1/plantings` | Створення висадки; помилка → втрата облікових даних | `test_planting_create` |
| `PATCH /api/v1/plantings/{id}` | Оновлення висадки; помилка → некоректні дані в обліку | `test_planting_update` |
| `DELETE /api/v1/plantings/{id}` | Видалення висадки; помилка → втрата даних | `test_planting_delete` |
| `GET /api/v1/plantings/{id}` | Читання чужої висадки → BOLA/IDOR | `test_foreign_planting_not_found` |