-- 2026-12-02 (a DATA patch, after 2026-12-02_ai_hkd_allowance.sql and once minty-shared v0.31 is
-- live in both readers; the user): each company's AI allowance is HKD 20 with its subscription - for
-- its module trial, then each billing period. No new AI trial (default_grant NULL) and no token-sized
-- period grant (cycle_tokens NULL). Grants already given (the AI trials to 27 Dec among them) are left
-- as they are (the user: the database is replaced by a restored backup).
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-02_ai_hkd_policy.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-02_ai_hkd_policy.sql --apply
--
-- Re-runnable. The SELECTs before and after are the report.

SELECT 'before' AS at, default_grant, cycle_tokens, cycle_hkd, hkd_per_usd FROM ai_policy;

UPDATE ai_policy
   SET cycle_hkd = 20, default_grant = NULL, cycle_tokens = NULL,
       updated_by = '2026-12-02_ai_hkd_policy.sql';

SELECT 'after' AS at, default_grant, cycle_tokens, cycle_hkd, hkd_per_usd FROM ai_policy;
