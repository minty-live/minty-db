-- 2026-12-12 (the user): pettycash_settings_history - every change to the Petty Cash start date or
-- opening balance (entity_pettycash_settings.start_date / opening_balance): who, when, old -> new,
-- one row per field changed - for a database already recorded at 0001 (minty-db v0.29).
--
-- The baseline is minty_db/schema/01_schema_rebased.sql (its last section), so a fresh build already
-- has it:
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-12_pettycash_settings_history.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-12_pettycash_settings_history.sql --apply
--
-- Additive: old code never reads it. Apply it BEFORE the petty-cash-api that writes it. Not
-- re-runnable: a second run stops at the guard. The way back is its _down.sql.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables
             WHERE table_schema = current_schema() AND table_name = 'pettycash_settings_history') THEN
    RAISE EXCEPTION 'pettycash_settings_history is already in this schema';
  END IF;
END $$;

CREATE TABLE pettycash_settings_history (
  id         UUID         NOT NULL DEFAULT gen_random_uuid(),
  entity_id  UUID         NOT NULL,
  user_id    UUID         NULL,
  field      VARCHAR(32)  NOT NULL,
  old_value  TEXT         NULL,
  new_value  TEXT         NULL,
  created_at TIMESTAMPTZ  NOT NULL DEFAULT now(),
  CONSTRAINT pettycash_settings_history_pkey PRIMARY KEY (id),
  CONSTRAINT fk_psh_entity FOREIGN KEY (entity_id) REFERENCES entities (id) ON DELETE CASCADE,
  CONSTRAINT fk_psh_user   FOREIGN KEY (user_id)   REFERENCES "user" (id)   ON DELETE SET NULL,
  CONSTRAINT ck_psh_field  CHECK (field IN ('start_date', 'opening_balance'))
);
CREATE INDEX idx_psh_entity_time ON pettycash_settings_history (entity_id, created_at DESC);
