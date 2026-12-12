-- 2026-12-12 (the owner): subscription_arrears - the unpaid days of a paid module whose past-due window
-- ran out (its failed renewal invoice is voided at termination; the days it used are kept here and
-- charged when it is reactivated) - for a database already recorded at 0001 (minty-db v0.30).
--
-- The baseline is minty_db/schema/01_schema_rebased.sql (its last section), so a fresh build already
-- has it:
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-12_subscription_arrears.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-12_subscription_arrears.sql --apply
--
-- Additive: old code never reads it. Apply it BEFORE the subscription-api that writes it. Not
-- re-runnable: a second run stops at the guard. The way back is its _down.sql.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables
             WHERE table_schema = current_schema() AND table_name = 'subscription_arrears') THEN
    RAISE EXCEPTION 'subscription_arrears is already in this schema';
  END IF;
END $$;

CREATE TABLE subscription_arrears (
  id                 UUID         NOT NULL DEFAULT gen_random_uuid(),
  entity_id          UUID         NOT NULL,
  function_code      module_code  NOT NULL,
  payer_user_id      UUID         NOT NULL,
  billing_group_id   UUID         NULL,
  source_invoice_id  UUID         NOT NULL,
  period_start       TIMESTAMPTZ  NOT NULL,
  period_end         TIMESTAMPTZ  NOT NULL,
  ended_at           TIMESTAMPTZ  NOT NULL,
  amount             INTEGER      NOT NULL,   -- cents
  unit_amount        INTEGER      NOT NULL,   -- cents: this module's share of the period's price
  currency           CHAR(3)      NOT NULL,
  state              VARCHAR(10)  NOT NULL DEFAULT 'owed',
  settled_invoice_id UUID         NULL,
  settled_at         TIMESTAMPTZ  NULL,
  created_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),
  updated_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),
  CONSTRAINT subscription_arrears_pkey PRIMARY KEY (id),
  CONSTRAINT uq_sa_invoice_entity_code UNIQUE (source_invoice_id, entity_id, function_code),
  CONSTRAINT fk_sa_entity   FOREIGN KEY (entity_id)          REFERENCES entities (id) ON DELETE CASCADE,
  CONSTRAINT fk_sa_payer    FOREIGN KEY (payer_user_id)      REFERENCES "user" (id),
  CONSTRAINT fk_sa_group    FOREIGN KEY (billing_group_id)   REFERENCES payer_billing_group (id) ON DELETE SET NULL,
  CONSTRAINT fk_sa_source   FOREIGN KEY (source_invoice_id)  REFERENCES subscription_invoice (id),
  CONSTRAINT fk_sa_settled  FOREIGN KEY (settled_invoice_id) REFERENCES subscription_invoice (id) ON DELETE SET NULL,
  CONSTRAINT fk_sa_currency FOREIGN KEY (currency)           REFERENCES currency_info (currency_code),
  CONSTRAINT ck_sa_state    CHECK (state IN ('owed', 'settled')),
  CONSTRAINT ck_sa_settled  CHECK ((state = 'settled') = (settled_at IS NOT NULL)),
  CONSTRAINT ck_sa_span     CHECK (period_start <= ended_at AND ended_at <= period_end),
  CONSTRAINT ck_sa_amount   CHECK (amount >= 0 AND unit_amount >= 0)
);
CREATE INDEX idx_sa_owed ON subscription_arrears (entity_id, function_code) WHERE state = 'owed';
CREATE TRIGGER trg_subscription_arrears_updated BEFORE UPDATE ON subscription_arrears
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

