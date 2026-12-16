"""Замеры Q1–Q8: 2 СУБД × 2 объёма × 2 сценария (A без доп. индексов, B с
 индексами).

 Запуск из корня проекта после загрузчика (базы должны быть в сценарии A):


    .venv/bin/python bench/run_bench.py
    .venv/bin/python bench/run_bench.py --sizes small --runs 3    # быстрая
проба

Методика (ТЗ, раздел 6):
- соединение открывается заранее, до всех замеров;
- замер: time.perf_counter() перед execute и после fetchall, больше ничего
внутри;
- на каждую комбинацию 2 прогрева и 7 измерений, все сохраняются в CSV;
- для каждой базы: замеры A -> создание индексов (время отдельно) -> ANALYZE
-> замеры B;
- в конце индексы удаляются, база возвращается в сценарий A, чтобы замеры
можно было повторить.

Результаты: results/raw_measurements.csv и results/index_build.csv.
"""
import argparse
import csv
import gc
import re
import sqlite3
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "check")) # общие параметры и функции из части B

import psycopg    # noqa: E402

from check_results import EXPECTED_ROWS # noqa: E402
from common import DB_DIR, INDEXES_SQL, PARAMS, QUERIES, SIZES, extra_indexes, load_env, read_sql # noqa: E402


RESULTS = ROOT / "results"
EVENTS = {"small": 10_000, "large": 100_000}
ENGINES = ["postgres", "sqlite"]
RAW_FIELDS = ["timestamp", "engine", "size", "events", "scenario", "query", "phase", "run", "ms", "rows"]
INDEX_FIELDS = ["timestamp", "engine", "size", "events", "run", "create_ms", "analyze_ms"]


def index_names():
    """Имена индексов из sqls/indexes.sql, чтобы удалить их после замеров."""
    return re.findall(r"CREATE\s+INDEX\s+(\w+)", INDEXES_SQL.read_text(encoding="utf-8"), re.IGNORECASE)


def connect(engine, size):
    if engine == "postgres":
        load_env()
        # autocommit: каждый запрос выполняется сам по себе, без долгой транзакции
        return psycopg.connect(dbname=f"parceltrack_{size}", autocommit=True)
    path = DB_DIR / f"parceltrack_{size}.db"
    if not path.exists():
        sys.exit(f"Нет файла {path}: сначала запустите загрузчик для SQLite")
    return sqlite3.connect(path, isolation_level=None)    # isolation_level=None: autocommit


def run_sql_script(engine, conn, text):
    if engine == "postgres":
        conn.execute(text)
    else:
        conn.executescript(text)


def drop_indexes(engine, conn):
    for name in index_names():
        conn.execute(f"DROP INDEX IF EXISTS {name}")


def measure_query(engine, conn, size, scenario, query, warmup, runs, writer):
    sql = read_sql(engine, query)
    params = PARAMS[size]
    times = []
    for i in range(warmup + runs):
        phase = "warmup" if i < warmup else "measure"
        gc.disable() # сборщик мусора Python не вмешивается в замер
        start = time.perf_counter()
        rows = conn.execute(sql, params).fetchall()
        elapsed_ms = (time.perf_counter() - start) * 1000
        gc.enable()
        if len(rows) != EXPECTED_ROWS[size][query]:
            sys.exit(f"{engine} {size} {query}: {len(rows)} строк, ожидалось {EXPECTED_ROWS[size][query]}")
        writer.writerow({


            "timestamp": datetime.now().isoformat(timespec="seconds"), "engine": engine, "size": size,
            "events": EVENTS[size], "scenario": scenario, "query": query, "phase": phase,
            "run": i + 1 if phase == "warmup" else i - warmup + 1, "ms": f"{elapsed_ms:.4f}", "rows": len(rows),
        })
        if phase == "measure":
            times.append(elapsed_ms)
        del rows
    return times


def measure_scenario(engine, conn, size, scenario, warmup, runs, writer, raw_file):
    for q in QUERIES:
        times = measure_query(engine, conn, size, scenario, q, warmup, runs, writer)
        raw_file.flush()
        print(f"    {q}: медиана {statistics.median(times):10.3f} мс "
              f"(мин {min(times):.3f}, макс {max(times):.3f})", flush=True)


