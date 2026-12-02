SET search_path = credit, public;
BEGIN;
UPDATE borrowers SET phone = 'DEMO-AUDIT' WHERE id = 1;
DO $$
BEGIN
 IF NOT EXISTS (SELECT FROM audit_log WHERE table_name='borrowers' AND operation='UPDATE'
                AND new_row->>'phone'='DEMO-AUDIT') THEN RAISE EXCEPTION 'Нет записи аудита'; END IF;
 BEGIN
   INSERT INTO loans(borrower_id,bank_id,approved_on,amount,balance,status)
   SELECT borrower_id,bank_id,approved_on,99999999999999,0,'ACTIVE'
   FROM loans WHERE id=1;
   RAISE EXCEPTION 'Триггер пропустил превышение';
 EXCEPTION WHEN check_violation THEN
   IF SQLERRM NOT LIKE '%превышает 50%' THEN RAISE; END IF;
   RAISE NOTICE 'Ожидаемый отказ INSERT (23514): %', SQLERRM;
 END;
 BEGIN
   UPDATE loans SET amount = 99999999999999 WHERE id = 1;
   RAISE EXCEPTION 'Триггер пропустил превышение при UPDATE';
 EXCEPTION WHEN check_violation THEN
   IF SQLERRM NOT LIKE '%превышает 50%' THEN RAISE; END IF;
   RAISE NOTICE 'Ожидаемый отказ UPDATE (23514): %', SQLERRM;
 END;
END $$;
SELECT db_user, changed_at, table_name, operation, old_row->>'phone' AS old_phone, new_row->>'phone' AS new_phone
FROM audit_log WHERE table_name='borrowers' AND new_row->>'phone'='DEMO-AUDIT';
SET LOCAL ROLE credit_analyst;
SELECT * FROM mv_borrower_risk LIMIT 3;
DO $$ BEGIN
 BEGIN PERFORM document_number FROM guarantors LIMIT 1;
 RAISE EXCEPTION 'ПДн доступны аналитику';
 EXCEPTION WHEN insufficient_privilege THEN RAISE NOTICE 'Аналитик: ожидаемый запрет на SELECT ПДн'; END;
END $$;
RESET ROLE;
SET LOCAL ROLE credit_operator;
UPDATE loans SET balance=balance WHERE id=1;
DO $$ BEGIN
 BEGIN UPDATE loans SET status='PAID' WHERE id=1;
 RAISE EXCEPTION 'Оператор изменил статус';
 EXCEPTION WHEN insufficient_privilege THEN RAISE NOTICE 'Оператор: ожидаемый запрет на UPDATE статуса'; END;
END $$;
RESET ROLE;
SET LOCAL ROLE loan_committee;
SELECT get_credit_risk(1);
UPDATE loans SET status=status WHERE id=1;
DO $$ BEGIN
 BEGIN DELETE FROM loans WHERE id=1;
 RAISE EXCEPTION 'Комитет удалил кредит';
 EXCEPTION WHEN insufficient_privilege THEN RAISE NOTICE 'Комитет: ожидаемый запрет на DELETE'; END;
END $$;
RESET ROLE;
SET LOCAL ROLE security_auditor;
SELECT count(*) FROM audit_log;
DO $$ BEGIN
 BEGIN DELETE FROM audit_log;
 RAISE EXCEPTION 'Аудитор удалил журнал';
 EXCEPTION WHEN insufficient_privilege THEN RAISE NOTICE 'Аудитор: ожидаемый запрет на DELETE'; END;
END $$;
ROLLBACK;
