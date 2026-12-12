-- The way back from 2026-12-12_billing_policy_seven_days.sql: the 15-day window's DEFAULTs.
-- The live row is not touched.

ALTER TABLE billing_policy ALTER COLUMN past_due_window_days SET DEFAULT 15;
ALTER TABLE billing_policy ALTER COLUMN retry_offsets_days SET DEFAULT '1,2,3,4,5,6,7,8,9,10,11,12,13';
