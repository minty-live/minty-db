-- The way back from 2026-12-22_ui_event.sql. ui_event holds usage facts only (no money or audit
-- fact), so it does not refuse while rows exist; the admin console's usage pages go empty.

DROP TABLE ui_event;
