"""Проверка уже загруженной базы и запись материалов для защиты."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PSQL = ["docker", "compose", "exec", "-T", "db",
        "psql", "-X", "-v", "ON_ERROR_STOP=1", "-U", "sba", "-d", "sba"]


def run(command, log):
    log.parent.mkdir(parents=True, exist_ok=True)
    print(f"Выполняется шаг {log.stem}", flush=True)
    with log.open("wb") as file:
        result = subprocess.run(command, cwd=ROOT, stdout=file, stderr=subprocess.STDOUT)
    if result.returncode:
        print(log.read_text(encoding="utf-8", errors="replace"), file=sys.stderr)
        raise SystemExit(result.returncode)
    with log.open("a", encoding="utf-8") as file:
        file.write("\nПроверка завершена успешно.\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restart", action="store_true", help="перезапуск PostgreSQL перед каждым EXPLAIN")
    parser.add_argument("--update-readme", action="store_true", help="записать результаты EXPLAIN в README")
    args = parser.parse_args()
    os.environ["PYTHONUTF8"] = "1"
    output = ROOT / "output" / "demo"
    run([*PSQL, "-f", "/project/sql/demo.sql"], output / "01_admin_roles.txt")
    run([sys.executable, "python/benchmark.py", *(["--restart"] if args.restart else []),
         *(["--update-readme"] if args.update_readme else [])],
        output / "02_benchmark.txt")
    run([*PSQL, "-o", "/dev/null", "-f", "/project/sql/queries.sql"], output / "03_queries.txt")
    run([*PSQL, "-f", "/project/sql/refresh.sql"], output / "04_refresh.txt")
    run([sys.executable, "python/db_access.py"], output / "05_python.txt")
    run([*PSQL, "-f", "/project/sql/stats.sql"], output / "06_stats.txt")
    print("См. output/demo, output/explain/summary.md и output/mv_borrower_risk.csv")


if __name__ == "__main__":
    main()
