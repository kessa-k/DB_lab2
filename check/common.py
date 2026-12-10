"""Общие параметры и функции для сверки результатов и сохранения планов."""
import os
import shutil
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sqls"
DB_DIR = ROOT / "db"
INDEXES_SQL = SQL_DIR / "indexes.sql"
QUERIES = [f"q{n}" for n in range(1, 9)]
SIZES = ["small", "large"]

# Фиксированные параметры роли A .
COMMON_PARAMS = {
    "event_type": "arrived",
    "q5_start": "2007-05-07 00:00:00",
    "q5_end": "2007-05-14 00:00:00",
    "q7_start": "2007-06-19 00:00:00",
    "q7_end": "2007-06-26 00:00:00",
}
PARAMS = {
    "small": {"parcel_id": 1974, **COMMON_PARAMS},
    "large": {"parcel_id": 16312, **COMMON_PARAMS},
}

# Запросы без ORDER BY: их строки сортируются в Python перед сравнением.
UNORDERED = {"q2"}


def load_env():
    """Читает .env из корня проекта, если переменные ещё не заданы в терминале."""
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def read_sql(engine, query):
    return (SQL_DIR / engine / f"{query}.sql").read_text(encoding="utf-8")


def normalize_value(v):
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, date):
        return v.strftime("%Y-%m-%d")
    return v


def normalize(query, rows):
    result = [tuple(normalize_value(v) for v in row) for row in rows]
    if query in UNORDERED:
        result.sort()
    return result


@contextmanager
def postgres_conn(size, scenario):
    """Подключение к PostgreSQL. В сценарии B индексы создаются внутри транзакции,
    которая в конце откатывается, поэтому исходная база не меняется."""
    load_env()
    conn = psycopg.connect(dbname=f"parceltrack_{size}")
    try:
        if scenario == "B":
            conn.execute(INDEXES_SQL.read_text(encoding="utf-8"))
            conn.execute("ANALYZE")
        yield conn
    finally:
        conn.rollback()
        conn.close()


@contextmanager
def sqlite_conn(size, scenario):
    """Подключение к SQLite. Сценарий A открывает исходный файл только для чтения,
    сценарий B работает с временной копией файла, которая потом удаляется."""
    src = DB_DIR / f"parceltrack_{size}.db"
    if not src.exists():
        raise SystemExit(f"Нет файла {src}: сначала запустите загрузчик для SQLite")
    if scenario == "A":
        conn = sqlite3.connect(src.as_uri() + "?mode=ro", uri=True)
        try:
            yield conn
        finally:
            conn.close()
        return
    tmp_dir = tempfile.mkdtemp(prefix="parceltrack_")
    copy = Path(tmp_dir) / src.name
    shutil.copyfile(src, copy)
    conn = sqlite3.connect(copy)
    try:
        conn.executescript(INDEXES_SQL.read_text(encoding="utf-8"))
        conn.execute("ANALYZE")
        conn.commit()
        yield conn
    finally:
        conn.close()
        shutil.rmtree(tmp_dir, ignore_errors=True)


def extra_indexes(engine, conn):
    """Имена индексов базы, кроме индексов первичных ключей."""
    if engine == "postgres":
        sql = ("SELECT indexname FROM pg_indexes WHERE schemaname = 'public' "
               "AND indexname NOT LIKE '%pkey' ORDER BY indexname")
    else:
        sql = ("SELECT name FROM sqlite_master WHERE type = 'index' "
               "AND name NOT LIKE 'sqlite_autoindex%' ORDER BY name")
    return [r[0] for r in conn.execute(sql).fetchall()]


def connect(engine, size, scenario):
    return postgres_conn(size, scenario) if engine == "postgres" else sqlite_conn(size, scenario)
