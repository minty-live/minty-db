-- 2026-12-24 (the user): xero_rate_budget - one shared budget per Xero organisation for every Minty
-- service and worker that calls Xero (60 calls a minute, 5 at once, per organisation), for a
-- database already recorded at 0001 (minty-db v0.41). Written by minty-shared-py v0.43's
-- minty_shared.django.xero_gate (minty-payment-request-api, minty-petty-cash-api,
-- minty-accounts-api).
--
-- The baseline is minty_db/schema/01_schema_rebased.sql (its last section), so a fresh build already
-- has it:
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-24_xero_rate_budget.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-24_xero_rate_budget.sql --apply
--
-- Additive: old code never reads it. Apply it BEFORE any API that uses the gate. Not re-runnable: a
-- second run stops at the guard. The way back is its _down.sql.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables
             WHERE table_schema = current_schema() AND table_name = 'xero_rate_budget') THEN
    RAISE EXCEPTION 'xero_rate_budget is already in this schema';
  END IF;
END $$;

CREATE TABLE xero_rate_budget (
  xero_org_id UUID          NOT NULL,
  tokens      NUMERIC(8,3)  NOT NULL,
  refilled_at TIMESTAMPTZ   NOT NULL,
  CONSTRAINT xero_rate_budget_pkey PRIMARY KEY (xero_org_id),
  CONSTRAINT ck_xrb_tokens CHECK (tokens >= 0)
);

SELECT count(*) AS xero_rate_budget_columns FROM information_schema.columns
 WHERE table_schema = current_schema() AND table_name = 'xero_rate_budget';
