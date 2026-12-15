-- 2026-12-15 (the owner): the past-due window is 15 days again, with dunning retries on days
-- 1, 4, 7, 10 and 13 (the last one two days inside the window, minty-subscription-api's
-- policy.MIN_SETTLE_GAP_DAYS). The General Terms' section 7 ("may suspend" once payment is
-- seven days outstanding) is unchanged: it permits suspending later. This changes the
-- billing_policy columns' DEFAULTs only, for a database already recorded at 0001; the live ROW
-- is set by hand (an UPDATE with updated_by), not here.
--
-- The baseline is minty_db/schema/01_schema_rebased.sql, so a fresh build already has it:
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-15_billing_policy_fifteen_days.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-15_billing_policy_fifteen_days.sql --apply
--
-- Re-runnable. The way back is its _down.sql.

ALTER TABLE billing_policy ALTER COLUMN past_due_window_days SET DEFAULT 15;
ALTER TABLE billing_policy ALTER COLUMN retry_offsets_days SET DEFAULT '1,4,7,10,13';
