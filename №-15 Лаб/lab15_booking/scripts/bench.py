"""Микробенчмарк (последовательный, не конкурентный).
Запрос: «активные брони пользователя» find({userId, status:'active'}).
До: без индекса по userId (COLLSCAN). После: индекс {userId:1, status:1}.
Обязательный уникальный индекс uniq_active_slot НЕ удаляется ни в одном режиме.
Все числа ниже получаются только из реальных замеров."""
import csv, os
from math import ceil
from time import perf_counter
from src.booking import get_db, ensure_indexes

REPEATS, OPS, WARMUP = 3, 200, 30
IDX = "userId_status"

def run_once(coll):
    lat, errors = [], 0
    start = perf_counter()
    for i in range(OPS):
        t = perf_counter()
        try:
            list(coll.find({"userId": 1001 + i % 100, "status": "active"}))
            lat.append((perf_counter() - t) * 1000)
        except Exception:
            errors += 1
    el = perf_counter() - start
    lat.sort()
    p = [lat[ceil(q * len(lat)) - 1] if lat else None for q in (0.5, 0.95, 0.99)]
    return p, len(lat) / el, errors

def main():
    client, db = get_db()
    client.admin.command("ping")
    ensure_indexes(db)
    coll = db.bookings
    assert coll.count_documents({}) >= 1000, "сначала scripts/seed.py"
    rows = []
    for mode in ("До", "После"):
        if mode == "До":
            try: coll.drop_index(IDX)
            except Exception: pass
        else:
            coll.create_index([("userId", 1), ("status", 1)], name=IDX)
        plan = coll.find({"userId": 1001, "status": "active"}).explain("executionStats")
        st = plan["queryPlanner"]["winningPlan"]
        print(mode, "plan:", st.get("stage"), st.get("inputStage", {}).get("stage"),
              "docsExamined:", plan["executionStats"]["totalDocsExamined"])
        for _ in range(WARMUP):
            list(coll.find({"userId": 1001, "status": "active"}))
        for rep in range(1, REPEATS + 1):
            (p50, p95, p99), ops, err = run_once(coll)
            rows.append([mode, rep, p50, p95, p99, ops, err])
            print(f"{mode}/{rep}: P50={p50:.3f} P95={p95:.3f} P99={p99:.3f} ms, {ops:.0f} ops/s, errors={err}")
    os.makedirs("results", exist_ok=True)
    with open("results/bench_raw.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["mode", "repeat", "p50_ms", "p95_ms", "p99_ms", "ops_s", "errors"]); w.writerows(rows)
    try:
        import matplotlib; matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        labels = [f"{r[0]}-{r[1]}" for r in rows]
        plt.bar(labels, [r[3] for r in rows], color=["#c66" if r[0] == "До" else "#6a6" for r in rows])
        plt.ylabel("P95, мс"); plt.title("P95 по режимам"); plt.tight_layout()
        plt.savefig("results/p95.png", dpi=150)
    except ImportError:
        pass
    client.close()

if __name__ == "__main__":
    main()
