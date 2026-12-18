# Database Benchmark: PostgreSQL vs SQLite

Лабораторная работа №2: сравнение скорости SQL-запросов в PostgreSQL и SQLite
на двух объёмах данных, без дополнительных индексов и с ними.

## Требования

- Python 3 (модуль `sqlite3` входит в стандартную библиотеку)
- PostgreSQL (сервер запущен локально)
- Драйвер PostgreSQL для Python: `psycopg[binary]` версии 3

## Окружение

Все замеры выполнены 16 декабря 2026 года на одном ноутбуке. Проект, локальный сервер PostgreSQL и файлы SQLite находились внутри WSL 2. Настройки СУБД между сценариями A и B не менялись.

| Параметр | Значение |
| --- | --- |
| Ноутбук | Redmi Book Pro 14 (2024) |
| ОС | Windows, сборка 10.0.26300.9974, WSL 2, Ubuntu 24.04.4 LTS |
| Ядро | 6.18.58.1-microsoft-standard-WSL2 |
| Процессор | Intel Core Ultra 5 125H, 14 ядер, 18 потоков, P-ядра 1,2–4,5 ГГц |
| ОЗУ | 32 ГБ, из них WSL доступно 15,4 ГБ |
| Диск | SSD YMTC PC411-1TB-D, виртуальный диск WSL (ext4) |
| Питание | Схема «Сбалансированная». При сборе сведений ноутбук работал от батареи. Источник питания во время замеров не зафиксирован. |
| СУБД | PostgreSQL 16.15, SQLite 3.45.1 |
| Клиент | Python 3.12.3, psycopg 3.3.10, libpq 18.7 |
| PostgreSQL | shared_buffers = 128 МБ, work_mem = 4 МБ, effective_cache_size = 4096 МБ, maintenance_work_mem = 64 МБ, random_page_cost = 4, max_parallel_workers_per_gather = 2, jit = on |

[Описание окружения](results/environment.md) собрано с помощью `bench/env_info.py`. Модель ноутбука и полный объём ОЗУ указаны вручную.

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

## Загрузка данных

Загрузчик `loader/loader.py` применяет схему (`schema/postgres.sql` или `schema/sqlite.sql`),
загружает CSV из `data/<size>/` и выполняет `ANALYZE`. Повторный запуск пересоздаёт таблицы.

Базы PostgreSQL создаются один раз:

```bash
createdb parceltrack_small
createdb parceltrack_large
```

Загрузка (переменные из `.env` должны быть загружены, см. «Подготовка»):

```bash
.venv/bin/python loader/loader.py --engine postgres --size small
.venv/bin/python loader/loader.py --engine postgres --size large
.venv/bin/python loader/loader.py --engine sqlite --size small
.venv/bin/python loader/loader.py --engine sqlite --size large
```

Файлы SQLite создаются в `db/parceltrack_<size>.db`.

## Параметры запросов

Параметры одинаковы для обеих СУБД и обоих состояний индексов.
Периоды задаются как [начало, конец), время в UTC.

| Запрос | Параметр | small | large |
| --- | --- | --- | --- |
| Q1, Q3 | parcel_id | 1974 (20 событий) | 16312 (45 событий) |
| Q5 | event_type, период | `arrived`, [2007-05-07 00:00:00, 2007-05-14 00:00:00) → 257 строк | то же → 2 670 строк |
| Q7 | период | [2007-06-19 00:00:00, 2007-06-26 00:00:00) → 1 421 строка | то же → 14 546 строк |
| Q8 | — | у каждого склада 71–90 дней с событиями | у каждого склада 90 дней |

## Запросы

Запросы Q1–Q8 лежат в `sqls/postgres/` и `sqls/sqlite/`. Текст запросов в двух папках
одинаковый, кроме способа подстановки параметра: `%(parcel_id)s` для psycopg и `:parcel_id`
для sqlite3. Значение `parcel_id` для Q1 и Q3 указано в таблице «Параметры запросов».

