"""Потоковый импорт Kaggle SBAnational.csv или официальных SBA FOIA CSV."""
import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from psycopg import Connection

COLUMNS = {
    "foia": ("borrname", "borrstate", "naicscode", "bankname", "approvaldate",
             "grossapproval", "loanstatus", "chargeoffdate", "grosschargeoffamount"),
    "kaggle": ("name", "state", "naics", "bank", "approvaldate", "grappv",
               "mis_status", "chgoffdate", "chgoffgr"),
}
STATUSES = {"P I F": "PAID", "PIF": "PAID", "PAID IN FULL": "PAID",
            "CHGOFF": "DEFAULT", "CHARGED OFF": "DEFAULT", "COMMIT": "ACTIVE",
            "EXEMPT": "UNKNOWN", "CURR": "ACTIVE"}


def parse_date(value):
    value = value.strip()
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d-%b-%Y", "%d-%b-%y", "%m/%d/%Y %H:%M:%S"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"неподдерживаемая дата {value!r}")


def money(value):
    cleaned = value.strip().replace("$", "").replace(",", "")
    return Decimal(cleaned) if cleaned else None


def records(path):
    try:
        with path.open(encoding="utf-8-sig") as source:
            yield from read_records(source, path)
    except UnicodeDecodeError:
        # Декодирование выбирается до COPY, поэтому строки не дублируются.
        raise ValueError(f"{path}: пересохраните файл в UTF-8 (CSV)") from None


def read_records(source, path):
    reader = csv.DictReader(source)
    headers = {name.strip().lower(): name for name in reader.fieldnames or []}
    kind = "foia" if "grossapproval" in headers else "kaggle"
    missing = set(COLUMNS[kind]) - headers.keys()
    if missing:
        raise ValueError(f"{path}: отсутствуют столбцы {sorted(missing)}")
    if kind == "foia" and "program" not in headers and not any(
        tag in path.name.lower() for tag in ("7a", "7(a)", "504")
    ):
        raise ValueError(f"{path}: имя FOIA-файла должно содержать 7a или 504")
    accepted = skipped = 0
    for row in reader:
        def value(key):
            return (row.get(headers.get(key)) or "").strip()

        try:
            name, state, sector, bank, date, amount, status, charged, loss = (
                value(key) for key in COLUMNS[kind]
            )
            approved, total = parse_date(date), money(amount)
            if approved is None or total is None or total <= 0:
                skipped += 1
                continue
            program = "KAGGLE"
            if kind == "foia":
                label = value("program") or path.name
                program = "504" if "504" in label else "7a"
            charge_date, damage = parse_date(charged), money(loss)
            accepted += 1
            yield (name or f"Unknown {path.name}:{reader.line_num}",
                   state.upper() if len(state) == 2 and state.isascii() and state.isalpha() else "ZZ",
                   sector[:2] if len(sector) >= 2 and sector[:2].isascii() and sector[:2].isdigit() else "00",
                   bank or "Unknown bank", approved, total, STATUSES.get(status.upper(), "UNKNOWN"),
                   program, charge_date, damage if damage is None or damage >= 0 else None)
        except (ValueError, ArithmeticError) as exc:
            raise ValueError(f"{path}:{reader.line_num}: {exc}") from exc
    print(f"{path.name}: принято {accepted:,}, пропущено {skipped:,}")


def load(conn: Connection, paths: list[Path], minimum: int):
    conn.execute("""
        CREATE TEMP TABLE incoming(
            company_name text, state varchar(2), sector varchar(2), bank text,
            approved_on date, amount numeric(16,2), status text, program text,
            charged_off_on date, loss numeric(16,2)
        ) ON COMMIT DROP
    """)
    total = 0
    with conn.cursor().copy("COPY incoming FROM STDIN") as copy:
        for path in paths:
            for row in records(path):
                copy.write_row(row)
                total += 1
    if total < minimum:
        raise ValueError(f"Получено {total:,} исходных строк, требуется {minimum:,}")
    for statement in (
        "INSERT INTO states SELECT DISTINCT state FROM incoming",
        "INSERT INTO sectors SELECT DISTINCT sector FROM incoming",
        "INSERT INTO banks(name) SELECT DISTINCT bank FROM incoming ORDER BY bank",
        """INSERT INTO borrowers(company_name,state,sector)
           SELECT DISTINCT company_name,state,sector FROM incoming ORDER BY company_name,state,sector""",
        "CREATE UNIQUE INDEX import_borrower_key ON borrowers(company_name,state,sector)",
        "ANALYZE incoming",
        "ANALYZE borrowers",
        """INSERT INTO loans(borrower_id,bank_id,approved_on,amount,balance,status,program,charged_off_on,loss)
           SELECT b.id,k.id,i.approved_on,i.amount,CASE WHEN i.status='ACTIVE' THEN round(i.amount*0.25,2) ELSE 0 END,i.status,i.program,i.charged_off_on,i.loss
           FROM incoming i JOIN borrowers b USING(company_name,state,sector)
           JOIN banks k ON k.name=i.bank ORDER BY i.approved_on,b.id""",
        "DROP INDEX import_borrower_key",
        """INSERT INTO financial_statements
           SELECT borrower_id,extract(year FROM approved_on)::int-1,4*max(amount),max(amount)*0.4
           FROM loans GROUP BY 1,2""",
        """INSERT INTO borrower_versions(borrower_id,valid_from,company_name,state,sector)
           SELECT id,updated_at,company_name,state,sector FROM borrowers""",
        """INSERT INTO guarantors(full_name,document_number,birth_year)
           SELECT 'Учебный поручитель ' || id, 'DEMO-DOC-' || id, 1960+(id%40)::int
           FROM loans WHERE id%10=0 ORDER BY id""",
        "INSERT INTO loan_guarantors SELECT 10*id,id FROM guarantors",
        "INSERT INTO collaterals(loan_id,valuation) SELECT id,round(amount*0.7,2) FROM loans WHERE id%5=0",
        """INSERT INTO payments(loan_id,paid_on,amount)
           SELECT id,approved_on+180,round(amount*0.05,2) FROM loans WHERE id%10=0 ORDER BY 2,1""",
    ):
        conn.execute(statement)
