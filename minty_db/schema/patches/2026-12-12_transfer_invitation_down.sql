-- The way back from 2026-12-12_transfer_invitation.sql (minty-db v0.32 -> v0.31).
--
-- Refuses while an offer has no recipient account yet (to_user_id NULL): putting NOT NULL back
-- would need those offers gone, which is a decision, not a rollback.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM subscription_transfer WHERE to_user_id IS NULL) THEN
    RAISE EXCEPTION 'an invitation-only transfer offer exists; close it before going back';
  END IF;
END $$;

DROP INDEX idx_st_invitation;
ALTER TABLE subscription_transfer
  DROP CONSTRAINT ck_st_recipient,
  DROP CONSTRAINT fk_st_invitation,
  DROP COLUMN invitation_id,
  ALTER COLUMN to_user_id SET NOT NULL;
