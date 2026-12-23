-- 2026-12-23 (the user): ai_read_answer - what the AI answered on a read (the suggestions as sent to
-- the browser) and, once the person saves, what they submitted - for a database already recorded
-- at 0001 (minty-db v0.40). One row per successful ai_read; linked to the expense line or bill it
-- became.
--
-- The baseline is minty_db/schema/01_schema_rebased.sql (its last section), so a fresh build already
-- has it:
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-23_ai_read_answer.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-23_ai_read_answer.sql --apply
--
-- Additive: old code never reads it. Apply it BEFORE any API that writes it. Not re-runnable: a
-- second run stops at the guard. The way back is its _down.sql.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables
             WHERE table_schema = current_schema() AND table_name = 'ai_read_answer') THEN
    RAISE EXCEPTION 'ai_read_answer is already in this schema';
  END IF;
END $$;

CREATE TABLE ai_read_answer (
  id                UUID         NOT NULL DEFAULT gen_random_uuid(),
  ai_read_id        UUID         NOT NULL,
  entity_id         UUID         NOT NULL,
  user_id           UUID         NULL,
  module            VARCHAR(20)  NOT NULL,
  answer            JSONB        NOT NULL,
  report_expense_id UUID         NULL,
  bill_id           UUID         NULL,
  submitted         JSONB        NULL,
  submitted_at      TIMESTAMPTZ  NULL,
  created_at        TIMESTAMPTZ  NOT NULL DEFAULT now(),
  CONSTRAINT ai_read_answer_pkey PRIMARY KEY (id),
  CONSTRAINT uq_aira_read UNIQUE (ai_read_id),
  CONSTRAINT fk_aira_read    FOREIGN KEY (ai_read_id)        REFERENCES ai_read (id)        ON DELETE CASCADE,
  CONSTRAINT fk_aira_entity  FOREIGN KEY (entity_id)         REFERENCES entities (id)       ON DELETE CASCADE,
  CONSTRAINT fk_aira_user    FOREIGN KEY (user_id)           REFERENCES "user" (id)         ON DELETE SET NULL,
  CONSTRAINT fk_aira_expense FOREIGN KEY (report_expense_id) REFERENCES report_expense (id) ON DELETE SET NULL,
  CONSTRAINT fk_aira_bill    FOREIGN KEY (bill_id)           REFERENCES bill (id)           ON DELETE SET NULL,
  CONSTRAINT ck_aira_module  CHECK (module IN ('petty_cash', 'payment_request')),
  CONSTRAINT ck_aira_answer  CHECK (jsonb_typeof(answer) = 'object'),
  CONSTRAINT ck_aira_record  CHECK (
       (report_expense_id IS NULL OR (module = 'petty_cash' AND bill_id IS NULL))
   AND (bill_id IS NULL OR module = 'payment_request')
  ),
  CONSTRAINT ck_aira_submitted CHECK (
    (submitted IS NULL) = (submitted_at IS NULL) AND (submitted IS NULL OR jsonb_typeof(submitted) = 'object')
  )
);
CREATE INDEX idx_aira_entity_created ON ai_read_answer (entity_id, created_at);
CREATE UNIQUE INDEX uq_aira_expense ON ai_read_answer (report_expense_id) WHERE report_expense_id IS NOT NULL;
CREATE UNIQUE INDEX uq_aira_bill    ON ai_read_answer (bill_id) WHERE bill_id IS NOT NULL;

SELECT count(*) AS ai_read_answer_indexes FROM pg_indexes
 WHERE schemaname = current_schema() AND tablename = 'ai_read_answer';
