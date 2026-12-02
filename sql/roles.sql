SET search_path = credit, public;
DO $$
DECLARE role_name text;
BEGIN
 FOREACH role_name IN ARRAY ARRAY['credit_analyst','credit_operator','loan_committee','security_auditor'] LOOP
   IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = role_name) THEN
     EXECUTE format('CREATE ROLE %I NOLOGIN', role_name);
   END IF;
 END LOOP;
END $$;
REVOKE ALL ON SCHEMA credit FROM PUBLIC;
GRANT USAGE ON SCHEMA credit TO credit_analyst, credit_operator, loan_committee, security_auditor;
GRANT SELECT ON v_loan_portfolio, v_guarantors_anon, mv_borrower_risk TO credit_analyst;
GRANT SELECT ON states, sectors, banks, borrowers, loans, payments, collaterals, guarantors, loan_guarantors TO credit_operator;
GRANT INSERT ON borrowers, loans, payments, collaterals, guarantors, loan_guarantors TO credit_operator;
GRANT UPDATE (phone, company_name) ON borrowers TO credit_operator;
GRANT UPDATE (balance) ON loans TO credit_operator;
GRANT USAGE ON SEQUENCE borrowers_id_seq, loans_id_seq, payments_id_seq, collaterals_id_seq, guarantors_id_seq TO credit_operator;
GRANT SELECT ON loans, mv_borrower_risk, financial_statements TO loan_committee;
GRANT UPDATE (status) ON loans TO loan_committee;
GRANT EXECUTE ON FUNCTION get_credit_risk(bigint), risk_level(numeric,numeric) TO loan_committee;
GRANT SELECT (id) ON borrowers TO loan_committee;
GRANT SELECT ON audit_log TO security_auditor;
