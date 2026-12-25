-- The way back from 2026-12-24_xero_contact_org_link.sql. The table holds only links the contacts
-- had (no contact itself), so it does not refuse while rows exist; switching back to an earlier
-- organisation then links by name again. Take minty-accounts-api's reads of it off first.

DROP TRIGGER trg_xcs_remember_link ON xero_contact_sync;
DROP FUNCTION xero_contact_sync_remember_link();
DROP TABLE xero_contact_org_link;
