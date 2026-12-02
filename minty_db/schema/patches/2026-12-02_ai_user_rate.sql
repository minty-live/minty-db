-- 2026-12-02: the AI readers' per-person speed limit (the user) - ai_policy gains
-- user_reads_per_minute (default 10, NULL = no cap) and ai_read an index on (user_id, created_at)
-- for its count - for a database already recorded at 0001. Run after 2026-12-02_ai_hkd_allowance.sql.
--
-- The baseline is minty_db/schema/01_schema_rebased.sql (its last section), so a fresh build already
-- has all of it:
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-02_ai_user_rate.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-02_ai_user_rate.sql --apply
--
-- Additive: old code ignores the column, so the patch goes BEFORE minty-shared v0.31 (which SELECTs
-- it). The existing policy row takes the default, 10. Not re-runnable: a second run stops at the
-- guard. The way back is its _down.sql.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.columns
             WHERE table_schema = current_schema() AND table_name = 'ai_policy'
               AND column_name = 'user_reads_per_minute') THEN
    RAISE EXCEPTION 'ai_policy.user_reads_per_minute is already in this schema';
  END IF;
END $$;

ALTER TABLE ai_policy
  ADD COLUMN user_reads_per_minute INTEGER NULL DEFAULT 10,
  ADD CONSTRAINT ck_ai_policy_user_rate CHECK (user_reads_per_minute IS NULL OR user_reads_per_minute > 0);
CREATE INDEX idx_ai_read_user_created ON ai_read (user_id, created_at);

SELECT 'ai_policy: user_reads_per_minute; ai_read: idx_ai_read_user_created' AS done,
       (SELECT user_reads_per_minute FROM ai_policy WHERE id = 1) AS policy_value;