| Запрос | Что возвращает |
| --- | --- |
| Q1 | события посылки `parcel_id`, порядок по `id` |
| Q2 | доставленные посылки, порядок не задан |
| Q3 | 10 последних событий посылки `parcel_id`, порядок `event_time DESC, id DESC` |
| Q4 | по каждому складу с событиями: число событий и уникальных посылок, порядок по `id` склада |
| Q5 | события типа `event_type` за период [`q5_start`, `q5_end`), порядок по `id` |
| Q6 | три последних события каждого склада (`ROW_NUMBER()`), внутри склада `event_time DESC, id DESC` |
| Q7 | посылки без событий за период [`q7_start`, `q7_end`), включая посылки без событий вообще (`NOT EXISTS`), порядок по `id` |
| Q8 | по складу и дню UTC: число уникальных посылок и разница с предыдущим днём склада (CTE, `COUNT(DISTINCT)`, `LAG`) |

Все запросы выполняются с одним словарём параметров на объём (лишние ключи драйверы игнорируют):

```python
params = {
    "parcel_id": 1974,              # small; для large 16312
    "event_type": "arrived",
    "q5_start": "2007-05-07 00:00:00", "q5_end": "2007-05-14 00:00:00",
    "q7_start": "2007-06-19 00:00:00", "q7_end": "2007-06-26 00:00:00",
}
rows = conn.execute(Path("sqls/postgres/q5.sql").read_text(), params).fetchall()
```

День в Q8 вычисляется по-разному: `event_time::date` в PostgreSQL и `date(event_time)` в SQLite.

## Индексы

> Для запуска `bench/run_bench.py` пропустите ручное создание индексов. Скрипт сам создаёт их после замеров сценария A.

Дополнительные индексы (сценарий B) лежат в `sqls/indexes.sql`, файл общий для обеих СУБД.
Сценарий A — база сразу после загрузки: загрузчик пересоздаёт таблицы без дополнительных индексов.

```bash
psql -d parceltrack_large -f sqls/indexes.sql
psql -d parceltrack_large -c "ANALYZE"
.venv/bin/python -c "import sqlite3; c = sqlite3.connect('db/parceltrack_large.db'); c.executescript(open('sqls/indexes.sql').read()); c.execute('ANALYZE'); c.commit()"
```

Для малого объёма замените `large` на `small`.

## Сверка результатов и планы выполнения

Скрипты лежат в `check/` и запускаются из корня проекта после загрузки данных
(переменные из `.env` скрипты читают сами). Исходные базы они не меняют: сценарий B
в PostgreSQL выполняется в транзакции с откатом, в SQLite на временной копии файла.

```bash
.venv/bin/python check/check_results.py   # сверка Q1–Q8: PostgreSQL A/B, SQLite A/B, small и large
.venv/bin/python check/save_plans.py      # планы Q1–Q8 на large до и после индексации
```

Итог сверки сохраняется в `check/check_output.txt`, планы в `plans/large/<postgres|sqlite>/<A|B>/q1.txt … q8.txt`
(подробнее в `plans/README.md`). На large запрос Q7 в SQLite без индексов выполняется около минуты:
коррелированный подзапрос просматривает таблицу событий для каждой посылки.

## Замеры

Запускайте команды из корня проекта после загрузки обоих наборов данных и сверки результатов.
Все четыре базы должны быть в сценарии A. Для автоматических замеров пропустите команды ручного создания индексов из раздела «Индексы».
Если индексы уже созданы, повторите загрузку соответствующих тестовых баз. Загрузчик пересоздаст их таблицы.

### Повторный запуск

Для повторения эксперимента используйте отдельную копию проекта. Скрипт проверяет наличие
`raw_measurements.csv` и `index_build.csv` и останавливается, если хотя бы один файл уже существует.
В копии проекта сохраните опубликованные результаты в отдельной папке перед запуском.

```bash
if [ -d results ]; then
    backup=$(mktemp -d ../DB_lab2_results.XXXXXX) && mv results "$backup/"
fi
```

Загрузите параметры подключения и запустите скрипты по порядку. Для построения графиков нужны Matplotlib и NumPy.

```bash
set -a
source .env
set +a
.venv/bin/python -m pip install matplotlib numpy
.venv/bin/python bench/env_info.py
.venv/bin/python bench/run_bench.py 2>&1 | tee results/run_log.txt
```

После сообщения «Базы возвращены в сценарий A» сформируйте таблицы и графики.

