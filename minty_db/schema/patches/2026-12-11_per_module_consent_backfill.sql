-- 2026-12-11: the DATA half of per-module consent (v0.29) - run ONLY after the owner has reviewed
-- the row list (the owner, 2026-12-11: "send me the list of rows before applying it"), right after
-- 2026-12-11_per_module_consent.sql and the subscription-api that reads it.
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-11_per_module_consent_backfill.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-11_per_module_consent_backfill.sql --apply
--
-- Keeps today's outcome: a row converts or renews afterwards exactly when it would have before.
-- For every module row with a payer that holds the company's old consent row (function_code NULL):
--   * phase 'trial' (never billed): confirmed_at = that consent's created_at, plus one 'activate' row;
--   * paid and live (phase 'active' or 'past_due'): one 'activate' row (so changing it later does not
--     re-ask), confirmed_at stays NULL (it is read for trials only).
-- The new rows keep the old row's created_at and source. The actor is the payer: every old row is
-- dated after the subscriber rule (2026-11-13), since when only the subscriber - who becomes the
-- payer - can activate or authorise, and a 'transfer' row is the new payer's own acceptance. The
-- plan and amount are the catalogue's price of the set the company continues with (prices have
-- never changed; check billing_plan on the target database before applying). Cancelled, expired and unconfirmed rows get nothing, so buying
-- them again asks. The company rows are left as they are. A second run stops at the guard.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM entity_billing_consent WHERE function_code IS NOT NULL) THEN
    RAISE EXCEPTION 'per-module consent rows already exist - the backfill has run';
  END IF;
END $$;

CREATE TEMP TABLE _backfill ON COMMIT DROP AS
SELECT s.id AS row_id, s.entity_id, s.function_code, s.payer_user_id, s.phase,
       c.created_at AS consent_at, c.source
  FROM entity_module_subscription s
  JOIN entity_billing_consent c
    ON c.entity_id = s.entity_id AND c.user_id = s.payer_user_id AND c.function_code IS NULL
 WHERE (s.phase = 'trial' AND s.first_billed_at IS NULL)
    OR (s.phase IN ('active', 'past_due') AND s.first_billed_at IS NOT NULL);

UPDATE entity_module_subscription s
   SET confirmed_at = b.consent_at
  FROM _backfill b
 WHERE s.id = b.row_id AND b.phase = 'trial';

-- What the summary showed: the plan of the company's set continuing after this backfill (its
-- confirmed trials and live paid modules), keyed as billing.plan_code keys it - the codes sorted
-- and joined with '+' (PETTY_CASH, PAYMENT_REQUEST, PAYMENT_REQUEST+PETTY_CASH).
CREATE TEMP TABLE _shown ON COMMIT DROP AS
SELECT entity_id, string_agg(code, '+' ORDER BY code) AS plan_code
  FROM (SELECT entity_id, function_code::text AS code
          FROM entity_module_subscription
         WHERE first_billed_at IS NOT NULL AND phase IN ('active', 'past_due')
        UNION
        SELECT entity_id, function_code::text FROM _backfill WHERE phase = 'trial') continuing
 WHERE entity_id IN (SELECT entity_id FROM _backfill)
 GROUP BY entity_id;

INSERT INTO entity_billing_consent
       (entity_id, user_id, source, created_at, function_code, action, actor_user_id,
        plan_id, amount, currency)
SELECT b.entity_id, b.payer_user_id, b.source, b.consent_at, b.function_code, 'activate',
       b.payer_user_id, p.id, p.amount, p.currency
  FROM _backfill b
  JOIN _shown sh ON sh.entity_id = b.entity_id
  LEFT JOIN billing_plan p ON p.code = sh.plan_code;

SELECT count(*) FILTER (WHERE phase = 'trial') || ' trials confirmed, '
       || count(*) || ' activate rows written' AS done
  FROM _backfill;
