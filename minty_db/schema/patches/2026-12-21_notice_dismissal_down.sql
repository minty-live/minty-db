-- The way back from 2026-12-21_notice_dismissal.sql. Dropping it only makes closed pop-ups ask
-- again (no money or audit fact is lost), so it does not refuse while rows exist.

DROP TABLE notice_dismissal;
