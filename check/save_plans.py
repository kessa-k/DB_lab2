import argparse
import sqlite3
import sys
from datetime import datetime

import psycopg

from common import PARAMS, QUERIES, ROOT, SIZES, connect, extra_indexes, read_sql

PLANS_DIR = ROOT / "plans"


def postgres_plan(conn, sql, params):
    rows = conn.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql, params).fetchall()
    return "\n".join(r[0] for r in rows)


def sqlite_plan(conn, sql, params):
    """Печатает EXPLAIN QUERY PLAN деревом, как консольный клиент sqlite3."""
    rows = conn.execute("EXPLAIN QUERY PLAN " + sql, params).fetchall()
    depth = {0: -1}
    result = ["QUERY PLAN"]
    for node_id, parent, _, detail in rows:
        depth[node_id] = depth.get(parent, -1) + 1
        result.append("  " * depth[node_id] + "|--" + detail)
    return "\n".join(result)


def versions(engine, conn):
    if engine == "postgres":
        return conn.execute("SELECT version()").fetchone()[0]
    return f"SQLite {sqlite3.sqlite_version}"


def save(engine, size, scenario):
    folder = PLANS_DIR / size / engine / scenario
    folder.mkdir(parents=True, exist_ok=True)
    method = "EXPLAIN (ANALYZE, BUFFERS)" if engine == "postgres" else "EXPLAIN QUERY PLAN"
    with connect(engine, size, scenario) as conn:
        indexes = extra_indexes(engine, conn)
        for q in QUERIES:
            sql = read_sql(engine, q)
            plan = (postgres_plan if engine == "postgres" else sqlite_plan)(conn, sql, PARAMS[size])
            header = [
                f"-- {q.upper()}, {engine}, объём {size}, сценарий {scenario}",
                f"-- Метод: {method}",
                f"-- Дополнительные индексы: {', '.join(indexes) or 'нет'}",
                f"-- Версия: {versions(engine, conn)}",
                f"-- Снято: {datetime.now():%Y-%m-%d %H:%M}",
                f"-- Параметры: {PARAMS[size]}",
                "",
                sql.strip(),
                "",
                "-- План:",
                plan,
            ]
            (folder / f"{q}.txt").write_text("\n".join(header) + "\n", encoding="utf-8")
            print(f"  {folder.relative_to(ROOT) / (q + '.txt')}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Планы выполнения Q1–Q8")
    parser.add_argument("--size", choices=SIZES, default="large")
    args = parser.parse_args()
    for engine in ("postgres", "sqlite"):
        for scenario in ("A", "B"):
            print(f"{engine}, сценарий {scenario}:")
            try:
                save(engine, args.size, scenario)
            except psycopg.OperationalError as e:
                sys.exit(f"Нет подключения к PostgreSQL: {e}")
    print(f"Готово: {PLANS_DIR.relative_to(ROOT) / args.size}")


if __name__ == "__main__":
    main()
