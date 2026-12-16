"""Описание компьютера, на котором делаются замеры (Linux и WSL).


Запуск из корня проекта:
    .venv/bin/python bench/env_info.py


Печатает таблицу и сохраняет её в results/environment.md (для README и
раздела 1 отчёта).
Что нельзя узнать автоматически, помечено «заполнить вручную».
"""
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "check"))

import psycopg   # noqa: E402

from common import load_env     # noqa: E402


MANUAL = "заполнить вручную"
PG_SETTINGS = ["shared_buffers", "work_mem", "effective_cache_size", "maintenance_work_mem",
               "random_page_cost", "jit", "max_parallel_workers_per_gather"]


def run(cmd, timeout=15, encoding="utf-8"):
    """Выполняет команду и возвращает её вывод; при любой ошибке — пустую строку."""
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=timeout)
        return out.stdout.decode(encoding, errors="replace").strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def is_wsl():
    return "microsoft" in platform.release().lower()


def os_name():
    try:
        text = Path("/etc/os-release").read_text()
        return re.search(r'PRETTY_NAME="([^"]+)"', text).group(1)
    except (OSError, AttributeError):
        return platform.platform()


def cpu():
    info = run(["lscpu"])
    get = lambda key: (re.search(rf"^{key}:\s*(.+)$", info, re.M) or [None, ""])[1].strip() # noqa: E731
    model = get("Model name") or platform.processor() or MANUAL
    logical = get(r"CPU\(s\)") or str(os.cpu_count())
    threads = get(r"Thread\(s\) per core")
    cores = get(r"Core\(s\) per socket")
    mhz = get("CPU max MHz")
    parts = [model, f"{logical} логических CPU"]
    if cores and threads:
        parts.append(f"ядер: {cores}, потоков на ядро: {threads}")
    if mhz:
        parts.append(f"до {float(mhz):.0f} МГц")
    elif is_wsl():
        parts.append("частоту WSL не сообщает: взять из характеристик процессора")


    return ", ".join(parts)


def ram():
    try:
        kb = int(re.search(r"MemTotal:\s+(\d+)", Path("/proc/meminfo").read_text()).group(1))
        text = f"{kb / 1024 / 1024:.1f} ГБ"
        if is_wsl():
            text += " доступно WSL (у самого компьютера может быть больше: " + MANUAL + ")"
        return text
    except (OSError, AttributeError):
        return MANUAL


def disk():
    lines = run(["lsblk", "-d", "-o", "NAME,ROTA,SIZE,MODEL,TRAN"])
    if is_wsl():
        host = run(["powershell.exe", "-NoProfile", "-Command",
                    "Get-PhysicalDisk | ForEach-Object { $_.FriendlyName + ' (' + $_.MediaType + ')' }"])
        host = host.replace("\r", "").replace("\n", "; ") if host else MANUAL
        return f"виртуальный диск WSL (ext4) на диске компьютера: {host}"
    return lines.replace("\n", "; ") if lines else MANUAL


def windows_host():
    if not is_wsl():
        return None
    ver = run(["cmd.exe", "/c", "ver"], encoding="cp866")
    return ver.replace("\r", "").strip() or MANUAL


def power():
    if is_wsl():
        line = run(["powershell.exe", "-NoProfile", "-Command",
                    "Add-Type -AssemblyName System.Windows.Forms; "
                    "[System.Windows.Forms.SystemInformation]::PowerStatus.PowerLineStatus"])
        scheme = run(["powercfg.exe", "/getactivescheme"], encoding="cp866")
        scheme = re.sub(r"^.*?\(", "", scheme).rstrip(")") if "(" in scheme else scheme
        source = {"Online": "от сети", "Offline": "от батареи"}.get(line.strip(), MANUAL)
        return f"{source}; схема питания Windows: {scheme or MANUAL}"


    gov = Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")
    governor = gov.read_text().strip() if gov.exists() else "нет данных"
    ac = list(Path("/sys/class/power_supply").glob("A*/online"))
    source = ("от сети" if ac[0].read_text().strip() == "1" else "от батареи") if ac else MANUAL
    return f"{source}; scaling_governor: {governor}"


def postgres():
    load_env()
    with psycopg.connect(dbname="parceltrack_large") as conn:
        version = conn.execute("SHOW server_version").fetchone()[0]
        settings = conn.execute(
            "SELECT name, setting, coalesce(unit, '') FROM pg_settings WHERE name = ANY(%s) ORDER BY name",
            (PG_SETTINGS,)).fetchall()
    shown = []
    for name, setting, unit in settings:
        if unit == "8kB":
            shown.append(f"{name} = {int(setting) * 8 // 1024} МБ")
        elif unit == "kB":
            shown.append(f"{name} = {int(setting) // 1024} МБ")
        else:
            shown.append(f"{name} = {setting}{(' ' + unit) if unit else ''}")
    return version, "; ".join(shown)


def main():
    pg_version, pg_settings = postgres()
    psql = run(["psql", "--version"]) if shutil.which("psql") else ""
    rows = [
        ("Дата описания", f"{datetime.now():%Y-%m-%d}"),
        ("Компьютер (модель)", MANUAL),
    ]
    host = windows_host()
    if host is not None:
        rows.append(("Windows (хост)", host))
        rows.append(("Среда", "WSL 2, все замеры внутри WSL"))
    rows += [
        ("ОС", os_name()),
        ("Ядро", platform.release()),
        ("CPU", cpu()),
        ("RAM", ram()),
        ("Диск", disk()),
        ("Питание", power()),
        ("PostgreSQL", f"{pg_version}, локальный сервер" + (f" (клиент: {psql})" if psql else "")),
        ("Настройки PostgreSQL", pg_settings + " (по умолчанию, между A и B не менялись)"),
        ("SQLite", f"{sqlite3.sqlite_version}, файловая база в db/"),
        ("Python", sys.version.split()[0]),
        ("psycopg", f"{psycopg.__version__} (libpq {psycopg.pq.version() // 10000}.{psycopg.pq.version() % 100})"),
        ("Папка проекта", str(ROOT)),
    ]
    if str(ROOT).startswith("/mnt/"):
        print("ВНИМАНИЕ: проект лежит на диске Windows (/mnt/...). Файловые операции SQLite там медленнее, "
              "перенесите проект в домашнюю папку WSL (~/) и повторите загрузку.")


    md = ["| Параметр | Значение |", "| --- | --- |"] + [f"| {k} | {v} |" for k, v in rows]
    out = ROOT / "results" / "environment.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    print(f"\nСохранено: {out.relative_to(ROOT)}. Строки «{MANUAL}» допишите сами.")


if __name__ == "__main__":
    main()
