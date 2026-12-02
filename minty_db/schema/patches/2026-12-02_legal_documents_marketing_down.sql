-- The way back from 2026-12-02_legal_documents_marketing.sql: marketing_consent is dropped,
-- user loses beta_account and terms_consent loses document (its one-row-per-version key back). It
-- stops if a row it would lose exists - a marketing choice, a marked beta account, or a consent row
-- for anything but the Terms (delete them first, deliberately). One transaction, rolled back unless
-- --apply. Run it only with every service back on a minty-db before v0.23.
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-02_legal_documents_marketing_down.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-02_legal_documents_marketing_down.sql --apply

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM marketing_consent)
     OR EXISTS (SELECT 1 FROM "user" WHERE beta_account)
     OR EXISTS (SELECT 1 FROM terms_consent WHERE document <> 'terms') THEN
    RAISE EXCEPTION 'the down patch would lose marketing choices, beta marks or Privacy/Beta Transition acceptances';
  END IF;
END $$;

DROP TABLE marketing_consent;
ALTER TABLE "user"
  DROP COLUMN beta_account;
ALTER TABLE terms_consent
  DROP CONSTRAINT uq_terms_consent_user_document_version,
  ADD CONSTRAINT uq_terms_consent_user_version UNIQUE (user_id, terms_version),
  DROP CONSTRAINT ck_terms_consent_document,
  DROP COLUMN document;

SELECT 'marketing_consent dropped; user: beta_account removed; terms_consent: document removed' AS done;
