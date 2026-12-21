-- 2026-12-21 (the owner): a paid module whose past-due window ran out is SUSPENDED, not cancelled -
-- for a database already recorded at 0001 (minty-db v0.38). 'cancelled' is now only the end of the
-- customer's own cancellation; 'suspended' keeps the failed renewal due (charged in full when the
-- customer comes back - minty-subscription-api's reactivation). Its own file because a new enum value
-- cannot be used in the transaction that adds it (the subscription-api backfill uses it after).
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-21_subscription_phase_suspended.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-21_subscription_phase_suspended.sql --apply
--
-- Additive: old code never writes 'suspended'. Apply it BEFORE the subscription-api that writes it.
-- Re-runnable (IF NOT EXISTS). No way back: Postgres cannot drop an enum value, and an unused one is
-- harmless.

ALTER TYPE subscription_phase ADD VALUE IF NOT EXISTS 'suspended';

SELECT 'subscription_phase has suspended' AS done;
