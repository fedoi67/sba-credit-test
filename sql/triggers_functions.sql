SET search_path = credit, public;
CREATE FUNCTION risk_level(debt numeric, revenue numeric) RETURNS text
LANGUAGE sql IMMUTABLE SET search_path = pg_catalog AS $$
 SELECT CASE WHEN revenue IS NULL OR revenue <= 0 THEN 'HIGH'
             WHEN debt / revenue > 0.2 THEN 'HIGH'
             WHEN debt / revenue > 0.1 THEN 'MEDIUM' ELSE 'LOW' END
$$;
CREATE FUNCTION get_credit_risk(p_borrower_id bigint) RETURNS text
LANGUAGE plpgsql STABLE SET search_path = pg_catalog, credit AS $$
DECLARE income numeric; debt numeric;
BEGIN
 PERFORM 1 FROM borrowers WHERE id = p_borrower_id;
 IF NOT FOUND THEN RAISE EXCEPTION 'Заёмщик % отсутствует', p_borrower_id USING ERRCODE = 'P0002'; END IF;
 SELECT revenue INTO income FROM financial_statements WHERE borrower_id = p_borrower_id ORDER BY fiscal_year DESC LIMIT 1;
 SELECT coalesce(sum(balance),0) INTO debt FROM loans WHERE borrower_id = p_borrower_id AND status = 'ACTIVE';
 RETURN risk_level(debt, income);
END $$;
CREATE FUNCTION check_loan_limit() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, credit, pg_temp AS $$
DECLARE income numeric; previous_year integer := extract(year FROM NEW.approved_on)::integer - 1;
BEGIN
 SELECT revenue INTO income FROM financial_statements
 WHERE borrower_id = NEW.borrower_id AND fiscal_year = previous_year FOR SHARE;
 IF NOT FOUND THEN
   RAISE EXCEPTION 'Нет отчётности за % год для заёмщика %', previous_year, NEW.borrower_id USING ERRCODE = '23514';
 END IF;
 IF NEW.amount > income / 2 THEN
   RAISE EXCEPTION 'Сумма % превышает 50%% выручки % за % год', NEW.amount, income, previous_year USING ERRCODE = '23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER loan_limit BEFORE INSERT OR UPDATE ON loans
FOR EACH ROW EXECUTE FUNCTION check_loan_limit();
CREATE FUNCTION log_change() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, credit, pg_temp AS $$
BEGIN
 INSERT INTO audit_log(table_name, operation, old_row, new_row)
 VALUES (TG_TABLE_NAME, TG_OP, CASE WHEN TG_OP <> 'INSERT' THEN to_jsonb(OLD) END,
                              CASE WHEN TG_OP <> 'DELETE' THEN to_jsonb(NEW) END);
 RETURN NULL;
END $$;
DO $$
DECLARE tbl text;
BEGIN
 FOREACH tbl IN ARRAY ARRAY['borrowers','financial_statements','loans','guarantors','loan_guarantors','collaterals','payments','borrower_versions']
 LOOP
   EXECUTE format('CREATE TRIGGER audit_change AFTER INSERT OR UPDATE OR DELETE ON %I FOR EACH ROW EXECUTE FUNCTION log_change()', tbl);
 END LOOP;
END $$;
CREATE FUNCTION forbid_audit_change() RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN RAISE EXCEPTION 'Журнал аудита допускает только добавление' USING ERRCODE = '42501'; END $$;
CREATE TRIGGER audit_append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_log
FOR EACH STATEMENT EXECUTE FUNCTION forbid_audit_change();
CREATE FUNCTION stamp_borrower() RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN NEW.updated_at := clock_timestamp(); RETURN NEW; END $$;
CREATE TRIGGER borrower_stamp BEFORE UPDATE ON borrowers FOR EACH ROW EXECUTE FUNCTION stamp_borrower();
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA credit FROM PUBLIC;
