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
