import argparse
import csv
import sqlite3
from pathlib import Path
import psycopg

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = ROOT / "schema"
DATA_DIR = ROOT / "data"
DB_DIR = ROOT / "db"
TABLES = [("warehouses", ["id", "name", "city"], {"id"}),("customers", ["id", "name"], {"id"}),
    ("parcels", ["id", "customer_id", "status", "weight_g"], {"id", "customer_id", "weight_g"}),
    ("tracking_events", ["id", "parcel_id", "warehouse_id", "event_type", "event_time"],{"id", "parcel_id", "warehouse_id"})]

def csv_path(size, table):
    return DATA_DIR / size / f"{table}.csv"

def read_rows(path, cols, int_cols):
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        if header != cols:
            raise SystemExit(f"{path}: заголовок {header}, ожидалось {cols}")
        for row in reader:
            yield tuple(int(v) if c in int_cols else v for c, v in zip(cols, row))

def print_counts(engine, size, conn):
    print(f"{engine}, {size}:")
    for table, _, _ in TABLES:
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table}: {count}")

def load_postgres(size):
    schema = (SCHEMA_DIR / "postgres.sql").read_text(encoding="utf-8")
    # база parceltrack_<size> создаётся заранее командой createdb
    with psycopg.connect(dbname=f"parceltrack_{size}") as conn:
        conn.execute(schema)
        for table, cols, _ in TABLES:
            sql = f"COPY {table} ({', '.join(cols)}) FROM STDIN (FORMAT csv, HEADER true)"
            with conn.cursor().copy(sql) as copy:
                with open(csv_path(size, table), "rb") as f:
                    while data := f.read(65536):
                        copy.write(data)
        conn.commit()
        conn.execute("ANALYZE")
        conn.commit()
        print_counts("PostgreSQL", size, conn)

def load_sqlite(size):
    schema = (SCHEMA_DIR / "sqlite.sql").read_text(encoding="utf-8")
    DB_DIR.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_DIR / f"parceltrack_{size}.db")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(schema)
    with conn:
        for table, cols, int_cols in TABLES:
            placeholders = ", ".join("?" for _ in cols)
            sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})"
            conn.executemany(sql, read_rows(csv_path(size, table), cols, int_cols))
    conn.execute("ANALYZE")
    conn.commit()
    print_counts("SQLite", size, conn)
    conn.close()

def main():
    parser = argparse.ArgumentParser(description="Загрузчик данных ParcelTrack")
    parser.add_argument("--engine", choices=["postgres", "sqlite"], required=True)
    parser.add_argument("--size", choices=["small", "large"], required=True)
    args = parser.parse_args()
    if args.engine == "postgres":
        load_postgres(args.size)
    else:
        load_sqlite(args.size)

if __name__ == "__main__":
    main()
