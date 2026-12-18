"""Графики по results/summary.csv (сначала запустите bench/summarize.py).
Запуск из корня проекта:
    .venv/bin/python bench/plots.py
Создаёт в results/:
    fig_engines.png      сравнение PostgreSQL и SQLite по Q1–Q8 на 100 000
событий, сценарии A и B
    fig_indexes.png   ускорение от индексов (медиана A / медиана B) на двух
объёмах
    fig_scaling.png   рост времени при увеличении объёма в 10 раз
Шкала по времени логарифмическая: значения отличаются на несколько порядков.
"""
import csv
from collections import defaultdict
from pathlib import Path
import matplotlib
matplotlib.use("Agg") # рисуем в файл, без окна
import matplotlib.pyplot as plt # noqa: E402
import numpy as np # noqa: E402
ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
QUERIES = [f"q{n}" for n in range(1, 9)]
LABELS = [q.upper() for q in QUERIES]
ENGINE_NAMES = {"postgres": "PostgreSQL", "sqlite": "SQLite"}
ENGINE_COLORS = {"postgres": "#257de0", "sqlite": "#f47230"}
SIZE_COLORS = {"small": "#00b894", "large": "#6a4ce2"}
TEXT, MUTED, GRID = "#191919", "#666666", "#e3e3e3"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": TEXT,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 10, "axes.titleweight": "bold", "legend.frameon": False,
})


def load():
    data, events = {}, {}
    with (RESULTS / "summary.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            data[(r["engine"], r["size"], r["scenario"], r["query"])] = (
                float(r["median_ms"]), float(r["min_ms"]), float(r["max_ms"]))
            events[r["size"]] = int(r["events"])
    return data, events


def style(ax, ylabel):
    ax.set_yscale("log")
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", which="major", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(axis="x", length=0)


def fig_engines(data, events):
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    x = np.arange(len(QUERIES))
    w = 0.38
    for ax, sc, title in zip(axes, ("A", "B"), ("A: без дополнительных индексов", "B: с индексами")):
        for i, e in enumerate(("postgres", "sqlite")):
            med = np.array([data[(e, "large", sc, q)][0] for q in QUERIES])
            lo = np.array([data[(e, "large", sc, q)][1] for q in QUERIES])
            hi = np.array([data[(e, "large", sc, q)][2] for q in QUERIES])
            pos = x + (i - 0.5) * w
            ax.bar(pos, med, width=w - 0.04, color=ENGINE_COLORS[e], label=ENGINE_NAMES[e])
            ax.errorbar(pos, med, yerr=[med - lo, hi - med], fmt="none", ecolor=TEXT, elinewidth=0.8, capsize=2)
        ax.set_xticks(x, LABELS)
        ax.set_title(title, loc="left")
        style(ax, "Время, мс (логарифмическая шкала)" if sc == "A" else "")
    axes[0].legend(loc="upper left")
    fig.suptitle("Медианное клиентское время Q1–Q8, " + f"{events['large']:,}".replace(",", " ") + " событий",
                x=0.01, ha="left", fontweight="bold", fontsize=11)
    fig.text(0.01, 0.005, "Столбец — медиана 7 замеров, отрезок — минимум и максимум.", color=MUTED, fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(RESULTS / "fig_engines.png", dpi=200)
    plt.close(fig)


def fig_indexes(data, events):
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    x = np.arange(len(QUERIES))
    w = 0.38
    for ax, e in zip(axes, ("postgres", "sqlite")):
        for i, s in enumerate(("small", "large")):
            sp = [data[(e, s, "A", q)][0] / data[(e, s, "B", q)][0] for q in QUERIES]
            label = f"{events[s]:,} событий".replace(",", " ")
            ax.bar(x + (i - 0.5) * w, sp, width=w - 0.04, color=SIZE_COLORS[s], label=label)
        ax.axhline(1, color=TEXT, linewidth=0.9, linestyle="--")
        ax.set_xticks(x, LABELS)
        ax.set_title(ENGINE_NAMES[e], loc="left")
        style(ax, "Ускорение, раз (логарифмическая шкала)" if e == "postgres" else "")
    axes[0].legend(loc="upper left")
    fig.suptitle("Ускорение от индексов: медиана A / медиана B", x=0.01, ha="left", fontweight="bold", fontsize=11)
    fig.text(0.01, 0.005, "Пунктир — ускорение 1 (без изменений). Выше линии индексы ускорили запрос, "
            "ниже замедлили.", color=MUTED, fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(RESULTS / "fig_indexes.png", dpi=200)
    plt.close(fig)


def fig_scaling(data, events):
    ratio = events["large"] / events["small"]
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    x = np.arange(len(QUERIES))
    w = 0.38
    for ax, sc, title in zip(axes, ("A", "B"), ("A: без дополнительных индексов", "B: с индексами")):
        for i, e in enumerate(("postgres", "sqlite")):
            growth = [data[(e, "large", sc, q)][0] / data[(e, "small", sc, q)][0] for q in QUERIES]
            ax.bar(x + (i - 0.5) * w, growth, width=w - 0.04, color=ENGINE_COLORS[e], label=ENGINE_NAMES[e])
        ax.axhline(ratio, color=TEXT, linewidth=0.9, linestyle="--")
        ax.set_xticks(x, LABELS)
        ax.set_title(title, loc="left")
        style(ax, "Во сколько раз выросло время" if sc == "A" else "")
    axes[0].legend(loc="upper left")
    fig.suptitle(f"Рост времени при переходе от {events['small']:,} к {events['large']:,} событий".replace(",", " "),
                x=0.01, ha="left", fontweight="bold", fontsize=11)
    fig.text(0.01, 0.005, f"Отношение медиан большого и малого объёма. Пунктир — рост в {ratio:.0f} раз, "
            "как у объёма данных.", color=MUTED, fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(RESULTS / "fig_scaling.png", dpi=200)
    plt.close(fig)


def main():
    data, events = load()
    fig_engines(data, events)
    fig_indexes(data, events)
    fig_scaling(data, events)
    print("Готово: results/fig_engines.png, results/fig_indexes.png, results/fig_scaling.png")


if __name__ == "__main__":
    main()
