-- 2026-12-21 (the owner): notice_dismissal - a pop-up a person closed, so it stays
-- closed for them on every device (first use: the trial-ending reminder's "Remind me later" /
-- "Got it", one row per checkpoint) - for a database already recorded at 0001 (minty-db v0.34).
--
-- The baseline is minty_db/schema/01_schema_rebased.sql (its last section), so a fresh build already
-- has it:
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-21_notice_dismissal.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-21_notice_dismissal.sql --apply
--
-- Additive: old code never reads it. Apply it BEFORE the subscription-api that writes it. Not
-- re-runnable: a second run stops at the guard. The way back is its _down.sql.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables
             WHERE table_schema = current_schema() AND table_name = 'notice_dismissal') THEN
    RAISE EXCEPTION 'notice_dismissal is already in this schema';
  END IF;
END $$;

CREATE TABLE notice_dismissal (
  id           UUID          NOT NULL DEFAULT gen_random_uuid(),
  user_id      UUID          NOT NULL,
  notice_key   VARCHAR(200)  NOT NULL,
  dismissed_at TIMESTAMPTZ   NOT NULL DEFAULT now(),
  CONSTRAINT notice_dismissal_pkey PRIMARY KEY (id),
  CONSTRAINT fk_nd_user FOREIGN KEY (user_id) REFERENCES "user" (id) ON DELETE CASCADE,
  CONSTRAINT uq_nd_user_key UNIQUE (user_id, notice_key)
);
