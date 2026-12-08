-- The way back from 2026-12-08_entity_view.sql: entity_view is dropped, with every recorded visit
-- (Select Company's "Last viewed" then has nothing to sort by - run it only after an accounts-api
-- that no longer reads it). One transaction, rolled back unless --apply.
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-08_entity_view_down.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-08_entity_view_down.sql --apply

DROP TABLE entity_view;

SELECT 'entity_view dropped' AS done;
