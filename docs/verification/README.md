# Финальная проверка

Прогон 2 декабря 2026 года выполнен на официальной выгрузке SBA 7(a) от 30 сентября 2026 года. Источник доступен на [портале SBA](https://data.sba.gov/dataset/7a-504-foia).

| Файл | Принято | Пропущено | SHA-256 |
|---|---:|---:|---|
| [FOIA_7a_FY1991_FY1999_asof_260930.csv](https://data.sba.gov/sites/default/files/uploaded_resources/FOIA_7a_FY1991_FY1999_asof_260930.csv) | 337 030 | 3 | `d28df8e5d78a7aedcfb03693c5d42f0f0a38557470b5c8201cafce326e5c567d` |
| [FOIA_7a_FY2000_FY2009_asof_260930.csv](https://data.sba.gov/sites/default/files/uploaded_resources/FOIA_7a_FY2000_FY2009_asof_260930.csv) | 690 333 | 0 | `e0122bce7e468fc1c4bb6f0a24100bfa0ead8c6065332a2b28cb01671ba5273e` |
| [FOIA_7a_FY2010_FY2019_asof_260930.csv](https://data.sba.gov/sites/default/files/uploaded_resources/FOIA_7a_FY2010_FY2019_asof_260930.csv) | 545 751 | 0 | `39aa32b71fb5dbb4bfb178c9b3d597c92bb6903622027c2f8360d13e57d0abb2` |
| [FOIA_7a_FY2020_Present_asof_260930.csv](https://data.sba.gov/sites/default/files/uploaded_resources/FOIA_7a_FY2020_Present_asof_260930.csv) | 403 644 | 0 | `b56194df6da2c22c318fcfc9f8f087152bc54e2be391c4cc70316514c37ef8e6` |

Всего принято **1 976 758** исходных кредитных строк. В pandas-выгрузке витрины **1 669 236** строк.

- PostgreSQL отклонил INSERT и UPDATE с превышением кредитного лимита, вернув SQLSTATE 23514, и показал OLD/NEW в аудите.
- Проверены разрешённые действия и запреты для аналитика, оператора, комитета и аудитора.
- Выполнились восемь аналитических запросов, обновление витрины и запросы статистики PostgreSQL.
- Python выполнил параметризованное чтение, пакетную запись, откат к вложенной точке сохранения, SCD2 и CSV-экспорт. Дубликатов первичных ключей в 12 таблицах не обнаружено.

Контрольные вставки и обновления выполнялись внутри транзакций с откатом, поэтому они не добавили постоянных строк в портфель и журнал аудита.

Фактические индексы в первых планах после индексации

- Q1 — `fs_year_profit`, `loans_borrower`.
- Q2 — `collateral_loan`, `loans_borrower`.
- Q3 — `payments_date_brin`.
- Q4 — `borrowers_pkey`, `loans_chargeoff`.
- Q5 — `borrowers_name_trgm`.

Сохранены по четыре плана каждого из пяти запросов [до индексации](before) и [после индексации](after). Сравнение времени, буферов и разбор Q1 приведены в [README](../../README.md#результаты-эксперимента).

```text
program |  loans
---------+---------
 7a      | 1976758

 tables
--------
     12

 mart_rows
-----------
   1669236

 committed_audit_rows
----------------------
                    0
```
