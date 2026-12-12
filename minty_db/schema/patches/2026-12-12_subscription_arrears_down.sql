-- The way back from 2026-12-12_subscription_arrears.sql. Refuses while the table holds a row: what a
-- company owes would be lost.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM subscription_arrears) THEN
    RAISE EXCEPTION 'subscription_arrears has rows; not dropping it';
  END IF;
END $$;

DROP TABLE subscription_arrears;
