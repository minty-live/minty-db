-- 2026-12-08 (the owner: Select Company sorts by "Last viewed", the viewer's own visits):
-- entity_view - when each person last opened each company. One row per person and company; every
-- visit moves viewed_at. Its own table because a superuser opens companies they hold no
-- user_entity row in. For a database already recorded at 0001.
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-08_entity_view.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-08_entity_view.sql --apply
--
-- Additive: code that does not know the table ignores it, so the patch goes BEFORE the
-- accounts-api that writes it. A second run stops at the guard. The way back is its _down.sql.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables
             WHERE table_schema = current_schema() AND table_name = 'entity_view') THEN
    RAISE EXCEPTION 'entity_view is already in this schema';
  END IF;
END $$;

CREATE TABLE entity_view (
  user_id   UUID         NOT NULL,
  entity_id UUID         NOT NULL,
  viewed_at TIMESTAMPTZ  NOT NULL DEFAULT now(),
  CONSTRAINT entity_view_pkey PRIMARY KEY (user_id, entity_id),
  CONSTRAINT fk_ev_user   FOREIGN KEY (user_id)   REFERENCES "user" (id)  ON DELETE CASCADE,
  CONSTRAINT fk_ev_entity FOREIGN KEY (entity_id) REFERENCES entities (id) ON DELETE CASCADE
);
CREATE INDEX idx_entity_view_entity ON entity_view (entity_id);

SELECT 'entity_view added' AS done;
