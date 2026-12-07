-- 2026-12-07 (the owner: the Cash Count's Adjustment): report.deposit_correction - the cash the till
-- holds beyond its counted notes because the day's bank deposit was corrected after submit (the
-- dashboard's Before You Start). Original deposit minus corrected deposit, summed over every
-- correction; NULL = never corrected. For a database already recorded at 0001.
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-07_report_deposit_correction.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-07_report_deposit_correction.sql --apply
--
-- Additive: code that does not know the column ignores it, so the patch goes BEFORE the
-- petty-cash-api that writes it. A second run stops at the guard. The way back is its _down.sql.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.columns
             WHERE table_schema = current_schema() AND table_name = 'report'
               AND column_name = 'deposit_correction') THEN
    RAISE EXCEPTION 'report.deposit_correction is already in this schema';
  END IF;
END $$;

ALTER TABLE report
  ADD COLUMN deposit_correction NUMERIC(14,2) NULL;

SELECT 'report.deposit_correction added' AS done;
