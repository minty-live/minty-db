-- 2026-12-21: the way back from 2026-12-21_business_type_required.sql. Drops
-- ck_entities_business_type_live and turns 'other' back into NULL (the old "None of these"). The
-- enum value 'other' stays (Postgres cannot drop one; nothing reads it then). One transaction,
-- rolled back unless --apply. Run it only with the services back on a minty-db before v0.37.

ALTER TABLE entities DROP CONSTRAINT ck_entities_business_type_live;

UPDATE entities SET business_type = NULL WHERE business_type = 'other';

SELECT 'ck_entities_business_type_live removed; other is NULL again' AS done;
