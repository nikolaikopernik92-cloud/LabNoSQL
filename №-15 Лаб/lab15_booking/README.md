# Лаб. №15, вариант 5 - «Бронирование» (MongoDB)

Поиск свободных слотов + запрет дублей брони. Python 3.10+, MongoDB 7 (локально/учебный стенд).

## Запуск
```bash
docker run -d --name mongo-lab15 -p 27017:27017 mongo:7      # локальный стенд
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # для простого запуска без авторизации:
export MONGO_URI="mongodb://localhost:27017"
python -m scripts.seed        # 1200 синтетических броней, seed=42
python -m pytest -v           # функциональные тесты
python -m scripts.bench       # бенчмарк -> results/bench_raw.csv, results/p95.png
```
Тест прав: создайте пользователей через `scripts/setup_users.js` (при включённой авторизации,
`mongod --auth`) и задайте `RO_MONGO_URI`; без него тест пропускается.
Тест недоступности БД использует закрытый порт - стенд останавливать не нужно.
Зафиксируйте версии: `python --version`, `pip show pymongo`, `db.version()`.

## Модель и сценарии доступа
Документ: `{resourceId, userId, slotStart, status: active|cancelled, createdAt}`.
1. Свободные слоты ресурса на день (`free_slots`) - индекс `uniq_active_slot`.
2. Ближайший свободный слот (`first_free_slot`).
3. Свободные ресурсы на время (`resources_free_at`).
4. «Мои брони» (`get_user_bookings`) - частый запрос для бенчмарка.
CRUD: `book` / `get_user_bookings` / `cancel` / `delete_test_booking`.

## Ограничения
Прототип без конкурентного нагрузочного теста; слоты фиксированные (1 час, 9-18);
нет транзакций на многослотовые брони; время хранится в UTC без часовых поясов.
