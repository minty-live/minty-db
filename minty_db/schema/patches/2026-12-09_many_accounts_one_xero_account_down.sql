-- 2026-12-09: the way back from 2026-12-09_many_accounts_one_xero_account.sql - one Minty account
-- per Xero account again, and no 'chart_replaced'. It refuses while two accounts share one Xero
-- account, two picks share one, or a company has a 'chart_replaced' matching open: rematch those
-- first. One transaction, rolled back unless --apply. Run it only with the services back on a
-- minty-db before v0.28.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM account_info WHERE xero_account_id IS NOT NULL
             GROUP BY entity_id, xero_account_id HAVING count(*) > 1) THEN
    RAISE EXCEPTION 'two or more accounts still share one Xero account: rematch them first';
  END IF;
  IF EXISTS (SELECT 1 FROM account_match_draft GROUP BY xero_account_id HAVING count(*) > 1) THEN
    RAISE EXCEPTION 'two or more matching picks still share one Xero account: rematch them first';
  END IF;
  IF EXISTS (SELECT 1 FROM entities WHERE xero_matching = 'chart_replaced') THEN
    RAISE EXCEPTION 'a company still has a chart_replaced matching open: finish or close it first';
  END IF;
END $$;

DROP INDEX idx_account_entity_xero;
ALTER TABLE account_info ADD CONSTRAINT uq_account_entity_xero UNIQUE (entity_id, xero_account_id);

DROP INDEX idx_account_active_xero_link;
ALTER TABLE account_info
  ADD CONSTRAINT uq_account_active_xero_link UNIQUE (entity_id, active_xero_link) DEFERRABLE INITIALLY IMMEDIATE;

DROP INDEX idx_account_match_draft_xero;
CREATE UNIQUE INDEX uq_account_match_draft_xero ON account_match_draft (xero_account_id);

ALTER TYPE xero_matching RENAME TO xero_matching_old;
CREATE TYPE xero_matching AS ENUM ('first','new_accounts','new_org','change');
ALTER TABLE entities ALTER COLUMN xero_matching TYPE xero_matching USING xero_matching::text::xero_matching;
DROP TYPE xero_matching_old;

SELECT 'one Minty account per Xero account again; chart_replaced gone' AS done;
