-- 2026-12-21: the way back from 2026-12-21_cash_addition_bank.sql. It forgets each company's cash
-- addition bank (a company cash addition then comes from the deposit bank again). One transaction,
-- rolled back unless --apply. Run it only with the services back on a minty-db before v0.35.

ALTER TABLE entity_pettycash_settings
  DROP COLUMN cash_addition_bank_account_id;   -- with fk_eps_cash_add_bank_acct

SELECT 'cash_addition_bank_account_id removed' AS done;
