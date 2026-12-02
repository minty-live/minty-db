-- The way back from 2026-12-02_ai_user_rate.sql: ai_policy loses user_reads_per_minute and ai_read
-- its (user_id, created_at) index. One transaction, rolled back unless --apply. Run it only with
-- every service back on a minty-shared before v0.31.
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-02_ai_user_rate_down.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-02_ai_user_rate_down.sql --apply

DROP INDEX idx_ai_read_user_created;
ALTER TABLE ai_policy
  DROP CONSTRAINT ck_ai_policy_user_rate,
  DROP COLUMN user_reads_per_minute;

SELECT 'ai_policy: user_reads_per_minute removed; ai_read: idx_ai_read_user_created removed' AS done;