def build_indexes(engine, conn, size, index_runs, writer, index_file):
    """Создаёт индексы index_runs раз (между попытками удаляет их) и замеряет время.
    ANALYZE выполняется после последней попытки и замеряется отдельно."""
    script = INDEXES_SQL.read_text(encoding="utf-8")
    for k in range(index_runs):
        if k > 0:
            drop_indexes(engine, conn)
        start = time.perf_counter()
        run_sql_script(engine, conn, script)
        create_ms = (time.perf_counter() - start) * 1000
        analyze_ms = ""
        if k == index_runs - 1:
            start = time.perf_counter()
            conn.execute("ANALYZE")
            analyze_ms = f"{(time.perf_counter() - start) * 1000:.4f}"
        writer.writerow({
            "timestamp": datetime.now().isoformat(timespec="seconds"), "engine": engine, "size": size,
            "events": EVENTS[size], "run": k + 1, "create_ms": f"{create_ms:.4f}", "analyze_ms": analyze_ms,
        })
        index_file.flush()


        print(f"    создание индексов, попытка {k + 1}: {create_ms:.1f} мс", flush=True)


def open_csv(path, fields):
    new = not path.exists()
    f = path.open("a", newline="", encoding="utf-8")
    w = csv.DictWriter(f, fieldnames=fields)
    if new:
        w.writeheader()
    return f, w


def main():
    parser = argparse.ArgumentParser(description="Замеры Q1–Q8 в сценариях A и B")
    parser.add_argument("--sizes", nargs="+", choices=SIZES, default=SIZES)
    parser.add_argument("--engines", nargs="+", choices=ENGINES, default=ENGINES)
    parser.add_argument("--warmup", type=int, default=2)
    parser.add_argument("--runs", type=int, default=7)
    parser.add_argument("--index-runs", type=int, default=3)
    args = parser.parse_args()


    RESULTS.mkdir(exist_ok=True)
    raw_path, index_path = RESULTS / "raw_measurements.csv", RESULTS / "index_build.csv"
    if raw_path.exists() or index_path.exists():
        sys.exit("В results/ уже есть CSV с замерами. Переименуйте или удалите их, чтобы не смешать прогоны.")
    raw_file, raw_writer = open_csv(raw_path, RAW_FIELDS)
    index_file, index_writer = open_csv(index_path, INDEX_FIELDS)

    print(f"Старт {datetime.now():%Y-%m-%d %H:%M:%S}: прогрев {args.warmup}, замеров {args.runs}", flush=True)
    for size in args.sizes:
        for engine in args.engines:
            conn = connect(engine, size)
            if extra_indexes(engine, conn):
                sys.exit(f"{engine} {size}: в базе уже есть доп. индексы {extra_indexes(engine, conn)}. "
                         "Перезапустите загрузчик, чтобы вернуть сценарий A.")
            print(f"\n=== {engine}, {size} ({EVENTS[size]} событий)", flush=True)
            print(" Сценарий A (без доп. индексов)", flush=True)
            measure_scenario(engine, conn, size, "A", args.warmup, args.runs, raw_writer, raw_file)
            print(" Индексы", flush=True)
            build_indexes(engine, conn, size, args.index_runs, index_writer, index_file)
            print(f" Сценарий B (индексы: {', '.join(extra_indexes(engine, conn))})", flush=True)
            measure_scenario(engine, conn, size, "B", args.warmup, args.runs, raw_writer, raw_file)
            drop_indexes(engine, conn)
            conn.execute("ANALYZE")
            conn.close()
    raw_file.close()
    index_file.close()
    print(f"\nГотово {datetime.now():%Y-%m-%d %H:%M:%S}. Базы возвращены в сценарий A.")
    print(f"Сырые замеры: {raw_path.relative_to(ROOT)}, создание индексов: {index_path.relative_to(ROOT)}")
if __name__ == "__main__":
    main()
