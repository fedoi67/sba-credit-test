# Предметная область и карта данных

Система моделирует портфель банка, выдающего кредиты малому бизнесу под государственные гарантии. Оператор заводит заёмщиков, договоры, поручителей, залоги и платежи. При выдаче PostgreSQL сверяет сумму договора с прошлогодней выручкой. Комитет оценивает долговую нагрузку и меняет статус договора. Аналитик сравнивает отрасли, ищет недостаточное обеспечение и наблюдает за изменением выручки. Аудитор проверяет, кто менял чувствительные данные. Финансовая витрина собирает сведения для отчётов и выгрузок.

## Сущности и ключи

| Таблица | Первичный ключ | Назначение и связи |
|---|---|---|
| states | code | Справочник штатов, один штат для многих заёмщиков |
| sectors | code | Справочник отраслей NAICS 2, одна отрасль для многих заёмщиков |
| banks | id | Уникальное название банка, один банк для многих договоров |
| borrowers | id | Заёмщик, ссылки на штат и отрасль |
| financial_statements | borrower_id, fiscal_year | Отчётность в разрезе заёмщика и года |
| loans | id | Договор со ссылками на банк и заёмщика |
| guarantors | id | Поручитель с уникальным номером документа |
| loan_guarantors | loan_id, guarantor_id | Связь M:N между договорами и поручителями |
| collaterals | id | Оценки обеспечения, 0:N для договора |
| payments | id | Платежи, 0:N для договора |
| borrower_versions | borrower_id, valid_from | История SCD2, 0:N для заёмщика, максимум одна открытая версия |
| audit_log | id | События изменения, строка аудита сохраняется после удаления записи |

Каждая таблица хранит факты об одной сущности. Платежи и залоги вынесены из договоров, поэтому добавление платежа не дублирует сумму договора и реквизиты банка. Записи в датасете связываются с заёмщиком по названию, штату и отрасли. Это эвристика сопоставления, а не идентификатор юридического лица.

## Карта данных

| Источник | Сущность | Атрибут | Тип | Пример | Обяз. | Уник. | Категория |
|---|---|---|---|---|---|---|---|
| SBA | states | code | varchar(2) | CA | да | да | открытые |
| SBA, префикс NAICS | sectors | code | varchar(2) | 54 | да | да | открытые |
| БД | banks | id | bigint | 1 | да | да | служебные |
| SBA | banks | name | text | Demo Bank 1 | да | да | открытые |
| БД | borrowers | id | bigint | 42 | да | да | служебные |
| SBA | borrowers | company_name | text | Demo Business 42 | да | нет | открытое поле источника, может идентифицировать ИП |
| SBA | borrowers | state, sector | varchar(2) | CA, 54 | да | нет | открытые справочники, FK |
| Генератор | borrowers | phone | text | DEMO-42 | нет | нет | модель ПДн |
| БД | borrowers | updated_at | timestamptz | 2026-01-01 10:00+00 | да | нет | служебные |
| БД, генератор | financial_statements | borrower_id, fiscal_year | bigint, integer | 42, 2025 | да | вместе | ключ, FK на заёмщика |
| Генератор | financial_statements | revenue, net_profit | numeric(16,2) | 400000.00, 70000.00 | да | нет | модель КТ |
| БД | loans | id | bigint | 23 | да | да | служебные |
| БД | loans | borrower_id, bank_id | bigint | 42, 1 | да | нет | FK |
| SBA | loans | approved_on, amount, status, program | date, numeric(16,2), text, text | 2024-01-01, 42000.00, ACTIVE, 7a | да | нет | поля открытого источника |
| SBA | loans | charged_off_on, loss | date, numeric(16,2) | 2025-11-05, 8010.00 | нет | нет | поля открытого источника |
| Генератор | loans | balance | numeric(16,2) | 15000.00 | да | нет | модель КТ |
| БД | guarantors | id | bigint | 3 | да | да | служебные |
| Генератор | guarantors | full_name, birth_year | text, integer | Учебный поручитель 3, 1963 | да | нет | модель ПДн |
| Генератор | guarantors | document_number | text | DEMO-DOC-3 | да | да | модель ПДн |
| Генератор | loan_guarantors | loan_id, guarantor_id | bigint | 30, 3 | да | вместе | FK, связь с ПДн |
| БД, генератор | collaterals | id, loan_id, valuation | bigint, bigint, numeric(16,2) | 1, 23, 10000.00 | да | id | модель КТ, loan_id — FK |
| БД, генератор | payments | id, loan_id, paid_on, amount | bigint, bigint, date, numeric(16,2) | 2, 23, 2025-11-21, 1000.00 | да | id | модель КТ, loan_id — FK |
| БД | borrower_versions | borrower_id, valid_from | bigint, timestamptz | 42, 2026-01-01 10:00+00 | да | вместе | составной PK, FK |
| БД | borrower_versions | valid_to | timestamptz | NULL | нет | нет | NULL для текущей версии |
| Снимок | borrower_versions | company_name, state, sector | text, varchar(2), varchar(2) | Demo Business 42, CA, 54 | да | нет | профиль заёмщика, два FK |
| БД | audit_log | id, db_user, changed_at | bigint, name, timestamptz | 10, sba, 2026-01-01 10:00+00 | да | id | служебные |
| БД | audit_log | table_name, operation | name, text | borrowers, UPDATE | да | нет | служебные |
| БД | audit_log | old_row, new_row | jsonb | {"phone":"DEMO-42"} | нет | нет | может содержать ПДн и КТ |

`numeric(16,2)` сохраняет точность денежных сумм. `date` подходит для бизнес-даты, `timestamptz` для события и границ версии. `CHECK` обеспечивает диапазоны суммы и остатка, `UNIQUE` гарантирует уникальность банка и документа, FK защищают ссылочную целостность. Первичные ключи и уникальные ограничения уже имеют B-tree. Отдельный B-tree на отрасли заёмщика создаётся в DDL. Набор для замеров создаётся после измерения исходного плана.