```bash
.venv/bin/python bench/summarize.py
.venv/bin/python bench/plots.py
wc -l results/raw_measurements.csv results/index_build.csv results/summary.csv results/speedup.csv
```

С учётом заголовков ожидается 577, 13, 65 и 33 строки соответственно. Чтобы заново построить
таблицы и графики по опубликованным CSV, оставьте папку `results/` на месте и выполните только последний блок с установленными Matplotlib и NumPy.

### Методика

На каждую из 64 комбинаций (8 запросов × 2 СУБД × 2 объёма × 2 сценария) приходится два прогрева
и семь измерений. На открытом соединении `time.perf_counter()` фиксирует время от вызова `execute()`
до получения всех строк через `fetchall()`. Из 576 запусков в CSV для расчёта медианы, минимума и максимума
использованы 448 измерений с меткой `measure`. Остальные 128 строк помечены как `warmup`.

После сценария A скрипт трижды создаёт четыре индекса, удаляя их между попытками.
После последней попытки он отдельно измеряет время `ANALYZE`, выполняет сценарий B,
удаляет дополнительные индексы и повторяет `ANALYZE`. Планы выполнения сняты отдельно на компьютере замеров.

По журналу полный прогон занял 8 мин 24 с. Больше всего времени ушло на Q7 в SQLite без дополнительных индексов на большом наборе.

## Результаты

- [Исходные замеры](results/raw_measurements.csv), [создание индексов и ANALYZE](results/index_build.csv), [журнал запуска](results/run_log.txt)
- [Сводные таблицы](results/summary.md), [медианы, минимумы и максимумы](results/summary.csv), [ускорение](results/speedup.csv)
- [Планы выполнения](plans/large/)

На 100 000 событий индексы сократили медиану Q7 в SQLite с 58,36 с до 11,77 мс. В PostgreSQL для Q7 сохранился Merge Anti Join, и время осталось около 11 мс. Для Q3 в обеих СУБД индекс устранил отдельную сортировку и позволил завершить поиск после десяти строк.

![Медианы и диапазоны времени Q1–Q8 на 100 000 событий в PostgreSQL и SQLite](results/fig_engines.png)

![Ускорение после создания индексов на 10 000 и 100 000 событий](results/fig_indexes.png)

![Рост времени при увеличении числа событий в десять раз](results/fig_scaling.png)

## Команда и вклад

| Участник | Роль | Вклад |
| --- | --- | --- |
| Дронова Маргарита | A: данные, запросы Q1–Q4 | SQL-схемы (`schema/postgres.sql`, `schema/sqlite.sql`); генератор данных (`generator/generator.py`); загрузчик в обе СУБД (`loader/loader.py`); запросы Q1–Q4 (`sqls/postgres/`, `sqls/sqlite/`); индексы для Q1–Q4 и их обоснование (`sqls/indexes.sql`); фиксированные параметры запросов Q1, Q3, Q5, Q7, Q8; разделы отчёта о данных и Q1–Q4. |
| Малафеева София | B: запросы Q5–Q8, индексы, сверка, планы | запросы Q5–Q8 для обеих СУБД (`sqls/postgres/q5.sql` … `q8.sql`, `sqls/sqlite/q5.sql` … `q8.sql`); индексы для Q5–Q8 и обоснование отказа для Q7 и Q8 (`sqls/indexes.sql`); скрипт сверки результатов Q1–Q8 в четырёх комбинациях на обоих объёмах (`check/check_results.py`, итог в `check/check_output.txt`); скрипт сохранения планов (`check/save_plans.py`) и планы Q1–Q8 до и после индексации (`plans/large/`); разделы отчёта о Q5–Q8, сверке и планах. |
| Белякова Мария | C: окружение, замеры, графики, отчёт | Собрала сведения об окружении (`bench/env_info.py`), провела замеры Q1–Q8 для 64 комбинаций и измерила время создания индексов (`bench/run_bench.py`). Повторно сняла планы на компьютере замеров. Рассчитала медианы и ускорение (`bench/summarize.py`), построила три графика (`bench/plots.py`), подготовила описание окружения в разделе 1 и разделы 7–11 отчёта. |
