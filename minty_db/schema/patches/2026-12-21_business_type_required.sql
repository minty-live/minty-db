-- 2026-12-21 (the user): the business type is asked before the Xero question and required - for a
-- database already recorded at 0001 (minty-db v0.37). Part 2 of 2; run
-- 2026-12-21_business_type_other.sql (part 1) first, with --apply.
--
-- * Every live company (status <> 'onboarding') with no business type gets 'other' (the user: all
--   of them - those that chose "None of these" and those onboarded before the question). Their
--   behaviour does not change: the APIs read 'other' as they read NULL, and a company from before
--   the questions still tells itself apart by uses_sales_cash IS NULL.
-- * ck_entities_business_type_live: a live company always has a business type; one still
--   onboarding may have none until step 4 asks (finalize refuses without it).
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-21_business_type_required.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-21_business_type_required.sql --apply
--
-- Apply it BEFORE the onboarding-api that asks for the type first (the old one finalizes a Xero
-- company with no type, which the constraint refuses). Not re-runnable: a second run stops at the
-- guard. The way back is its _down.sql. The SELECT is the report.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_constraint
             WHERE conname = 'ck_entities_business_type_live' AND connamespace = current_schema()::regnamespace) THEN
    RAISE EXCEPTION 'ck_entities_business_type_live is already in this schema';
  END IF;
END $$;

CREATE TEMP TABLE business_type_backfill ON COMMIT DROP AS
  SELECT id FROM entities WHERE business_type IS NULL AND status <> 'onboarding';

UPDATE entities SET business_type = 'other' WHERE id IN (SELECT id FROM business_type_backfill);

ALTER TABLE entities
  ADD CONSTRAINT ck_entities_business_type_live CHECK (status = 'onboarding' OR business_type IS NOT NULL);

SELECT (SELECT count(*) FROM business_type_backfill) AS live_companies_set_to_other,
       (SELECT count(*) FROM entities WHERE business_type IS NULL) AS onboarding_without_a_type;
