import argparse

from common import PARAMS, QUERIES, SIZES, connect, normalize, read_sql


def main():
    parser = argparse.ArgumentParser(description="Один запрос Q1–Q8")
    parser.add_argument("query", choices=QUERIES)
    parser.add_argument("engine", choices=["postgres", "sqlite"])
    parser.add_argument("size", choices=SIZES)
    parser.add_argument("--scenario", choices=["A", "B"], default="A")
    parser.add_argument("--rows", type=int, default=5, help="сколько строк показать")
    args = parser.parse_args()

    with connect(args.engine, args.size, args.scenario) as conn:
        rows = conn.execute(read_sql(args.engine, args.query), PARAMS[args.size]).fetchall()
    rows = normalize(args.query, rows)
    print(f"{args.query.upper()}, {args.engine}, {args.size}, сценарий {args.scenario}: {len(rows)} строк")
    for row in rows[:args.rows]:
        print("  ", row)


if __name__ == "__main__":
    main()
