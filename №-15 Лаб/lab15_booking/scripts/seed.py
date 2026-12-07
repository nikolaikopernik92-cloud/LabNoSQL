"""Загрузка синтетических данных: 10 ресурсов, пользователи 1001-1100, >=1200 броней."""
import random
from datetime import datetime, timedelta
from src.booking import get_db, ensure_indexes, SLOT_HOURS

RESOURCES = [f"room-{i:02d}" for i in range(1, 11)]
N = 1200
random.seed(42)  # воспроизводимость

def main():
    client, db = get_db()
    db.bookings.delete_many({})
    ensure_indexes(db)
    base = datetime(2026, 1, 12)
    all_slots = [(r, base + timedelta(days=d, hours=h))
                 for r in RESOURCES for d in range(30) for h in SLOT_HOURS]
    docs = [{"resourceId": r, "userId": 1001 + random.randrange(100), "slotStart": s,
             "status": random.choices(["active", "cancelled"], [9, 1])[0],
             "createdAt": datetime(2026, 1, 1)} for r, s in random.sample(all_slots, N)]
    db.bookings.insert_many(docs)
    print("loaded", db.bookings.count_documents({}), "bookings;",
          "versions: mongo", client.server_info()["version"])

if __name__ == "__main__":
    main()
