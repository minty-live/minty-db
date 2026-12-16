-- 2026-12-16: a DATA fix, not a schema change - the old site's publishes name nobody.
-- Run by hand on each database (Supabase only on the owner's yes):
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-16_old_site_publishers.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-16_old_site_publishers.sql --apply
--
-- The user, 2026-12-16: pettycashv2 (the old site) stamped each 'published' report_history row
-- with the Xero token's owner - whoever connected Xero - not the person who pressed Publish, so
-- Report History's "Published by" named the wrong person. Those rows' user_id is blanked;
-- minty-petty-cash-api reads a publish naming nobody as "Minty" (Published by, and the report's
-- History). Publishes on the new site keep their person.
-- The old site's rows are those created before the cutover's write freeze, 09:00 Hong Kong on
-- Monday 14 Dec 2026 (LAUNCH_CHECKLIST_2026-12-14.md, C0). On production's pettycashv3 (16 Dec) the
-- last such row is 08:14 that day and the next 00:58 on the 15th, so the line is clear.
--
-- KEPT IN STEP with Minty's scripts/schema_migration/pettycashv3_data_post_build.sql step 9, which
-- does the same on a fresh rehearsal (where every row is the old site's).
-- Re-runnable. One transaction, rolled back unless --apply. The SELECTs are the report.

-- ---- before ---------------------------------------------------------------------------------

SELECT 'published rows' AS check,
       count(*) AS rows,
       count(*) FILTER (WHERE created_at < TIMESTAMPTZ '2026-12-14 09:00+08') AS old_site,
       count(*) FILTER (WHERE created_at < TIMESTAMPTZ '2026-12-14 09:00+08' AND user_id IS NOT NULL) AS to_blank,
       count(*) FILTER (WHERE created_at >= TIMESTAMPTZ '2026-12-14 09:00+08') AS new_site_kept
  FROM report_history
 WHERE action = 'published';

SELECT 'nearest the line (HK time)' AS check,
       (max(created_at) FILTER (WHERE created_at < TIMESTAMPTZ '2026-12-14 09:00+08')
          AT TIME ZONE 'Asia/Hong_Kong')::text AS newest_blanked,
       (min(created_at) FILTER (WHERE created_at >= TIMESTAMPTZ '2026-12-14 09:00+08')
          AT TIME ZONE 'Asia/Hong_Kong')::text AS oldest_kept
  FROM report_history
 WHERE action = 'published';

-- ---- the rows -------------------------------------------------------------------------------

UPDATE report_history
   SET user_id = NULL
 WHERE action = 'published'
   AND user_id IS NOT NULL
   AND created_at < TIMESTAMPTZ '2026-12-14 09:00+08';

-- ---- after ----------------------------------------------------------------------------------

SELECT 'after' AS check,
       count(*) FILTER (WHERE created_at < TIMESTAMPTZ '2026-12-14 09:00+08' AND user_id IS NOT NULL) AS old_site_still_named,
       count(*) FILTER (WHERE created_at >= TIMESTAMPTZ '2026-12-14 09:00+08' AND user_id IS NOT NULL) AS new_site_named
  FROM report_history
 WHERE action = 'published';
