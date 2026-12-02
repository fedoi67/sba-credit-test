SET search_path = credit, public;
SELECT setseed(0.42);
INSERT INTO states VALUES ('CA'),('NY'),('TX'),('WA'),('ZZ');
INSERT INTO sectors VALUES ('11'),('23'),('31'),('44'),('54'),('00');
INSERT INTO banks(name) SELECT 'Demo Bank ' || n FROM generate_series(1,20) n ORDER BY n;
INSERT INTO borrowers(company_name,state,sector,phone)
SELECT CASE WHEN n % 997 = 0 THEN 'Juniper ' ELSE 'Demo Business ' END || n,
 (ARRAY['CA','NY','TX','WA'])[1+n%4], (ARRAY['11','23','31','44','54'])[1+n%5], 'DEMO-' || n
FROM generate_series(1, :borrowers) n ORDER BY n;
INSERT INTO financial_statements
SELECT id, y, round((400000+random()*2200000)::numeric,2), round((-100000+random()*450000)::numeric,2)
FROM borrowers CROSS JOIN generate_series(2021,2025) y;
INSERT INTO loans(borrower_id,bank_id,approved_on,amount,balance,status,charged_off_on,loss)
SELECT id, 1+id%20, DATE '2024-01-01'+(id%365)::int, 40000+id%120000,
 CASE WHEN id%10>=3 THEN 12000+id%30000 ELSE 0 END,
 CASE WHEN id%10=0 THEN 'DEFAULT' WHEN id%10<3 THEN 'PAID' ELSE 'ACTIVE' END,
 CASE WHEN id%10=0 THEN DATE '2025-01-01'+(id/10%365)::int END,
 CASE WHEN id%10=0 THEN 8000+id%20000 END
FROM borrowers ORDER BY id;
INSERT INTO guarantors(full_name,document_number,birth_year)
SELECT 'Учебный поручитель ' || id, 'DEMO-DOC-' || id, 1960+(id%40)::int FROM loans WHERE id%3=0 ORDER BY id;
INSERT INTO loan_guarantors
SELECT 3*id, id FROM guarantors;
INSERT INTO collaterals(loan_id,valuation)
SELECT id, round((amount*(0.2+random()))::numeric,2) FROM loans WHERE id%5<>0;
INSERT INTO payments(loan_id,paid_on,amount)
SELECT id, approved_on + offset_days, 500+id%1500 FROM loans
CROSS JOIN (VALUES(120),(360),(540)) d(offset_days) WHERE status <> 'DEFAULT' ORDER BY 2,1;
INSERT INTO borrower_versions(borrower_id,valid_from,company_name,state,sector)
SELECT id,updated_at,company_name,state,sector FROM borrowers;
