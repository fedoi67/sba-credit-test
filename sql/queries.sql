SET search_path = credit, public;
-- Q1. Пять самых прибыльных заёмщиков за последний отчётный год и их активный долг.
WITH top_profit AS (
 SELECT borrower_id, net_profit FROM financial_statements
 WHERE fiscal_year = (SELECT max(fiscal_year) FROM financial_statements)
 ORDER BY net_profit DESC, borrower_id LIMIT 5
)
SELECT t.borrower_id, t.net_profit, coalesce(sum(l.balance),0) AS unpaid
FROM top_profit t LEFT JOIN loans l ON l.borrower_id = t.borrower_id AND l.status = 'ACTIVE'
GROUP BY t.borrower_id, t.net_profit ORDER BY t.net_profit DESC,t.borrower_id;
-- Q2. Карточка заёмщика: договоры и суммарный залог.
SELECT l.id, l.amount, l.status,
 (SELECT sum(c.valuation) FROM collaterals c WHERE c.loan_id = l.id) AS collateral
FROM loans l WHERE borrower_id = 42;
-- Q3. Месячный объём платежей в последнем квартале 2025 года.
SELECT date_trunc('month',paid_on::timestamp) AS month, sum(amount)
FROM payments WHERE paid_on >= DATE '2025-10-01' AND paid_on < DATE '2026-01-01' GROUP BY 1 ORDER BY 1;
-- Q4. Списания за квартал исторических данных по штатам.
SELECT b.state, count(*) AS defaults, sum(l.loss) AS losses FROM loans l JOIN borrowers b ON b.id=l.borrower_id
WHERE l.status='DEFAULT' AND l.charged_off_on >= DATE '2025-10-01' AND l.charged_off_on < DATE '2026-01-01' GROUP BY b.state;
-- Q5. Поиск по редкому фрагменту условного имени.
SELECT id, company_name FROM borrowers WHERE company_name ILIKE '%juniper%';
-- Q6. Все договоры с обеспечением ниже 80 процентов, включая договоры без залога.
SELECT l.id, l.amount, coalesce(c.total,0) AS collateral
FROM loans l LEFT JOIN (
 SELECT loan_id, sum(valuation) AS total FROM collaterals GROUP BY loan_id
) c ON c.loan_id=l.id
WHERE coalesce(c.total,0) < l.amount * 0.8;
-- Q7. Доля дефолтов и потери по отрасли. В знаменателе договоры с известным статусом.
SELECT b.sector, count(*) AS known_loans,
 round(avg((l.status='DEFAULT')::integer)*100,2) AS default_pct,
 sum(l.loss) FILTER (WHERE l.status='DEFAULT') AS loss
FROM loans l JOIN borrowers b ON b.id = l.borrower_id WHERE l.status <> 'UNKNOWN' GROUP BY b.sector;
-- Q8. Отчётные годы с падением выручки более 30 процентов.
WITH history AS (
 SELECT *, lag(revenue) OVER w AS prior_revenue, lag(fiscal_year) OVER w AS prior_year
 FROM financial_statements WINDOW w AS (PARTITION BY borrower_id ORDER BY fiscal_year)
)
SELECT borrower_id, fiscal_year, prior_revenue, revenue FROM history
WHERE fiscal_year = prior_year + 1 AND prior_revenue > 0 AND revenue < prior_revenue * 0.7;
