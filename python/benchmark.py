"""Пять EXPLAIN ANALYZE до и после. Сохраняет планы, измерения и таблицу Markdown."""
import argparse
import json
import re
import statistics
import subprocess
import time

import psycopg

from db_access import connect
from setup_db import ROOT, apply

OUT = ROOT / "output" / "explain"
INDEXES = ("fs_year_profit", "loans_borrower", "collateral_loan",
           "payments_date_brin", "loans_chargeoff", "borrowers_name_trgm")
QUERY_INDEXES = ("fs_year_profit + loans_borrower", "loans_borrower + collateral_loan",
                 "payments_date_brin", "loans_chargeoff", "borrowers_name_trgm")


def scan_types(plan):
    types = {plan["Node Type"]} if "Scan" in plan["Node Type"] else set()
    for child in plan.get("Plans", []):
        types.update(scan_types(child))
    return types


def describe_plan(node, level=0):
    relation = node.get("Relation Name", "")
    index = node.get("Index Name", "")
    label = " ".join(part for part in (node["Node Type"], relation, index) if part)
    detail = (
        f"{'  '*level}- {label}, строк за цикл {node.get('Actual Rows', 0)}, "
        f"циклов {node.get('Actual Loops', 0)}, исключено фильтром за цикл "
        f"{node.get('Rows Removed by Filter', 0)}"
    )
    lines = [detail]
    for child in node.get("Plans", []):
        lines.extend(describe_plan(child, level + 1))
    return lines


def restart():
    subprocess.run(["docker", "compose", "restart", "db"], cwd=ROOT, check=True)
    for _ in range(60):
        try:
            with connect() as conn:
                conn.execute("SELECT 1")
            return
        except psycopg.OperationalError:
            time.sleep(1)
    raise RuntimeError("PostgreSQL не поднялся после перезапуска")


def measure(query, path, repetitions):
    with connect() as conn:
        results = []
        for run in range(repetitions):
            result = conn.execute("EXPLAIN (ANALYZE, BUFFERS, SETTINGS, FORMAT JSON) " + query).fetchone()[0][0]
            path.with_name(path.name + f"-{run + 1}.json").write_text(
                json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            root = result["Plan"]
            results.append((result["Execution Time"], root.get("Shared Read Blocks", 0),
                            root.get("Shared Hit Blocks", 0), ", ".join(sorted(scan_types(root))) or "—"))
        return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restart", action="store_true", help="перезапустить Compose PostgreSQL перед каждым Q")
    parser.add_argument("--update-readme", action="store_true", help="вставить результаты в README")
    args = parser.parse_args()
    text = (ROOT / "sql/queries.sql").read_text(encoding="utf-8")
    queries = re.split(r"^-- Q\d+\.[^\n]*\n", text, flags=re.MULTILINE)[1:6]
    assert len(queries) == 5
    results = {}
    with connect() as conn:
        version = conn.execute("SHOW server_version").fetchone()[0]
        block_size = conn.execute("SHOW block_size").fetchone()[0]
        loans = conn.execute("SELECT count(*) FROM loans").fetchone()[0]
        payments = conn.execute("SELECT count(*) FROM payments").fetchone()[0]
    for phase in ("before", "after"):
        with connect() as conn:
            if phase == "before":
                for index in INDEXES:
                    conn.execute(f"DROP INDEX IF EXISTS credit.{index}")
            else:
                apply(conn, "indexes.sql")
        for number, query in enumerate(queries, start=1):
            if args.restart:
                restart()
            directory = OUT / phase
            directory.mkdir(parents=True, exist_ok=True)
            results[phase, number] = measure(query.strip(), directory / f"q{number}", 4)
    lines = [
        "### Сравнение планов PostgreSQL", "",
        f"PostgreSQL {version}, размер блока {block_size} Б, кредитов {loans:,}, платежей {payments:,}.",
        "",
        ("Перед первым запуском каждого Q перезапущен PostgreSQL. Файловый кеш ОС мог сохраниться."
         if args.restart else "Стенд не перезапускался. Первый прогон служит прогревом."),
        "Время и буферы приведены для прогона №1 и медианы прогонов №2–4. Read означает чтение вне shared_buffers.",
        "",
        "| Q | Индекс | Первый, мс до / после | Медиана, мс до / после | Read до / после | Hit до / после | План до → после |",
        "|---|---|---|---|---|---|---|",
    ]
    for n, index in enumerate(QUERY_INDEXES, start=1):
        a, b = results["before", n], results["after", n]
        median = lambda rows, column: statistics.median(row[column] for row in rows[1:])
        lines.append(
            f"| {n} | `{index}` | {a[0][0]:.3f} / {b[0][0]:.3f} | {median(a,0):.3f} / {median(b,0):.3f} | "
            f"{a[0][1]} / {b[0][1]} | {a[0][2]} / {b[0][2]} | {a[0][3]} → {b[0][3]} |"
        )
    lines.extend(["", "#### Разбор Q1", ""])
    for phase, label in (("before", "До индексов"), ("after", "После индексов")):
        result = json.loads((OUT / phase / "q1-1.json").read_text(encoding="utf-8"))
        lines.extend([f"**{label}**", "", *describe_plan(result["Plan"]), ""])
    early = statistics.median(row[0] for row in results["before", 1][1:])
    late = statistics.median(row[0] for row in results["after", 1][1:])
    if late > 0:
        lines.append(f"Отношение медианы до к медиане после для Q1 — {early/late:.2f}×.")
    (OUT / "summary.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    if args.update_readme:
        readme = ROOT / "README.md"
        source = readme.read_text(encoding="utf-8")
        start, finish = "<!-- BENCHMARK_START -->", "<!-- BENCHMARK_END -->"
        intro, right = source.split(start, 1)
        _, outro = right.split(finish, 1)
        readme.write_text(intro + start + "\n\n" + "\n".join(lines) + "\n\n" + finish + outro,
                          encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
