SET search_path = credit, public;
CREATE VIEW v_loan_portfolio AS
SELECT l.id AS loan_id, b.id AS borrower_id, b.state, b.sector, l.approved_on, l.amount, l.balance, l.status
FROM loans l JOIN borrowers b ON b.id = l.borrower_id;
CREATE VIEW v_guarantors_anon AS
SELECT birth_year / 10 * 10 AS birth_decade, count(*) AS total
FROM guarantors GROUP BY 1 HAVING count(*) >= 5;
CREATE MATERIALIZED VIEW mv_borrower_risk AS
WITH latest AS (
 SELECT DISTINCT ON (borrower_id) borrower_id, fiscal_year, revenue, net_profit
 FROM financial_statements ORDER BY borrower_id, fiscal_year DESC
), debts AS (
 SELECT borrower_id, sum(balance) AS debt FROM loans WHERE status = 'ACTIVE' GROUP BY borrower_id
)
SELECT b.id AS borrower_id, b.sector, b.state, f.fiscal_year, f.revenue, f.net_profit,
       coalesce(d.debt,0) AS debt, risk_level(coalesce(d.debt,0), f.revenue) AS risk
FROM borrowers b LEFT JOIN latest f ON f.borrower_id = b.id LEFT JOIN debts d ON d.borrower_id = b.id;
CREATE UNIQUE INDEX mv_borrower_risk_id ON mv_borrower_risk(borrower_id);
