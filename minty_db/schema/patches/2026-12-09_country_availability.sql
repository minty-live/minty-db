-- 2026-12-09: a DATA fix, not a schema change - where Minty operates, and which countries lead.
-- Run by hand on each database (Supabase only on the owner's yes):
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-09_country_availability.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-09_country_availability.sql --apply
--
-- The user, 2026-12-09: Minty is not offered where GDPR or a GDPR-like law applies - the EU's 27,
-- the rest of the EEA (IS, LI, NO), the EU territories with their own codes (GF, GP, MQ, RE, YT,
-- MF, AX), the UK and its dependencies (GB, GI, JE, GG, IM) and Switzerland: 43 countries. Their
-- country_info rows are switched OFF (never deleted). is_active means "Minty operates there": the
-- onboarding and Settings country lists and the billing-address list show active rows only, and
-- the APIs refuse an inactive country, and a card issued in one.
-- The country lists open on HK, SG, KR, AU, US (display_order 1-5), then the rest A-Z (999).
--
-- KEPT IN STEP with Minty's docs/schema/generators/gen.py UNAVAILABLE_COUNTRIES /
-- SUGGESTED_COUNTRIES (the rehearsal's 03 applies the same rule) and
-- scripts/schema_migration/pettycashv3_data_post_build.sql step 5 - change the three together.
-- Re-runnable. One transaction, rolled back unless --apply. The SELECTs are the report.

-- ---- before ---------------------------------------------------------------------------------

SELECT 'countries before' AS check, count(*) AS rows, count(*) FILTER (WHERE is_active) AS active
  FROM country_info;

SELECT 'listed codes missing from country_info' AS check, v.code
  FROM (VALUES ('AT'), ('BE'), ('BG'), ('HR'), ('CY'), ('CZ'), ('DK'), ('EE'), ('FI'), ('FR'),
               ('DE'), ('GR'), ('HU'), ('IE'), ('IT'), ('LV'), ('LT'), ('LU'), ('MT'), ('NL'),
               ('PL'), ('PT'), ('RO'), ('SK'), ('SI'), ('ES'), ('SE'), ('IS'), ('LI'), ('NO'),
               ('GF'), ('GP'), ('MQ'), ('RE'), ('YT'), ('MF'), ('AX'), ('GB'), ('GI'), ('JE'),
               ('GG'), ('IM'), ('CH'), ('HK'), ('SG'), ('KR'), ('AU'), ('US')) AS v(code)
 WHERE NOT EXISTS (SELECT 1 FROM country_info c WHERE c.country_code = v.code);

-- ---- the rows -------------------------------------------------------------------------------

UPDATE country_info
   SET is_active = (country_code NOT IN (
         'AT', 'BE', 'BG', 'HR', 'CY', 'CZ', 'DK', 'EE', 'FI', 'FR', 'DE', 'GR', 'HU', 'IE',
         'IT', 'LV', 'LT', 'LU', 'MT', 'NL', 'PL', 'PT', 'RO', 'SK', 'SI', 'ES', 'SE',
         'IS', 'LI', 'NO', 'GF', 'GP', 'MQ', 'RE', 'YT', 'MF', 'AX',
         'GB', 'GI', 'JE', 'GG', 'IM', 'CH'))
 WHERE is_active IS DISTINCT FROM (country_code NOT IN (
         'AT', 'BE', 'BG', 'HR', 'CY', 'CZ', 'DK', 'EE', 'FI', 'FR', 'DE', 'GR', 'HU', 'IE',
         'IT', 'LV', 'LT', 'LU', 'MT', 'NL', 'PL', 'PT', 'RO', 'SK', 'SI', 'ES', 'SE',
         'IS', 'LI', 'NO', 'GF', 'GP', 'MQ', 'RE', 'YT', 'MF', 'AX',
         'GB', 'GI', 'JE', 'GG', 'IM', 'CH'));

UPDATE country_info
   SET display_order = CASE country_code
         WHEN 'HK' THEN 1 WHEN 'SG' THEN 2 WHEN 'KR' THEN 3 WHEN 'AU' THEN 4 WHEN 'US' THEN 5
         ELSE 999 END
 WHERE display_order IS DISTINCT FROM CASE country_code
         WHEN 'HK' THEN 1 WHEN 'SG' THEN 2 WHEN 'KR' THEN 3 WHEN 'AU' THEN 4 WHEN 'US' THEN 5
         ELSE 999 END;

-- ---- after ----------------------------------------------------------------------------------

SELECT 'countries after' AS check, count(*) AS rows, count(*) FILTER (WHERE is_active) AS active,
       count(*) FILTER (WHERE NOT is_active) AS off
  FROM country_info;

SELECT 'the list opens on' AS check, country_code, display_order
  FROM country_info WHERE is_active ORDER BY display_order, country_name_en LIMIT 6;

SELECT 'entities in a country now off (they keep it)' AS check, e.country_code, e.status, count(*) AS entities
  FROM entities e JOIN country_info c ON c.country_code = e.country_code
 WHERE NOT c.is_active
 GROUP BY e.country_code, e.status ORDER BY e.country_code;
