# Lab 12 — вариант 12: Успеваемость (groupId + semester)

Сравнение чтения по `groupId` + `semester` в коллекции `grades` без составного индекса и с ним
`{groupId: 1, semester: 1}`. Closed-loop benchmark, 1/4/8 клиентов, 3 повтора, warm-up 40 запросов.

## Запуск
    python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    python seed.py          # 50000 синтетических документов, seed=42
    python benchmark.py

## Workload
- AP-01 (главный): найти записи успеваемости группы за семестр (`limit 100`).
- AP-02: запись по `_id`. AP-03: подсчёт записей группы.
- Набор из 400 запросов (groupId 1..40, semester 1..8) фиксирован seed=42 и одинаков в обоих режимах.

## Гипотеза и SLO
Составной индекс уменьшит totalDocsExamined и P95 для AP-01. SLO (пример, скорректируйте): P95 <= 50 мс, ошибки 0%.

## Выходные файлы
results.csv (по повторам), summary.csv (медианы + P95 по объединённым сырым данным), raw_latencies.csv,
explain_no_index.json / explain_with_index.json, env_info.json (версия MongoDB, размер индекса, стоимость вставки), charts/.

## Ограничения
Python-потоки (GIL) и клиент на той же машине, что и БД; closed-loop, а не open-loop RPS; кэш WiredTiger греется между режимами.
Перед отправкой: README, benchmark.py, seed.py, requirements.txt, results.csv, charts/, report.pdf.
