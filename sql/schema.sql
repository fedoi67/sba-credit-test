CREATE SCHEMA credit;
SET search_path = credit, public;
CREATE TABLE states (code varchar(2) PRIMARY KEY);
CREATE TABLE sectors (code varchar(2) PRIMARY KEY);
CREATE TABLE banks (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, name text NOT NULL UNIQUE);
CREATE TABLE borrowers (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 company_name text NOT NULL, state varchar(2) NOT NULL REFERENCES states,
 sector varchar(2) NOT NULL REFERENCES sectors, phone text,
 updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE financial_statements (
 borrower_id bigint REFERENCES borrowers, fiscal_year integer NOT NULL CHECK (fiscal_year BETWEEN 1900 AND 2200),
 revenue numeric(16,2) NOT NULL CHECK (revenue >= 0), net_profit numeric(16,2) NOT NULL,
 PRIMARY KEY (borrower_id, fiscal_year)
);
CREATE TABLE loans (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, borrower_id bigint NOT NULL REFERENCES borrowers,
 bank_id bigint NOT NULL REFERENCES banks, approved_on date NOT NULL,
 amount numeric(16,2) NOT NULL CHECK (amount > 0),
 balance numeric(16,2) NOT NULL CHECK (balance BETWEEN 0 AND amount),
 status text NOT NULL CHECK (status IN ('ACTIVE','PAID','DEFAULT','UNKNOWN')),
 program text NOT NULL DEFAULT 'DEMO' CHECK (program IN ('DEMO','7a','504','KAGGLE')),
 charged_off_on date, loss numeric(16,2) CHECK (loss >= 0)
);
CREATE TABLE guarantors (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, full_name text NOT NULL,
 document_number text NOT NULL UNIQUE, birth_year integer NOT NULL CHECK (birth_year BETWEEN 1900 AND 2100)
);
CREATE TABLE loan_guarantors (
 loan_id bigint REFERENCES loans, guarantor_id bigint REFERENCES guarantors,
 PRIMARY KEY (loan_id, guarantor_id)
);
CREATE TABLE collaterals (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, loan_id bigint NOT NULL REFERENCES loans,
 valuation numeric(16,2) NOT NULL CHECK (valuation >= 0)
);
CREATE TABLE payments (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, loan_id bigint NOT NULL REFERENCES loans,
 paid_on date NOT NULL, amount numeric(16,2) NOT NULL CHECK (amount > 0)
);
CREATE TABLE borrower_versions (
 borrower_id bigint REFERENCES borrowers, valid_from timestamptz NOT NULL, valid_to timestamptz,
 company_name text NOT NULL, state varchar(2) NOT NULL REFERENCES states, sector varchar(2) NOT NULL REFERENCES sectors,
 PRIMARY KEY (borrower_id, valid_from), CHECK (valid_to > valid_from)
);
CREATE UNIQUE INDEX one_current_version ON borrower_versions(borrower_id) WHERE valid_to IS NULL;
CREATE INDEX borrowers_sector ON borrowers(sector);
CREATE TABLE audit_log (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, db_user name NOT NULL DEFAULT session_user,
 changed_at timestamptz NOT NULL DEFAULT clock_timestamp(), table_name name NOT NULL,
 operation text NOT NULL CHECK (operation IN ('INSERT','UPDATE','DELETE')), old_row jsonb, new_row jsonb
);
