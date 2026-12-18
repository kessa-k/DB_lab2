"""Сводка замеров: медиана, минимум, максимум; ускорение от индексов; рост
при ×10 объёма.


Запуск из корня проекта после bench/run_bench.py:
    .venv/bin/python bench/summarize.py


Читает results/raw_measurements.csv (только строки phase=measure, прогревы не
учитываются)
и results/index_build.csv. Пишет:
    results/summary.csv   медиана/мин/макс для всех 64 комбинаций
    results/speedup.csv   таблица по шаблону ТЗ: СУБД, строк событий, запрос,
до, после, ускорение
    results/summary.md    те же таблицы в Markdown для отчёта и README
"""
import csv
import statistics
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
ENGINE_NAMES = {"postgres": "PostgreSQL", "sqlite": "SQLite"}
QUERIES = [f"q{n}" for n in range(1, 9)]



def read_csv(name):
    with (RESULTS / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))



def fmt(ms):
    """Число для отчёта: три значащие цифры, десятичная запятая."""
    if ms >= 100:
        text = f"{ms:,.0f}".replace(",", " ")
    elif ms >= 10:
        text = f"{ms:.1f}"
    elif ms >= 1:
        text = f"{ms:.2f}"
    else:
        text = f"{ms:.3f}"
    return text.replace(".", ",")





def num(n):
    """100000 -> «100 000»."""
    return f"{n:,}".replace(",", " ")


def fmt_ratio(x):
    if x >= 100:
        return f"{x:,.0f}".replace(",", " ")
    return f"{x:.2f}".replace(".", ",") if x < 10 else f"{x:.1f}".replace(".", ",")


def main():
    times = defaultdict(list)
    events = {}
    for r in read_csv("raw_measurements.csv"):
        if r["phase"] != "measure":
            continue
        key = (r["engine"], r["size"], r["scenario"], r["query"])
        times[key].append(float(r["ms"]))
        events[r["size"]] = int(r["events"])
    stats = {k: (len(v), statistics.median(v), min(v), max(v)) for k, v in times.items()}
    sizes = sorted(events, key=events.get)
    engines = [e for e in ENGINE_NAMES if any(k[0] == e for k in stats)]
    with (RESULTS / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["engine", "size", "events", "scenario", "query", "n", "median_ms", "min_ms", "max_ms"])
        for e in engines:
            for s in sizes:
                for sc in ("A", "B"):
                    for q in QUERIES:
                        n, med, lo, hi = stats[(e, s, sc, q)]
                        w.writerow([e, s, events[s], sc, q, n, f"{med:.4f}", f"{lo:.4f}", f"{hi:.4f}"])
    speed_rows = []
    for e in engines:
        for s in sizes:
            for q in QUERIES:
                before, after = stats[(e, s, "A", q)][1], stats[(e, s, "B", q)][1]
                speed_rows.append((e, s, q, before, after, before / after))
    with (RESULTS / "speedup.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["engine", "events", "query", "before_median_ms", "after_median_ms", "speedup"])
        for e, s, q, b, a, sp in speed_rows:
            w.writerow([e, events[s], q, f"{b:.4f}", f"{a:.4f}", f"{sp:.3f}"])
    md = ["# Сводка замеров", "",
        "Время — медиана 7 замеров без прогрева, клиентское (execute + fetchall), мс. "
        "Ускорение = медиана до / медиана после; меньше 1 — замедление.", "",
        "## Влияние индексов", "",
        "| СУБД | Строк событий | Запрос | До, мс | После, мс | Ускорение |",
        "| --- | --- | --- | --- | --- | --- |"]
    for e, s, q, b, a, sp in speed_rows:
        md.append(f"| {ENGINE_NAMES[e]} | {num(events[s])} | {q.upper()} | {fmt(b)} | {fmt(a)} | {fmt_ratio(sp)} |")
    md += ["", "## Разброс замеров (мин – макс), мс", "",
        "| СУБД | Строк событий | Запрос | A: мин – макс | B: мин – макс |", "| --- | --- | --- | --- | --- |"]
    for e in engines:
        for s in sizes:
            for q in QUERIES:
                _, _, alo, ahi = stats[(e, s, "A", q)]
                _, _, blo, bhi = stats[(e, s, "B", q)]
                md.append(f"| {ENGINE_NAMES[e]} | {num(events[s])} | {q.upper()} | "
                        f"{fmt(alo)} – {fmt(ahi)} | {fmt(blo)} – {fmt(bhi)} |")
    if len(sizes) == 2:
        small, large = sizes
        md += ["", f"## Рост времени при увеличении объёма в {events[large] // events[small]} раз",
            "", "Отношение медиан: большой объём / малый объём.", "",
            "| Запрос | PostgreSQL A | PostgreSQL B | SQLite A | SQLite B |", "| --- | --- | --- | --- | --- |"]
        for q in QUERIES:
            cells = []
            for e in ("postgres", "sqlite"):
                for sc in ("A", "B"):
                    if (e, large, sc, q) in stats:
                        cells.append(fmt_ratio(stats[(e, large, sc, q)][1] / stats[(e, small, sc, q)][1]))
                    else:
                        cells.append("—")
            md.append(f"| {q.upper()} | " + " | ".join(cells) + " |")
    md += ["", "## Сравнение СУБД", "", "Отношение медиан: SQLite / PostgreSQL. Больше 1 — PostgreSQL быстрее.", "",
        "| Запрос | " + " | ".join(f"{num(events[s])}, {sc}" for s in sizes for sc in ("A", "B")) + " |",
        "| --- |" + " --- |" * (2 * len(sizes))]
    if set(engines) == {"postgres", "sqlite"}:
        for q in QUERIES:
            cells = [fmt_ratio(stats[("sqlite", s, sc, q)][1] / stats[("postgres", s, sc, q)][1])
                    for s in sizes for sc in ("A", "B")]
            md.append(f"| {q.upper()} | " + " | ".join(cells) + " |")
    build = defaultdict(list)
    analyze = {}
    for r in read_csv("index_build.csv"):
        build[(r["engine"], r["size"])].append(float(r["create_ms"]))
        if r["analyze_ms"]:
            analyze[(r["engine"], r["size"])] = float(r["analyze_ms"])
    md += ["", "## Создание индексов (sqls/indexes.sql)", "",
        "| СУБД | Строк событий | Попыток | Медиана, мс | Мин – макс, мс | ANALYZE после, мс |",
        "| --- | --- | --- | --- | --- | --- |"]
    for e in engines:
        for s in sizes:
            v = build[(e, s)]
            md.append(f"| {ENGINE_NAMES[e]} | {num(events[s])} | {len(v)} | {fmt(statistics.median(v))} | "
                    f"{fmt(min(v))} – {fmt(max(v))} | {fmt(analyze[(e, s)])} |")
    (RESULTS / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("Готово: results/summary.csv, results/speedup.csv, results/summary.md")


if __name__ == "__main__":
    main()

