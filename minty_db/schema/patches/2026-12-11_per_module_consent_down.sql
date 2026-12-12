-- The way back from 2026-12-11_per_module_consent.sql. It stops while a module consent row exists
-- (the history would be lost), while an audit row has no payer, or while two company rows share an
-- (entity, payer) - the old unique key could not come back. One transaction, rolled back unless --apply.
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-11_per_module_consent_down.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-11_per_module_consent_down.sql --apply

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM entity_billing_consent WHERE function_code IS NOT NULL) THEN
    RAISE EXCEPTION 'entity_billing_consent still holds per-module rows';
  END IF;
  IF EXISTS (SELECT 1 FROM subscription_audit_log WHERE payer_user_id IS NULL) THEN
    RAISE EXCEPTION 'subscription_audit_log holds rows with no payer';
  END IF;
END $$;

ALTER TABLE subscription_audit_log ALTER COLUMN payer_user_id SET NOT NULL;
DROP TRIGGER trg_ebcon_append_only ON entity_billing_consent;
DROP FUNCTION entity_billing_consent_append_only();

DROP INDEX idx_ebcon_entity_module_time;
ALTER TABLE entity_billing_consent
  DROP CONSTRAINT fk_ebcon_plan,
  DROP CONSTRAINT fk_ebcon_actor,
  DROP CONSTRAINT ck_ebcon_module_action,
  DROP CONSTRAINT ck_ebcon_action,
  DROP COLUMN currency,
  DROP COLUMN amount,
  DROP COLUMN plan_id,
  DROP COLUMN actor_user_id,
  DROP COLUMN action,
  DROP COLUMN function_code,
  ADD CONSTRAINT uq_entity_billing_consent_entity_user UNIQUE (entity_id, user_id);

ALTER TABLE entity_module_subscription DROP COLUMN confirmed_at;

SELECT 'per-module consent removed' AS done;
