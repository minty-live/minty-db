-- 2026-12-02: the T&C rework on Daily Minty (its plan's section b, slice 2) - terms_consent records
-- which document was accepted (terms, privacy, beta_transition; one row per person, document and
-- version), user.beta_account marks the accounts the cutover load brings from the live backup, and
-- marketing_consent keeps every marketing choice - for a database already recorded at 0001.
--
-- The baseline is minty_db/schema/01_schema_rebased.sql (its last section), so a fresh build already
-- has all of it:
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-02_legal_documents_marketing.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-02_legal_documents_marketing.sql --apply
--
-- Additive for today's code: every existing consent row becomes a 'terms' row (the column's
-- default), which is what it records, and the old code ignores the new column and table. The patch
-- goes BEFORE the code that reads them (accounts-api's owed-documents rule, slice 3) and before the
-- cutover rehearsal that sets beta_account (slice 4). Not re-runnable: a second run stops at the
-- guard. The way back is its _down.sql.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables
             WHERE table_schema = current_schema() AND table_name = 'marketing_consent') THEN
    RAISE EXCEPTION 'marketing_consent is already in this schema';
  END IF;
END $$;

ALTER TABLE terms_consent
  ADD COLUMN document VARCHAR(32) NOT NULL DEFAULT 'terms',
  ADD CONSTRAINT ck_terms_consent_document CHECK (document IN ('terms', 'privacy', 'beta_transition')),
  DROP CONSTRAINT uq_terms_consent_user_version,
  ADD CONSTRAINT uq_terms_consent_user_document_version UNIQUE (user_id, document, terms_version);
ALTER TABLE "user"
  ADD COLUMN beta_account BOOLEAN NOT NULL DEFAULT FALSE;
CREATE TABLE marketing_consent (
  id              UUID          NOT NULL DEFAULT gen_random_uuid(),
  user_id         UUID          NOT NULL,
  opted_in        BOOLEAN       NOT NULL,
  wording_version VARCHAR(32)   NOT NULL,
  scope           VARCHAR(64)   NOT NULL,
  source          VARCHAR(32)   NOT NULL,
  changed_at      TIMESTAMPTZ   NOT NULL DEFAULT now(),
  ip_address      VARCHAR(45)   NULL,
  user_agent      VARCHAR(512)  NULL,
  CONSTRAINT marketing_consent_pkey PRIMARY KEY (id),
  CONSTRAINT fk_mc_user FOREIGN KEY (user_id) REFERENCES "user" (id) ON DELETE CASCADE,
  CONSTRAINT ck_marketing_consent_source CHECK (source IN ('signup', 'beta_transition', 'terms_update', 'profile', 'unsubscribe'))
);
CREATE INDEX idx_marketing_consent_user_time ON marketing_consent (user_id, changed_at DESC);

SELECT 'terms_consent: document; user: beta_account; marketing_consent created' AS done;
