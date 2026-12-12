-- 2026-12-11: per-module trial activation and consent history (the owner, 2026-12-11) - for a
-- database already recorded at 0001 (minty-db v0.29).
--
-- * entity_module_subscription.confirmed_at: when the payer last confirmed the module; only a
--   confirmed trial converts at trial end, every other trial row expires.
-- * entity_billing_consent becomes append-only and per module: function_code, action
--   ('activate' | 'cancel'), actor_user_id (who pressed), plan_id/amount/currency (what the
--   confirmation showed). uq_entity_billing_consent_entity_user goes; the rows already there are
--   company-level history (function_code NULL) and stay as they are. A trigger refuses any UPDATE
--   or DELETE of it (a cascade from deleting the company or person, and the dev reset tools'
--   SET LOCAL minty.consent_reset = 'on', excepted).
-- * subscription_audit_log.payer_user_id may be NULL: a trial nobody activated is audited too.
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-11_per_module_consent.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-11_per_module_consent.sql --apply
--
-- Additive for readers, but old subscription-api (v0.10 models) inserts company rows and relies on
-- one row per (entity, payer) - so apply it together with the subscription-api that writes module
-- rows, and run 2026-12-11_per_module_consent_backfill.sql (the owner's reviewed list) right after.
-- Not re-runnable: a second run stops at the guard. The way back is its _down.sql.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.columns
             WHERE table_schema = current_schema() AND table_name = 'entity_module_subscription'
               AND column_name = 'confirmed_at') THEN
    RAISE EXCEPTION 'per-module consent is already in this schema';
  END IF;
END $$;

ALTER TABLE entity_module_subscription
  ADD COLUMN confirmed_at TIMESTAMPTZ NULL;

ALTER TABLE entity_billing_consent
  DROP CONSTRAINT uq_entity_billing_consent_entity_user,
  ADD COLUMN function_code module_code NULL,
  ADD COLUMN action        VARCHAR(10) NULL,
  ADD COLUMN actor_user_id UUID        NULL,
  ADD COLUMN plan_id       UUID        NULL,
  ADD COLUMN amount        INTEGER     NULL,
  ADD COLUMN currency      CHAR(3)     NULL,
  ADD CONSTRAINT ck_ebcon_action CHECK (action IN ('activate', 'cancel')),
  ADD CONSTRAINT ck_ebcon_module_action CHECK ((function_code IS NULL) = (action IS NULL)),
  ADD CONSTRAINT fk_ebcon_actor FOREIGN KEY (actor_user_id) REFERENCES "user" (id) ON DELETE SET NULL,
  ADD CONSTRAINT fk_ebcon_plan  FOREIGN KEY (plan_id) REFERENCES billing_plan (id);
CREATE INDEX idx_ebcon_entity_module_time ON entity_billing_consent (entity_id, function_code, created_at);

-- Append-only IN THE DATABASE (the owner, 2026-12-12): an UPDATE or DELETE is
-- refused, except a cascade from deleting the company or person itself (pg_trigger_depth() > 1 - the
-- FK action is the outer trigger) and the dev reset tools, which set minty.consent_reset = 'on' for
-- their own transaction (SET LOCAL). No production code deletes a company or a person.
CREATE FUNCTION entity_billing_consent_append_only() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF pg_trigger_depth() > 1 OR current_setting('minty.consent_reset', true) = 'on' THEN
    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
  END IF;
  RAISE EXCEPTION 'entity_billing_consent is append-only: % refused', TG_OP;
END $$;
CREATE TRIGGER trg_ebcon_append_only
  BEFORE UPDATE OR DELETE ON entity_billing_consent
  FOR EACH ROW EXECUTE FUNCTION entity_billing_consent_append_only();

-- subscription_audit_log.payer_user_id may be NULL (2026-12-12): a trial nobody activated has no payer,
-- and its expiry is still audited.
ALTER TABLE subscription_audit_log ALTER COLUMN payer_user_id DROP NOT NULL;

SELECT 'entity_module_subscription.confirmed_at added; entity_billing_consent is per module and append-only; subscription_audit_log.payer_user_id nullable' AS done;
