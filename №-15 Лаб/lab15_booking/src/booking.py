"""Сервис бронирования (вариант 5, MongoDB).

Модель: коллекция bookings, один документ = одна бронь на один слот.
Слоты не хранятся: они вычисляются из расписания (SLOT_HOURS) минус активные брони.
Источник истины по занятости слота - уникальный частичный индекс.
"""
import os
from datetime import datetime, timedelta

from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, ServerSelectionTimeoutError, AutoReconnect

DAY_START_HOUR = 9
DAY_END_HOUR = 18          # последний слот начинается в 17:00
SLOT_HOURS = range(DAY_START_HOUR, DAY_END_HOUR)


class SlotTaken(Exception):
    """Слот уже занят активной бронью (ошибка E11000 на уровне БД)."""


class StorageUnavailable(Exception):
    """БД недоступна - контролируемая ошибка для вызывающего кода."""


def get_db(uri=None, timeout_ms=3000):
    client = MongoClient(uri or os.environ["MONGO_URI"], serverSelectionTimeoutMS=timeout_ms)
    return client, client[os.environ.get("MONGO_DB", "lab15_booking")]


def ensure_indexes(db):
    # Запрет дублей: одна АКТИВНАЯ бронь на (ресурс, начало слота).
    # partialFilterExpression позволяет заново забронировать слот после отмены.
    db.bookings.create_index(
        [("resourceId", 1), ("slotStart", 1)],
        unique=True,
        partialFilterExpression={"status": "active"},
        name="uniq_active_slot",
    )


def _guard(fn):
    def wrapper(*a, **kw):
        try:
            return fn(*a, **kw)
        except (ServerSelectionTimeoutError, AutoReconnect) as e:
            raise StorageUnavailable(f"MongoDB недоступна: {e.__class__.__name__}") from e
    wrapper.__name__ = fn.__name__
    return wrapper


@_guard
def book(db, resource_id, user_id, slot_start: datetime):
    """CREATE. Атомарность и защита от гонок обеспечивает уникальный индекс."""
    doc = {"resourceId": resource_id, "userId": user_id, "slotStart": slot_start,
           "status": "active", "createdAt": datetime.utcnow()}
    try:
        return db.bookings.insert_one(doc).inserted_id
    except DuplicateKeyError as e:
        raise SlotTaken(f"{resource_id} @ {slot_start:%Y-%m-%d %H:%M} уже занят") from e


@_guard
def get_user_bookings(db, user_id):
    """READ. Частый запрос: «мои активные брони»."""
    return list(db.bookings.find({"userId": user_id, "status": "active"}).sort("slotStart", 1))


@_guard
def cancel(db, resource_id, slot_start):
    """UPDATE. Отмена освобождает слот (запись выпадает из частичного индекса)."""
    r = db.bookings.update_one(
        {"resourceId": resource_id, "slotStart": slot_start, "status": "active"},
        {"$set": {"status": "cancelled", "cancelledAt": datetime.utcnow()}})
    return r.modified_count == 1


@_guard
def delete_test_booking(db, resource_id, slot_start):
    """DELETE. Только для тестовых данных."""
    return db.bookings.delete_many({"resourceId": resource_id, "slotStart": slot_start}).deleted_count


@_guard
def free_slots(db, resource_id, day: datetime):
    """Сценарий 1: свободные слоты ресурса на день."""
    d0 = datetime(day.year, day.month, day.day)
    d1 = d0 + timedelta(days=1)
    taken = {b["slotStart"] for b in db.bookings.find(
        {"resourceId": resource_id, "status": "active", "slotStart": {"$gte": d0, "$lt": d1}},
        {"slotStart": 1})}
    return [d0 + timedelta(hours=h) for h in SLOT_HOURS if d0 + timedelta(hours=h) not in taken]


@_guard
def first_free_slot(db, resource_id, from_day: datetime, days=14):
    """Сценарий 2: ближайший свободный слот ресурса."""
    for i in range(days):
        s = free_slots(db, resource_id, from_day + timedelta(days=i))
        if s:
            return s[0]
    return None


@_guard
def resources_free_at(db, resource_ids, slot_start):
    """Сценарий 3: какие ресурсы свободны в конкретное время."""
    busy = {b["resourceId"] for b in db.bookings.find(
        {"resourceId": {"$in": list(resource_ids)}, "slotStart": slot_start, "status": "active"},
        {"resourceId": 1})}
    return [r for r in resource_ids if r not in busy]
