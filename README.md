# Database Benchmark: PostgreSQL vs SQLite

Лабораторная работа №2: сравнение скорости SQL-запросов в PostgreSQL и SQLite
на двух объёмах данных, без дополнительных индексов и с ними.

## Требования

- Python 3 (модуль `sqlite3` входит в стандартную библиотеку)
- PostgreSQL (сервер запущен локально)
- Драйвер PostgreSQL для Python: `psycopg[binary]` версии 3

## Подготовка

Виртуальное окружение и драйвер:

```bash
python3 -m venv .venv
.venv/bin/pip install "psycopg[binary]>=3.2,<4"
```

Параметры подключения к PostgreSQL задаются в файле `.env` (в репозиторий не входит):

```bash
cp .env.example .env
```

Впишите в `.env` своего пользователя и пароль PostgreSQL, затем загрузите переменные в терминал:

```bash
set -a; source .env; set +a
```

## Схема базы данных

Файлы схемы: `schema/postgres.sql` и `schema/sqlite.sql`.
Повторный запуск пересоздаёт таблицы.

PostgreSQL:

```bash
createdb parceltrack_small
psql -d parceltrack_small -v ON_ERROR_STOP=1 -f schema/postgres.sql
```

SQLite: схему применяет загрузчик данных.

## Генерация данных

Генератор `generator/generator.py` принимает объём (`small` или `large`) и seed
и записывает CSV-файлы в `data/<size>/`. Один и тот же seed даёт одинаковые файлы.

```bash
python3 generator/generator.py --size small --seed 42
python3 generator/generator.py --size large --seed 42
```

Сводка для seed 42:

| Показатель | small | large |
| --- | --- | --- |
| customers | 500 | 5 000 |
| warehouses | 20 | 20 |
| parcels | 2 000 | 20 000 |
| tracking_events | 10 000 | 100 000 |
| Доля delivered | 86,35% (1 727) | 84,90% (16 980) |
| Посылок без событий | 397 | 4 092 |
| Событий на склад | 139 – 2 809 | 1 438 – 27 474 |

## Параметры запросов

Параметры одинаковы для обеих СУБД и обоих состояний индексов.
Периоды задаются как [начало, конец), время в UTC.

| Запрос | Параметр | small | large |
| --- | --- | --- | --- |
| Q1, Q3 | parcel_id | 1974 (20 событий) | 16312 (45 событий) |
| Q5 | event_type, период | `arrived`, [2007-05-07 00:00:00, 2007-05-14 00:00:00) → 257 строк | то же → 2 670 строк |
| Q7 | период | [2007-06-19 00:00:00, 2007-06-26 00:00:00) → 1 421 строка | то же → 14 546 строк |
| Q8 | — | у каждого склада 71–90 дней с событиями | у каждого склада 90 дней |