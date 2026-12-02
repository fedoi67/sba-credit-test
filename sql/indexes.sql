CREATE INDEX IF NOT EXISTS fs_year_profit ON credit.financial_statements(fiscal_year, net_profit DESC, borrower_id);
CREATE INDEX IF NOT EXISTS loans_borrower ON credit.loans(borrower_id);
CREATE INDEX IF NOT EXISTS collateral_loan ON credit.collaterals(loan_id);
CREATE INDEX IF NOT EXISTS payments_date_brin ON credit.payments USING brin(paid_on) WITH (pages_per_range=32);
CREATE INDEX IF NOT EXISTS loans_chargeoff ON credit.loans(charged_off_on) INCLUDE (borrower_id, loss) WHERE status = 'DEFAULT';
CREATE INDEX IF NOT EXISTS borrowers_name_trgm ON credit.borrowers USING gin(company_name gin_trgm_ops);
