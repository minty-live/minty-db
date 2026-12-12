-- 2026-12-12 (the owner): invite + transfer in one step - a subscription transfer may be offered to
-- someone who is not yet in the entity's team (or has no Minty account), through an admin invitation
-- sent with it - for a database already recorded at 0001 (minty-db v0.32).
--
-- * subscription_transfer.invitation_id: the invitation sent WITH the offer (FK, SET NULL);
--   idx_st_invitation on the rows that have one.
-- * subscription_transfer.to_user_id may be NULL while the offer waits on that invitation;
--   ck_st_recipient keeps one of the two set.
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-12_transfer_invitation.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-12_transfer_invitation.sql --apply
--
-- Additive for today's code (every existing row names its recipient). Apply it BEFORE the
-- subscription-api and accounts-api that read it. Not re-runnable: a second run stops at the guard.
-- The way back is its _down.sql.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.columns
             WHERE table_schema = current_schema() AND table_name = 'subscription_transfer'
               AND column_name = 'invitation_id') THEN
    RAISE EXCEPTION 'subscription_transfer.invitation_id is already in this schema';
  END IF;
END $$;

ALTER TABLE subscription_transfer
  ALTER COLUMN to_user_id DROP NOT NULL,
  ADD COLUMN invitation_id UUID NULL,
  ADD CONSTRAINT fk_st_invitation FOREIGN KEY (invitation_id) REFERENCES invitation (id) ON DELETE SET NULL,
  ADD CONSTRAINT ck_st_recipient CHECK (to_user_id IS NOT NULL OR invitation_id IS NOT NULL);

CREATE INDEX idx_st_invitation ON subscription_transfer (invitation_id) WHERE invitation_id IS NOT NULL;
