-- The way back from 2026-12-03_ai_policy_retired_columns.sql: ai_policy gets default_grant and
-- cycle_tokens back, empty, and limit_rules back as '[]' (no extra cap) - what they held when
-- dropped. One transaction, rolled back unless --apply.
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-03_ai_policy_retired_columns_down.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-03_ai_policy_retired_columns_down.sql --apply

ALTER TABLE ai_policy
  ADD COLUMN default_grant JSONB NULL,
  ADD COLUMN cycle_tokens INTEGER NULL,
  ADD CONSTRAINT ck_ai_policy_grant_object CHECK (default_grant IS NULL OR jsonb_typeof(default_grant) = 'object'),
  ADD CONSTRAINT ck_ai_policy_cycle_tokens CHECK (cycle_tokens IS NULL OR cycle_tokens > 0),
  ADD COLUMN limit_rules JSONB NOT NULL DEFAULT '[]'::jsonb,
  ADD CONSTRAINT ck_ai_policy_rules_list CHECK (jsonb_typeof(limit_rules) = 'array');
-- the column never had a default: '[]' only fills the existing row
ALTER TABLE ai_policy ALTER COLUMN limit_rules DROP DEFAULT;

SELECT 'ai_policy: default_grant, cycle_tokens and limit_rules back (empty)' AS done;
