"""Функциональные тесты (протокол из раздела 5 задания).
Запуск: python -m pytest -v   (нужны MONGO_URI; для теста прав - RO_MONGO_URI)."""
import os
import threading
from datetime import datetime
import pytest
from pymongo.errors import OperationFailure
from src import booking as b

S = datetime(2026, 3, 2, 10)
R = "room-test"

@pytest.fixture()
def db():
    client, d = b.get_db()
    d = client["lab15_booking_test"]
    d.bookings.delete_many({})
    b.ensure_indexes(d)
    yield d
    d.bookings.delete_many({})
    client.close()

def test_create(db):
    assert b.book(db, R, 1001, S) is not None

def test_duplicate_key_e11000(db):
    b.book(db, R, 1001, S)
    with pytest.raises(b.SlotTaken):
        b.book(db, R, 1002, S)
    assert db.bookings.count_documents({"resourceId": R, "slotStart": S}) == 1

def test_read_and_update(db):
    b.book(db, R, 1001, S)
    assert [x["slotStart"] for x in b.get_user_bookings(db, 1001)] == [S]
    assert b.cancel(db, R, S) is True
    assert b.get_user_bookings(db, 1001) == []
    assert db.bookings.find_one({"resourceId": R})["status"] == "cancelled"

def test_delete(db):
    b.book(db, R, 1001, S)
    assert b.delete_test_booking(db, R, S) == 1
    assert db.bookings.count_documents({"resourceId": R}) == 0

def test_free_slots_excludes_booked_and_cancel_frees(db):
    assert S in b.free_slots(db, R, S)
    b.book(db, R, 1001, S)
    assert S not in b.free_slots(db, R, S)
    assert len(b.free_slots(db, R, S)) == len(b.SLOT_HOURS) - 1
    b.cancel(db, R, S)
    assert S in b.free_slots(db, R, S)
    b.book(db, R, 1002, S)  # повторная бронь после отмены разрешена

def test_first_free_and_resources_free_at(db):
    b.book(db, R, 1001, S)
    assert b.resources_free_at(db, [R, "room-x"], S) == ["room-x"]
    assert b.first_free_slot(db, R, datetime(2026, 3, 2)) == datetime(2026, 3, 2, 9)

def test_race_only_one_winner(db):
    results = []
    def worker(uid):
        try:
            b.book(db, R, uid, S); results.append("ok")
        except b.SlotTaken:
            results.append("taken")
    ts = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert results.count("ok") == 1 and results.count("taken") == 19

@pytest.mark.skipif("RO_MONGO_URI" not in os.environ, reason="нужен RO_MONGO_URI")
def test_readonly_user_cannot_write():
    client, _ = b.get_db(os.environ["RO_MONGO_URI"])
    ro = client[os.environ.get("MONGO_DB", "lab15_booking")]
    ro.bookings.find_one()  # чтение разрешено
    with pytest.raises(OperationFailure) as e:  # отказ доступа, а не «нет ресурса»
        ro.bookings.insert_one({"resourceId": "x", "slotStart": S, "status": "active"})
    assert e.value.code == 13

def test_db_unavailable_controlled_error():
    client, d = b.get_db("mongodb://localhost:1/?serverSelectionTimeoutMS=500", 500)
    with pytest.raises(b.StorageUnavailable):
        b.book(d, R, 1001, S)
