"""Сверка результатов Q1–Q8 в четырёх комбинациях:
PostgreSQL A, PostgreSQL B, SQLite A, SQLite B — на объёмах small и large.

Запуск из корня проекта:
    .venv/bin/python check/check_results.py               # оба объёма
    .venv/bin/python check/check_results.py --size small  # только малый

Итог печатается в терминал и сохраняется в check/check_output.txt.
Исходные базы не меняются: в PostgreSQL сценарий B откатывается (rollback),
в SQLite сценарий B выполняется на временной копии файла.
"""
import argparse
import hashlib
import sys
import time
from datetime import datetime
from pathlib import Path

from common import PARAMS, QUERIES, SIZES, connect, extra_indexes, normalize, read_sql

OUTPUT = Path(__file__).resolve().parent / "check_output.txt"
COMBOS = [("postgres", "A"), ("postgres", "B"), ("sqlite", "A"), ("sqlite", "B")]

# Ожидаемое число строк. Q1–Q5 и Q7 — из README и отчёта роли A,
# Q6 = 20 складов × 3 события, Q8 = сумма дней с событиями по складам.
EXPECTED_ROWS = {
    "small": {"q1": 20, "q2": 1727, "q3": 10, "q4": 20, "q5": 257, "q6": 60, "q7": 1421, "q8": 1677},
    "large": {"q1": 45, "q2": 16980, "q3": 10, "q4": 20, "q5": 2670, "q6": 60, "q7": 14546, "q8": 1800},
}

lines = []


def out(text=""):
    print(text, flush=True)
    lines.append(text)


def checksum(rows):
    return hashlib.sha256(repr(rows).encode("utf-8")).hexdigest()


def run_combo(engine, scenario, size):
    """Выполняет Q1–Q8 в одной комбинации и возвращает нормализованные строки."""
    results = {}
    with connect(engine, size, scenario) as conn:
        out(f"  {engine} {scenario}: доп. индексы = {extra_indexes(engine, conn) or 'нет'}")
        for q in QUERIES:
            start = time.perf_counter()
            rows = conn.execute(read_sql(engine, q), PARAMS[size]).fetchall()
            elapsed = time.perf_counter() - start
            if elapsed > 5:
                out(f"    {q}: выполнялся {elapsed:.1f} с")
            results[q] = normalize(q, rows)
    return results


def first_difference(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return f"строка {i + 1}: {x!r} != {y!r}"
    return f"разное число строк: {len(a)} и {len(b)}"


def check_size(size):
    out(f"\n=== Объём {size}, параметры {PARAMS[size]}")
    data = {}
    for engine, scenario in COMBOS:
        data[(engine, scenario)] = run_combo(engine, scenario, size)

    out("")
    out(f"{'Запрос':<7}{'Строк':>7}{'Ожидалось':>11}  {'SHA-256 (первые 16)':<18}  Итог")
    ok_all = True
    for q in QUERIES:
        reference = data[("postgres", "A")][q]
        problems = []
        for combo in COMBOS[1:]:
            rows = data[combo][q]
            if rows != reference:
                problems.append(f"{combo[0]} {combo[1]} отличается от postgres A, "
                                f"{first_difference(reference, rows)}")
        expected = EXPECTED_ROWS[size][q]
        if len(reference) != expected:
            problems.append(f"число строк {len(reference)}, ожидалось {expected}")
        hashes = {checksum(data[c][q]) for c in COMBOS}
        status = "совпадает" if not problems and len(hashes) == 1 else "РАСХОЖДЕНИЕ"
        ok_all = ok_all and status == "совпадает"
        out(f"{q.upper():<7}{len(reference):>7}{expected:>11}  {checksum(reference)[:16]:<18}  {status}")
        for p in problems:
            out(f"        {p}")
    return ok_all


def main():
    parser = argparse.ArgumentParser(description="Сверка результатов Q1–Q8")
    parser.add_argument("--size", choices=SIZES, help="один объём; по умолчанию оба")
    args = parser.parse_args()
    sizes = [args.size] if args.size else SIZES

    out(f"Сверка результатов Q1–Q8, {datetime.now():%Y-%m-%d %H:%M}")
    out("Комбинации: PostgreSQL A, PostgreSQL B, SQLite A, SQLite B")
    out("Нормализация: datetime -> 'YYYY-MM-DD HH:MM:SS', date -> 'YYYY-MM-DD', Q2 сортируется в Python")
    results = {size: check_size(size) for size in sizes}

    out("")
    for size, ok in results.items():
        out(f"Итог {size}: {'все 8 запросов совпадают во всех 4 комбинациях' if ok else 'есть расхождения'}")
    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nОтчёт сохранён в {OUTPUT}")
    sys.exit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()
