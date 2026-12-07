-- The way back from 2026-12-07_report_deposit_correction.sql: report loses deposit_correction. It
-- stops while a report holds one (the adjustment would be lost and that day's till would read short).
-- One transaction, rolled back unless --apply.
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-07_report_deposit_correction_down.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-07_report_deposit_correction_down.sql --apply

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM report WHERE deposit_correction IS NOT NULL) THEN
    RAISE EXCEPTION 'a report still holds a deposit_correction';
  END IF;
END $$;

ALTER TABLE report DROP COLUMN deposit_correction;

SELECT 'report.deposit_correction dropped' AS done;
