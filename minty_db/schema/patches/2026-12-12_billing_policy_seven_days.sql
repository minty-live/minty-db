-- 2026-12-12 (the owner): the past-due window is 7 days, as the General Terms' section 7 says
-- ("If payment remains outstanding for seven days after its due date ..."), with dunning
-- retries on days 1, 3 and 5. This changes the billing_policy columns' DEFAULTs only, for a
-- database already recorded at 0001; the live ROW is set by hand (an UPDATE with updated_by),
-- not here.
--
-- The baseline is minty_db/schema/01_schema_rebased.sql, so a fresh build already has it:
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-12_billing_policy_seven_days.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-12_billing_policy_seven_days.sql --apply
--
-- Re-runnable. The way back is its _down.sql.

ALTER TABLE billing_policy ALTER COLUMN past_due_window_days SET DEFAULT 7;
ALTER TABLE billing_policy ALTER COLUMN retry_offsets_days SET DEFAULT '1,3,5';
