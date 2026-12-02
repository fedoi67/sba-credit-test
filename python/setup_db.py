"""Инициализация нового стенда. Все шаги фиксируются одной транзакцией."""
import argparse
from pathlib import Path

from db_access import connect
from import_sba import load

ROOT = Path(__file__).resolve().parents[1]


def apply(conn, filename):
    conn.execute((ROOT / "sql" / filename).read_text(encoding="utf-8"), prepare=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", type=int, metavar="BORROWERS")
    source.add_argument("--sba", type=Path, nargs="+", metavar="CSV")
    parser.add_argument("--minimum", type=int, default=1_000_000, help="минимум принятых исходных строк SBA")
    args = parser.parse_args()
    if args.demo is not None and args.demo < 100:
        parser.error("--demo должен быть не меньше 100")
    if args.minimum < 1:
        parser.error("--minimum должен быть положительным")
    if args.sba and len({path.resolve() for path in args.sba}) != len(args.sba):
        parser.error("Каждый CSV можно указать только один раз")
    with connect() as conn:
        with conn.transaction():
            conn.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
            conn.execute("CREATE EXTENSION IF NOT EXISTS pg_stat_statements")
            apply(conn, "schema.sql")
            if args.sba:
                load(conn, args.sba, args.minimum)
            else:
                seed = (ROOT / "sql/seed.sql").read_text(encoding="utf-8")
                conn.execute(seed.replace(":borrowers", str(args.demo)), prepare=False)
            for filename in ("triggers_functions.sql", "mart.sql", "roles.sql"):
                apply(conn, filename)
            print("Загружено кредитов:", conn.execute("SELECT count(*) FROM credit.loans").fetchone()[0])
        conn.execute("VACUUM (ANALYZE)")


if __name__ == "__main__":
    main()
