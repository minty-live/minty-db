-- 2026-12-21 (the user): the business type is asked before the Xero question and required - for a
-- database already recorded at 0001 (minty-db v0.37). Part 1 of 2: business_type gains 'other',
-- "None of these" (no template suggestions; it was NULL). Its own file because a new enum value
-- cannot be used in the transaction that adds it; part 2 is 2026-12-21_business_type_required.sql.
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-21_business_type_other.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-21_business_type_other.sql --apply
--
-- Additive: old code never reads 'other'. Apply it, then part 2, BEFORE the onboarding-api and
-- petty-cash-api that write and read it. Re-runnable (IF NOT EXISTS). No way back: Postgres cannot
-- drop an enum value, and an unused one is harmless.

ALTER TYPE business_type ADD VALUE IF NOT EXISTS 'other';

SELECT 'business_type has other' AS done;
