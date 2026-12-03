-- 2026-12-03 (the user: "drop default_grant and cycle_tokens", then "limit rules can be dropped
-- too"): ai_policy loses default_grant (the 2026-11-27 AI trial's size) and cycle_tokens (the
-- token-sized period grant) - both unread since minty-shared v0.31, whose allowance is cycle_hkd -
-- and limit_rules (extra caps over every company, never set: the user prefers each limit as a column
-- of its own - cycle_hkd, user_reads_per_minute) - for a database already recorded at 0001.
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-03_ai_policy_retired_columns.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-03_ai_policy_retired_columns.sql --apply
--
-- Run it only once every service reading ai_policy is on minty-shared v0.33: earlier versions still
-- SELECT these columns, so on them the policy would stop loading and AI reading would turn off. It
-- stops if default_grant or cycle_tokens still holds a value, or limit_rules is not empty ('[]'),
-- and a second run stops at the guard. The way back is its _down.sql.

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                 WHERE table_schema = current_schema() AND table_name = 'ai_policy'
                   AND column_name = 'default_grant') THEN
    RAISE EXCEPTION 'ai_policy.default_grant is already dropped from this schema';
  END IF;
  IF EXISTS (SELECT 1 FROM ai_policy WHERE default_grant IS NOT NULL OR cycle_tokens IS NOT NULL
                                         OR jsonb_array_length(limit_rules) > 0) THEN
    RAISE EXCEPTION 'ai_policy.default_grant, cycle_tokens or limit_rules still holds a value';
  END IF;
END $$;

ALTER TABLE ai_policy
  DROP CONSTRAINT ck_ai_policy_grant_object,
  DROP CONSTRAINT ck_ai_policy_cycle_tokens,
  DROP CONSTRAINT ck_ai_policy_rules_list,
  DROP COLUMN default_grant,
  DROP COLUMN cycle_tokens,
  DROP COLUMN limit_rules;

SELECT 'ai_policy: default_grant, cycle_tokens and limit_rules dropped' AS done;
