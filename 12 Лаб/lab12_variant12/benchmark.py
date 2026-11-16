"""Lab 12, variant 12 (Успеваемость): фильтр groupId + semester.
Closed-loop benchmark: без индекса -> с индексом {groupId:1, semester:1}.
Запуск: python seed.py && python benchmark.py
Результаты: results.csv, raw_latencies.csv, summary.csv, explain_*.json, charts/"""
import csv, json, math, os, random, statistics, sys
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from pymongo import MongoClient, ASCENDING
from seed import make_docs, N_GROUPS, N_SEMESTERS

URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB = os.getenv("MONGO_DB", "nosql_lab12")
COLL = os.getenv("MONGO_COLL", "grades")
INDEX_NAME = "lab12_groupId_semester"
INDEX_KEYS = [("groupId", ASCENDING), ("semester", ASCENDING)]
WORKERS = [1, 4, 8]          # при нехватке ресурсов: [1, 2, 4] + пояснение в отчёте
REPEATS, N_QUERIES, WARMUP, LIMIT = 3, 400, 40, 100
EXPLAIN_Q = {"groupId": 10, "semester": 5}
_rnd = random.Random(42)     # один и тот же набор запросов в обоих режимах
QUERIES = [{"groupId": _rnd.randint(1, N_GROUPS), "semester": _rnd.randint(1, N_SEMESTERS)}
           for _ in range(N_QUERIES)]

def percentile(v, p):
    v = sorted(v)
    if not v: return float("nan")
    idx = (len(v) - 1) * p / 100
    lo, hi = math.floor(idx), math.ceil(idx)
    return v[lo] + (v[hi] - v[lo]) * (idx - lo)

def one(coll, q):
    t = perf_counter()
    try:
        list(coll.find(q).limit(LIMIT))
        return ((perf_counter() - t) * 1000, True)
    except Exception:
        return ((perf_counter() - t) * 1000, False)

def run_once(coll, workers):
    for q in QUERIES[:WARMUP]:            # warm-up отдельно, не входит в измерения
        one(coll, q)
    t0 = perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        res = list(pool.map(lambda q: one(coll, q), QUERIES))
    sec = perf_counter() - t0
    lat = [ms for ms, ok in res if ok]
    row = {"workers": workers, "attempts": len(res), "success": len(lat),
           "errors": len(res) - len(lat), "duration_s": round(sec, 4),
           "rps": len(lat) / sec, "p50": percentile(lat, 50),
           "p95": percentile(lat, 95), "p99": percentile(lat, 99)}
    return row, lat

def stages(node):
    out = []
    if isinstance(node, dict):
        if "stage" in node: out.append(node["stage"])
        for v in node.values(): out += stages(v)
    elif isinstance(node, list):
        for v in node: out += stages(v)
    return out

