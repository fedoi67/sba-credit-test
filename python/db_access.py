"""Подключение и прикладные операции для командной демонстрации."""
from pathlib import Path

import pandas as pd
import psycopg
from psycopg import sql

TRACKED_TABLES = (
    "states", "sectors", "banks", "borrowers", "financial_statements", "loans",
    "guarantors", "loan_guarantors", "collaterals", "payments", "borrower_versions", "audit_log",
)


def connect():
    return psycopg.connect(options="-c search_path=credit,public", autocommit=True)


def get_borrower_loans(conn, borrower_id):
    return conn.execute(
        "SELECT id, approved_on, status, amount, balance FROM loans WHERE borrower_id = %s ORDER BY id",
        (borrower_id,),
    ).fetchall()


def issue_loan(conn, borrower_id, bank_id, approval_date, amount):
    with conn.transaction():
        return conn.execute(
            """INSERT INTO loans(borrower_id,bank_id,approved_on,amount,balance,status)
               VALUES (%s,%s,%s,%s,%s,'ACTIVE') RETURNING id""",
            (borrower_id, bank_id, approval_date, amount, amount),
        ).fetchone()[0]


def batch_load(conn, borrowers, reports):
    """Пакетная запись учебных заёмщиков и их отчётности одной транзакцией."""
    if len(borrowers) != len(reports):
        raise ValueError("Для каждого заёмщика требуется отчёт")
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO borrowers(company_name,state,sector) VALUES (%s,%s,%s) RETURNING id",
            borrowers, returning=True,
        )
        ids = []
        for result in cur.results():
            ids.append(result.fetchone()[0])
        cur.executemany(
            "INSERT INTO financial_statements(borrower_id,fiscal_year,revenue,net_profit) VALUES (%s,%s,%s,%s)",
            [(borrower_id, *report) for borrower_id, report in zip(ids, reports, strict=True)],
        )
    return ids


def sync_borrower_versions(conn, borrower_id):
    """SCD2. Все синхронизации одного заёмщика сериализуются блокировкой его строки."""
    with conn.transaction():
        snapshot = conn.execute(
            "SELECT company_name,state,sector FROM borrowers WHERE id=%s FOR UPDATE",
            (borrower_id,),
        ).fetchone()
        if snapshot is None:
            raise ValueError(f"Заёмщик {borrower_id} отсутствует")
        current = conn.execute(
            """SELECT company_name,state,sector FROM borrower_versions
               WHERE borrower_id=%s AND valid_to IS NULL""", (borrower_id,),
        ).fetchone()
        if current == snapshot:
            return False
        boundary = conn.execute("SELECT clock_timestamp()").fetchone()[0]
        conn.execute(
            "UPDATE borrower_versions SET valid_to=%s WHERE borrower_id=%s AND valid_to IS NULL",
            (boundary, borrower_id),
        )
        conn.execute(
            """INSERT INTO borrower_versions(borrower_id,valid_from,company_name,state,sector)
               VALUES (%s,%s,%s,%s,%s)""",
            (borrower_id, boundary, *snapshot),
        )
        return True


def export_mart(conn, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with conn.transaction(), conn.cursor("export_risk") as cur, destination.open("w", newline="", encoding="utf-8") as file:
        cur.execute("SELECT * FROM mv_borrower_risk ORDER BY borrower_id")
        columns = [field.name for field in cur.description]
        pd.DataFrame(columns=columns).to_csv(file, index=False)
        while rows := cur.fetchmany(20_000):
            pd.DataFrame.from_records(rows, columns=columns).to_csv(file, index=False, header=False)
            total += len(rows)
    return total


def check_data_quality(conn):
    for table in TRACKED_TABLES:
        columns = conn.execute(
            """SELECT column_name FROM information_schema.columns
               WHERE table_schema='credit' AND table_name=%s ORDER BY ordinal_position""", (table,),
        ).fetchall()
        pk = conn.execute(
            """SELECT a.attname FROM pg_index i JOIN pg_attribute a
               ON a.attrelid=i.indrelid AND a.attnum=ANY(i.indkey)
               WHERE i.indrelid=to_regclass(%s) AND i.indisprimary""", (f"credit.{table}",),
        ).fetchall()
        table_name = sql.Identifier("credit", table)
        null_counts = sql.SQL(", ").join(
            sql.SQL("count(*) FILTER (WHERE {} IS NULL)").format(sql.Identifier(col)) for (col,) in columns
        )
        counts = conn.execute(sql.SQL("SELECT count(*), {} FROM {}").format(null_counts, table_name)).fetchone()
        keys = sql.SQL(", ").join(sql.Identifier(col) for (col,) in pk)
        duplicates = conn.execute(
            sql.SQL("SELECT count(*) FROM (SELECT 1 FROM {} GROUP BY {} HAVING count(*)>1) d").format(table_name, keys)
        ).fetchone()[0]
        print(table, "строк:", counts[0], "NULL:", dict(zip((c[0] for c in columns), counts[1:])),
              "повторяющихся PK:", duplicates)


def demo(conn, output):
    state = conn.execute("SELECT code FROM states ORDER BY code LIMIT 1").fetchone()[0]
    sector = conn.execute("SELECT code FROM sectors ORDER BY code LIMIT 1").fetchone()[0]
    bank = conn.execute("SELECT min(id) FROM banks").fetchone()[0]
    borrowers = [("DEMO Batch A", state, sector), ("DEMO Batch B", state, sector)]
    with conn.transaction(force_rollback=True):
        borrower_id, _ = batch_load(conn, borrowers, [(2025, 400000, 70000), (2025, 800000, 150000)])
        issue_loan(conn, borrower_id, bank, "2026-01-01", 100000)
        try:
            issue_loan(conn, borrower_id, bank, "2026-01-01", 300000)
        except psycopg.errors.CheckViolation as exc:
            print("Ожидаемый откат вложенной транзакции:", exc.diag.message_primary)
        else:
            raise AssertionError("Триггер допустил превышение")
        loans = get_borrower_loans(conn, borrower_id)
        assert len(loans) == 1
        print("Кредиты нового заёмщика:", loans)
        assert sync_borrower_versions(conn, borrower_id)
        conn.execute("UPDATE borrowers SET company_name=%s WHERE id=%s", ("DEMO Batch Renamed", borrower_id))
        assert sync_borrower_versions(conn, borrower_id)
        assert not sync_borrower_versions(conn, borrower_id)
        print("История SCD2:", conn.execute(
            "SELECT company_name,valid_from,valid_to FROM borrower_versions WHERE borrower_id=%s ORDER BY valid_from",
            (borrower_id,),
        ).fetchall())
    print("Строк в CSV:", export_mart(conn, output))
    check_data_quality(conn)


if __name__ == "__main__":
    with connect() as connection:
        demo(connection, Path("output/mv_borrower_risk.csv"))
