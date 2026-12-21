-- 2026-12-21 (the user): entity_pettycash_settings.cash_addition_bank_account_id - the bank a
-- company cash addition comes FROM, apart from the bank the day's deposit goes to (bank_account_id),
-- for a database already recorded at 0001 (minty-db v0.35).
--
-- The baseline is minty_db/schema/01_schema_rebased.sql (in the table's CREATE), so a fresh build
-- already has it:
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-21_cash_addition_bank.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-21_cash_addition_bank.sql --apply
--
-- Each company's deposit bank is copied in (the user's choice), so publishing a company cash
-- addition posts what it did before until someone picks another bank in Petty Cash Settings. Old
-- code ignores the column. Apply it BEFORE the APIs that read it. Not re-runnable: a second run
-- stops at the guard. The way back is its _down.sql.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.columns
             WHERE table_schema = current_schema() AND table_name = 'entity_pettycash_settings'
               AND column_name = 'cash_addition_bank_account_id') THEN
    RAISE EXCEPTION 'entity_pettycash_settings.cash_addition_bank_account_id is already in this schema';
  END IF;
END $$;

ALTER TABLE entity_pettycash_settings
  ADD COLUMN cash_addition_bank_account_id UUID NULL,
  ADD CONSTRAINT fk_eps_cash_add_bank_acct FOREIGN KEY (cash_addition_bank_account_id) REFERENCES account_info (id) ON DELETE SET NULL;

UPDATE entity_pettycash_settings
   SET cash_addition_bank_account_id = bank_account_id
 WHERE cash_addition_bank_account_id IS NULL AND bank_account_id IS NOT NULL;

SELECT count(*) AS companies_with_settings,
       count(cash_addition_bank_account_id) AS cash_addition_bank_copied
  FROM entity_pettycash_settings;
