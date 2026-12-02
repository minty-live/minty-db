-- The way back from 2026-12-02_ai_hkd_allowance.sql: ai_policy loses cycle_hkd and hkd_per_usd,
-- ai_read loses cost_hkd, ai_grant loses hkd_total and the 'credit' source. It stops if any grant is
-- sized in HKD (delete or resize them first: they would hold no cap). One transaction, rolled back
-- unless --apply. Run it only with every service back on a minty-db before v0.23.
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-02_ai_hkd_allowance_down.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-02_ai_hkd_allowance_down.sql --apply

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM ai_grant WHERE hkd_total IS NOT NULL OR source = 'credit') THEN
    RAISE EXCEPTION 'ai_grant still holds grants in HKD';
  END IF;
END $$;

ALTER TABLE ai_policy
  DROP CONSTRAINT ck_ai_policy_hkd_per_usd,
  DROP CONSTRAINT ck_ai_policy_cycle_hkd,
  DROP COLUMN hkd_per_usd,
  DROP COLUMN cycle_hkd;
ALTER TABLE ai_read
  DROP CONSTRAINT ck_ai_read_cost_hkd,
  DROP COLUMN cost_hkd;
ALTER TABLE ai_grant
  DROP CONSTRAINT ck_ai_grant_source,
  ADD CONSTRAINT ck_ai_grant_source CHECK (source IN ('default', 'manual', 'trial', 'cycle')),
  DROP CONSTRAINT ck_ai_grant_hkd,
  DROP CONSTRAINT ck_ai_grant_caps,
  ADD CONSTRAINT ck_ai_grant_caps CHECK (tokens_total IS NOT NULL OR reads_total IS NOT NULL),
  DROP COLUMN hkd_total;

SELECT 'ai_grant: hkd_total and credit removed; ai_read: cost_hkd removed; ai_policy: cycle_hkd, hkd_per_usd removed' AS done;
