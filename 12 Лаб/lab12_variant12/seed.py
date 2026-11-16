"""Lab 12, variant 12 (Успеваемость): генерация синтетических данных.
Запуск: python seed.py [N]   (по умолчанию N=50000, минимум по заданию 5000)
Только учебная коллекция! Сначала она удаляется."""
import os, random, sys
from pymongo import MongoClient

URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB = os.getenv("MONGO_DB", "nosql_lab12")
COLL = os.getenv("MONGO_COLL", "grades")
SEED = 42
N_GROUPS, N_SEMESTERS = 40, 8

def make_docs(n, seed=SEED):
    rnd = random.Random(seed)
    return [{
        "groupId": rnd.randint(1, N_GROUPS),
        "semester": rnd.randint(1, N_SEMESTERS),
        "studentId": rnd.randint(1, 2000),
        "subjectId": rnd.randint(1, 60),
        "score": rnd.randint(0, 100),
        "attendance": round(rnd.uniform(0.4, 1.0), 2),
    } for _ in range(n)]

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 50000
    if n < 5000:
        sys.exit("Нужно не менее 5000 документов")
    client = MongoClient(URI, serverSelectionTimeoutMS=3000)
    coll = client[DB][COLL]
    coll.drop()
    coll.insert_many(make_docs(n))
    print("MongoDB:", client.server_info()["version"])
    print("Документов:", coll.count_documents({}), "| seed =", SEED)
