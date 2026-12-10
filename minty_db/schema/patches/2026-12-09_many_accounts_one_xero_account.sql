-- 2026-12-09: several Minty accounts may share one Xero account (the owner, 2026-12-09) - for a
-- database already recorded at 0001 (minty-db v0.28).
--
-- * account_info: uq_account_entity_xero (entity_id, xero_account_id) and uq_account_active_xero_link
--   (entity_id, active_xero_link) become plain indexes - accounts are still never merged, but two or
--   more may be matched to one Xero account, each keeping its own row and history. A Xero BANK
--   account still takes one account: accounts-api's matching refuses a second.
-- * account_match_draft: uq_account_match_draft_xero becomes idx_account_match_draft_xero, so the
--   matching screen can save two picks of one Xero account.
-- * xero_matching gains 'chart_replaced': a reconnect to the same organisation whose chart no longer
--   has an account the company's accounts were on (Xero's chart replaced while disconnected).
--
-- The baseline is minty_db/schema/01_schema_rebased.sql, so a fresh build already has all of it:
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-09_many_accounts_one_xero_account.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-09_many_accounts_one_xero_account.sql --apply
--
-- Only loosens: old code (v0.27 and before) still runs on it - it never writes two accounts on one
-- Xero account, and never reads 'chart_replaced'. Apply it BEFORE the accounts-api that writes them.
-- Not re-runnable: a second run stops at the guard. The way back is its _down.sql.

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint
                 WHERE conname = 'uq_account_entity_xero' AND connamespace = current_schema()::regnamespace) THEN
    RAISE EXCEPTION 'many accounts to one Xero account is already in this schema';
  END IF;
END $$;

ALTER TABLE account_info DROP CONSTRAINT uq_account_entity_xero;
CREATE INDEX idx_account_entity_xero ON account_info (entity_id, xero_account_id);

ALTER TABLE account_info DROP CONSTRAINT uq_account_active_xero_link;
CREATE INDEX idx_account_active_xero_link ON account_info (entity_id, active_xero_link);

DROP INDEX uq_account_match_draft_xero;
CREATE INDEX idx_account_match_draft_xero ON account_match_draft (xero_account_id);

ALTER TYPE xero_matching ADD VALUE 'chart_replaced';

SELECT 'several accounts may now share one Xero account; xero_matching has chart_replaced' AS done;
