-- 2026-12-24 (the user): xero_contact_org_link - each contact's Xero link per organisation, kept when
-- the contact lets go of it, so an organisation change never leaves a copy of every supplier (Lazy
-- Sunday, 24 Dec: 1,290 contact rows for 269 names), for a database already recorded at 0001
-- (minty-db v0.42). Read by minty-accounts-api's Finish and sync (switching back restores the links).
--
-- The baseline is minty_db/schema/01_schema_rebased.sql (its last section), so a fresh build already
-- has it:
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-24_xero_contact_org_link.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-24_xero_contact_org_link.sql --apply
--
-- Additive: old code never reads it; the trigger only adds rows. Backfilled from (a) every contact
-- linked now and (b) the latest 'unlinked' contact_change_log row per contact and organisation (what
-- each organisation change let go of), for a contact still active and not merged, where neither key
-- is taken. Not re-runnable: a second run stops at the guard. The way back is its _down.sql.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables
             WHERE table_schema = current_schema() AND table_name = 'xero_contact_org_link') THEN
    RAISE EXCEPTION 'xero_contact_org_link is already in this schema';
  END IF;
END $$;

-- xero_contact_org_link (2026-12-24; v0.42, the user): each contact's Xero link per organisation it
-- was linked in, kept when the contact lets go of it. An organisation change no longer leaves a copy
-- of every supplier (Lazy Sunday, 24 Dec: 1,290 rows for 269 names after 8 organisations): switching
-- back to an organisation restores each contact's link from here (accounts-api's Finish and sync),
-- and a contact with none is linked by name. Written only by trg_xcs_remember_link, so no writer of
-- xero_contact_sync is missed: a contact holding an organisation and a Xero id records them (the
-- organisation's other contact recorded with that Xero id lets go of it); a contact clearing its id
-- leaves its link here. One link per contact and organisation; one contact per Xero contact.
CREATE TABLE xero_contact_org_link (
  id              UUID         NOT NULL DEFAULT gen_random_uuid(),
  entity_id       UUID         NOT NULL,
  contact_id      UUID         NOT NULL,
  xero_org_id     VARCHAR(36)  NOT NULL,
  xero_contact_id VARCHAR(36)  NOT NULL,
  linked_at       TIMESTAMPTZ  NOT NULL DEFAULT now(),
  CONSTRAINT xero_contact_org_link_pkey PRIMARY KEY (id),
  CONSTRAINT uq_xcol_contact_org UNIQUE (contact_id, xero_org_id),
  CONSTRAINT uq_xcol_org_xero_contact UNIQUE (entity_id, xero_org_id, xero_contact_id),
  CONSTRAINT fk_xcol_contact FOREIGN KEY (contact_id, entity_id)
    REFERENCES xero_contact_sync (id, entity_id) ON DELETE CASCADE,
  CONSTRAINT fk_xcol_entity FOREIGN KEY (entity_id) REFERENCES entities (id) ON DELETE CASCADE
);

-- the table's own schema (TG_TABLE_SCHEMA), never the caller's search_path: the test build renames it
CREATE FUNCTION xero_contact_sync_remember_link() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.entity_id IS NULL OR coalesce(NEW.xero_contact_id, '') = '' OR coalesce(NEW.xero_org_id, '') = '' THEN
    RETURN NULL;
  END IF;
  EXECUTE format('DELETE FROM %I.xero_contact_org_link WHERE entity_id = $1 AND xero_org_id = $2 '
                 'AND xero_contact_id = $3 AND contact_id <> $4', TG_TABLE_SCHEMA)
    USING NEW.entity_id, NEW.xero_org_id, NEW.xero_contact_id, NEW.id;
  EXECUTE format('INSERT INTO %1$I.xero_contact_org_link (entity_id, contact_id, xero_org_id, xero_contact_id) '
                 'VALUES ($1, $2, $3, $4) ON CONFLICT (contact_id, xero_org_id) DO UPDATE '
                 'SET xero_contact_id = EXCLUDED.xero_contact_id, linked_at = now() '
                 'WHERE %1$I.xero_contact_org_link.xero_contact_id <> EXCLUDED.xero_contact_id', TG_TABLE_SCHEMA)
    USING NEW.entity_id, NEW.id, NEW.xero_org_id, NEW.xero_contact_id;
  RETURN NULL;
END $$;
CREATE TRIGGER trg_xcs_remember_link AFTER INSERT OR UPDATE OF xero_contact_id, xero_org_id ON xero_contact_sync
  FOR EACH ROW EXECUTE FUNCTION xero_contact_sync_remember_link();

INSERT INTO xero_contact_org_link (entity_id, contact_id, xero_org_id, xero_contact_id, linked_at)
SELECT entity_id, id, xero_org_id, xero_contact_id, updated_at
  FROM xero_contact_sync
 WHERE entity_id IS NOT NULL AND coalesce(xero_contact_id, '') <> '' AND coalesce(xero_org_id, '') <> ''
ON CONFLICT DO NOTHING;

INSERT INTO xero_contact_org_link (entity_id, contact_id, xero_org_id, xero_contact_id, linked_at)
SELECT DISTINCT ON (l.contact_id, l.xero_org_id) l.entity_id, l.contact_id, l.xero_org_id, l.xero_guid, l.changed_at
  FROM contact_change_log l
  JOIN xero_contact_sync c ON c.id = l.contact_id AND c.entity_id = l.entity_id
 WHERE l.kind = 'unlinked' AND coalesce(l.xero_org_id, '') <> '' AND coalesce(l.xero_guid, '') <> ''
   AND c.record_status = 'active' AND c.merged_into_id IS NULL
 ORDER BY l.contact_id, l.xero_org_id, l.changed_at DESC
ON CONFLICT DO NOTHING;

SELECT count(*) AS xero_contact_org_links FROM xero_contact_org_link;
