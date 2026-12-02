-- 2026-12-02: the AI allowance in Hong Kong dollars (the user) - ai_grant gains hkd_total and the
-- 'credit' source, ai_read gains cost_hkd, ai_policy gains cycle_hkd and hkd_per_usd - for a database
-- already recorded at 0001.
--
-- The baseline is minty_db/schema/01_schema_rebased.sql (its last section), so a fresh build already
-- has all of it:
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-02_ai_hkd_allowance.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-02_ai_hkd_allowance.sql --apply
--
-- Additive: every existing grant still passes the new CHECKs and the old code ignores the new
-- columns, so the patch goes BEFORE the code that reads them (minty-shared v0.31). Setting the
-- policy's HKD 20 is a separate step, 2026-12-02_ai_hkd_policy.sql, after that code is live.
-- Not re-runnable: a second run stops at the guard. The way back is its _down.sql.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.columns
             WHERE table_schema = current_schema() AND table_name = 'ai_policy'
               AND column_name = 'cycle_hkd') THEN
    RAISE EXCEPTION 'ai_policy.cycle_hkd is already in this schema';
  END IF;
END $$;

ALTER TABLE ai_grant
  ADD COLUMN hkd_total NUMERIC(10,2) NULL,
  DROP CONSTRAINT ck_ai_grant_caps,
  ADD CONSTRAINT ck_ai_grant_caps CHECK (tokens_total IS NOT NULL OR reads_total IS NOT NULL OR hkd_total IS NOT NULL),
  ADD CONSTRAINT ck_ai_grant_hkd  CHECK (hkd_total IS NULL OR hkd_total > 0),
  DROP CONSTRAINT ck_ai_grant_source,
  ADD CONSTRAINT ck_ai_grant_source CHECK (source IN ('default', 'manual', 'trial', 'cycle', 'credit'));
ALTER TABLE ai_read
  ADD COLUMN cost_hkd NUMERIC(12,6) NULL,
  ADD CONSTRAINT ck_ai_read_cost_hkd CHECK (cost_hkd IS NULL OR cost_hkd >= 0);
ALTER TABLE ai_policy
  ADD COLUMN cycle_hkd   NUMERIC(10,2) NULL,
  ADD COLUMN hkd_per_usd NUMERIC(10,4) NOT NULL DEFAULT 7.8455,
  ADD CONSTRAINT ck_ai_policy_cycle_hkd   CHECK (cycle_hkd IS NULL OR cycle_hkd > 0),
  ADD CONSTRAINT ck_ai_policy_hkd_per_usd CHECK (hkd_per_usd > 0);

SELECT 'ai_grant: hkd_total and credit; ai_read: cost_hkd; ai_policy: cycle_hkd, hkd_per_usd' AS done;
