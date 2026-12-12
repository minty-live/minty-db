-- The way back from 2026-12-12_pettycash_settings_history.sql. Refuses while the table holds a
-- row: the history would be lost.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pettycash_settings_history) THEN
    RAISE EXCEPTION 'pettycash_settings_history has rows; not dropping it';
  END IF;
END $$;

DROP TABLE pettycash_settings_history;
