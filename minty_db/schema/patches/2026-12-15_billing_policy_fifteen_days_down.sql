-- The way back from 2026-12-15_billing_policy_fifteen_days.sql: the seven-day DEFAULTs of
-- 2026-12-12. The live row is not touched.

ALTER TABLE billing_policy ALTER COLUMN past_due_window_days SET DEFAULT 7;
ALTER TABLE billing_policy ALTER COLUMN retry_offsets_days SET DEFAULT '1,3,5';