def explain(db, coll, mode):
    out = db.command({"explain": {"find": coll.name, "filter": EXPLAIN_Q, "limit": LIMIT},
                      "verbosity": "executionStats"})
    with open(f"explain_{mode}.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2, default=str)
    es = out["executionStats"]
    info = {"stages": " > ".join(dict.fromkeys(stages(out["queryPlanner"]["winningPlan"]))),
            "nReturned": es["nReturned"], "totalDocsExamined": es["totalDocsExamined"],
            "totalKeysExamined": es["totalKeysExamined"],
            "executionTimeMillis": es["executionTimeMillis"]}
    print(f"[explain {mode}]", info)
    return info

def write_cost(db, with_index, n=5000, reps=3):
    """Время вставки n документов во временную коллекцию без/с индексом."""
    times = []
    for r in range(reps):
        tmp = db["grades_writetest"]; tmp.drop()
        if with_index: tmp.create_index(INDEX_KEYS)
        docs = make_docs(n, seed=1000 + r)
        t = perf_counter(); tmp.insert_many(docs); times.append(perf_counter() - t)
        tmp.drop()
    return statistics.median(times)

def plots(summary):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.makedirs("charts", exist_ok=True)
    for key, ylabel, fname in (("p95_pooled", "P95, мс", "p95.png"),
                               ("rps_median", "Throughput, запросов/с", "throughput.png")):
        plt.figure(figsize=(6, 4))
        for mode, label in (("no_index", "Без индекса"), ("with_index", "С индексом")):
            rows = [s for s in summary if s["mode"] == mode]
            plt.plot([r["workers"] for r in rows], [r[key] for r in rows], marker="o", label=label)
        plt.xlabel("Число клиентов"); plt.ylabel(ylabel); plt.grid(True, alpha=.3)
        plt.xticks(WORKERS); plt.legend(); plt.tight_layout()
        plt.savefig(f"charts/{fname}", dpi=150); plt.close()

def main():
    client = MongoClient(URI, serverSelectionTimeoutMS=3000)
    db = client[DB]; coll = db[COLL]
    version = client.server_info()["version"]
    n_docs = coll.count_documents({})
    print("MongoDB", version, "| документов:", n_docs)
    if n_docs < 5000: sys.exit("Сначала запустите seed.py (нужно >= 5000 документов)")

    rows, raw, extra = [], [], {"mongodb": version, "docs": n_docs}
    for mode in ("no_index", "with_index"):
        if mode == "no_index":
            if INDEX_NAME in coll.index_information(): coll.drop_index(INDEX_NAME)  # только свой индекс
        else:
            coll.create_index(INDEX_KEYS, name=INDEX_NAME)
            try: extra["index_size_bytes"] = db.command("collStats", COLL)["indexSizes"].get(INDEX_NAME)
            except Exception as e: extra["index_size_bytes"] = f"n/a ({e})"
        extra[f"explain_{mode}"] = explain(db, coll, mode)
        extra[f"insert_5000_median_s_{mode}"] = write_cost(db, mode == "with_index")
        for w in WORKERS:
            for rep in range(1, REPEATS + 1):
                row, lat = run_once(coll, w)
                row.update(mode=mode, repeat=rep); rows.append(row)
                raw += [(mode, w, rep, round(x, 4)) for x in lat]
                print(mode, w, rep, {k: round(v, 2) if isinstance(v, float) else v for k, v in row.items()})

    cols = ["mode", "workers", "repeat", "attempts", "success", "errors", "duration_s", "rps", "p50", "p95", "p99"]
    with open("results.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=cols); wr.writeheader()
        wr.writerows({c: r[c] for c in cols} for r in rows)
    with open("raw_latencies.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f); wr.writerow(["mode", "workers", "repeat", "latency_ms"]); wr.writerows(raw)

    summary = []
    for mode in ("no_index", "with_index"):
        for w in WORKERS:
            rs = [r for r in rows if r["mode"] == mode and r["workers"] == w]
            pooled = [x[3] for x in raw if x[0] == mode and x[1] == w]
            att = sum(r["attempts"] for r in rs)
            summary.append({"mode": mode, "workers": w,
                "rps_median": statistics.median(r["rps"] for r in rs),
                "p50_median": statistics.median(r["p50"] for r in rs),
                "p95_median_of_runs": statistics.median(r["p95"] for r in rs),
                "p95_pooled": percentile(pooled, 95), "p99_pooled": percentile(pooled, 99),
                "error_rate_pct": 100 * sum(r["errors"] for r in rs) / att})
    with open("summary.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(summary[0])); wr.writeheader(); wr.writerows(summary)

    print("\nУлучшение P95 (медиана трёх запусков), %:")
    for w in WORKERS:
        b = next(s for s in summary if s["mode"] == "no_index" and s["workers"] == w)["p95_median_of_runs"]
        a = next(s for s in summary if s["mode"] == "with_index" and s["workers"] == w)["p95_median_of_runs"]
        print(f"  {w} клиентов: {(b - a) / b * 100:.1f}%")
    with open("env_info.json", "w", encoding="utf-8") as f: json.dump(extra, f, ensure_ascii=False, indent=2)
    plots(summary)
    print("Готово: results.csv, summary.csv, raw_latencies.csv, env_info.json, explain_*.json, charts/")

if __name__ == "__main__":
    main()
