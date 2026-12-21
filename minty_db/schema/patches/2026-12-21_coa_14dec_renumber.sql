-- 2026-12-21: a DATA fix, not a schema change - companies' accounts from the old starter chart move
-- to the accounting team's final chart (the Aggregate sheet of "Minty_Chart_of_Accounts_by_Business_
-- Type", drafted 14 Dec 2026). Run by hand on each database (Supabase only on the owner's yes;
-- pettycashv3 only with the main release):
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-21_coa_14dec_renumber.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-21_coa_14dec_renumber.sql --apply
--
-- The owner, 2026-12-21: the old chart ("Minty Account Codes 3.xlsx") is dropped and has no
-- descriptions; existing companies' accounts are renumbered by name. Only the company's ACTIVE rows
-- that Auto Fill made (account_info.source = 'template') change:
-- - a row whose type and name are in the map below takes the new code and name (by name, not by
--   code: one company has Cash Over / Short on 6901). Delivery and Transportation Expense, a direct
--   cost in the retail and general sets, becomes the expense 6903 Freight & Courier;
-- - a row with no match (Hall Expense, Packaging Materials, Subcontractor Costs, Product Inspection
--   Costs) keeps its code and name;
-- - every such row loses its description.
-- Ids do not change, so daily closing's accounts, module ticks and report lines stay linked. The
-- Bill module's copy of a Minty-only account (entity_bill_account_xero, xero_account_id = '', keyed
-- by code - onboarding's _sync_bill_row) moves with it. Rows linked to Xero are left alone: their
-- code is Xero's.
-- A company's own account on a code the chart now takes moves to the next free code (below).
-- Refused, nothing changed, if a company would still end up with one code or one name on two active
-- accounts; the error names each company, code or name. Re-runnable: a second run finds no old names. One transaction, rolled back unless
-- --apply. The SELECTs are the report.

CREATE TEMP TABLE coa_map (account_type TEXT, old_name TEXT, new_code TEXT, new_name TEXT) ON COMMIT DROP;
INSERT INTO coa_map VALUES
  ('bank',              'Petty Cash',                          '1011', 'Petty Cash'),
  ('bank',              'Bank Account',                        '1021', 'Bank Account'),
  ('current_liability', 'Amount Due to Director',              '2100', 'Amount Due to Director'),
  ('sales',             'Cash Sales',                          '4011', 'Cash Sales'),
  ('sales',             'Credit Card Sales',                   '4012', 'Credit Card Sales'),
  ('sales',             'Delivery Sales',                      '4013', 'Delivery sales'),
  ('sales',             'Online Sales',                        '4014', 'Sales - others (e.g. online sales)'),
  ('sales',             'Interest Income',                     '4021', 'Bank interest income'),
  ('sales',             'Other Income',                        '4022', 'Other income'),
  ('direct_costs',      'Cost of Good Sold',                   '5001', 'Purchase of inventories'),
  ('direct_costs',      'Cost of Sales',                       '5001', 'Purchase of inventories'),
  ('direct_costs',      'Inventory Purchases',                 '5001', 'Purchase of inventories'),
  ('direct_costs',      'Delivery and Transportation Expense', '6903', 'Freight & Courier'),
  ('expense',           'Rent',                                '6101', 'Rent'),
  ('expense',           'Utilities',                           '6104', 'Utilities'),
  ('expense',           'Wages and Salaries',                  '6201', 'Wages and Salaries'),
  ('expense',           'Employee Benefits',                   '6205', 'Employee Benefits'),
  ('expense',           'Professional Expense',                '6301', 'Professional Expense'),
  ('expense',           'Marketing & Advertising',             '6302', 'Marketing & Advertising'),
  ('expense',           'Entertainment Expense',               '6303', 'Entertainment Expense'),
  ('expense',           'Delivery platform fee',               '6304', 'Delivery platform fee'),
  ('expense',           'Office Supplies',                     '6901', 'Supplies and Consumables'),
  ('expense',           'Repairs and Maintenance',             '6902', 'Repairs and Maintenance'),
  ('expense',           'Delivery and Transportation Expense', '6903', 'Freight & Courier'),
  ('expense',           'Licenses and Permits',                '6904', 'Licenses and Permits'),
  ('expense',           'Packaging expense',                   '6905', 'Packaging expense'),
  ('expense',           'Travel expense',                      '6906', 'Travel expense'),
  ('expense',           'Insurance expense',                   '6907', 'Insurance expense'),
  ('expense',           'Stationery and Printing',             '6908', 'Stationery and Printing'),
  ('expense',           'System and Subscription Expense',     '6909', 'System and Subscription Expense'),
  ('expense',           'Cleaning Expense',                    '6910', 'Cleaning Expense'),
  ('expense',           'Telephone and Internet',              '6912', 'Telephone and Internet'),
  ('expense',           'Cash Over / Short',                   '6998', 'Cash over/shortage'),
  ('expense',           'Other Expense',                       '6999', 'Other Expense');

-- The rows that move: active, made by Auto Fill, not linked to Xero, type and name in the map.
CREATE TEMP TABLE coa_move ON COMMIT DROP AS
SELECT a.id, a.entity_id, a.code AS old_code, a.name AS old_name, a.account_type::text AS old_type,
       m.new_code, m.new_name, CASE WHEN m.new_code = '6903' THEN 'expense' ELSE a.account_type::text END AS new_type
  FROM account_info a
  JOIN coa_map m ON m.account_type = a.account_type::text AND lower(m.old_name) = lower(btrim(a.name))
 WHERE a.source = 'template' AND a.record_status = 'active'
   AND coalesce(a.xero_account_id, '') = '' AND a.active_xero_link IS NULL
   AND (a.code IS DISTINCT FROM m.new_code OR a.name IS DISTINCT FROM m.new_name
        OR a.account_type::text IS DISTINCT FROM CASE WHEN m.new_code = '6903' THEN 'expense' ELSE a.account_type::text END);

-- A company's own account (source 'user', not linked to Xero) on a code the chart now takes moves
-- out of the way (the owner, 2026-12-21: Olive & Vine's 6901 Meal expense and 6902 Salaries - Part
-- time become 6913 and 6914): to the next free code of its type, one past the company's highest
-- code of that type after the move, catch-alls (ending 998/999) left out - minty_shared's next_code.
CREATE TEMP TABLE coa_bump (id UUID, entity_id UUID, old_code TEXT, new_code TEXT) ON COMMIT DROP;
DO $$
DECLARE r RECORD; n INT;
BEGIN
  FOR r IN
    SELECT a.id, a.entity_id, a.code, a.account_type
      FROM account_info a
     WHERE a.record_status = 'active' AND a.source = 'user'
       AND coalesce(a.xero_account_id, '') = '' AND a.active_xero_link IS NULL
       AND a.id NOT IN (SELECT id FROM coa_move)
       AND EXISTS (SELECT 1 FROM coa_move mv WHERE mv.entity_id = a.entity_id AND mv.new_code = a.code)
     ORDER BY a.entity_id, a.code
  LOOP
    SELECT coalesce(max(f.code::int), 0) + 1 INTO n
      FROM (SELECT coalesce(b.new_code, mv.new_code, a.code) AS code,
                   coalesce(mv.new_type, a.account_type::text) AS kind
              FROM account_info a
              LEFT JOIN coa_move mv ON mv.id = a.id
              LEFT JOIN coa_bump b ON b.id = a.id
             WHERE a.entity_id = r.entity_id AND a.record_status = 'active') f
     WHERE f.kind = r.account_type::text AND f.code ~ '^[0-9]+$' AND f.code::int % 1000 < 998;
    WHILE EXISTS (SELECT 1 FROM account_info a
                    LEFT JOIN coa_move mv ON mv.id = a.id
                    LEFT JOIN coa_bump b ON b.id = a.id
                   WHERE a.entity_id = r.entity_id AND a.record_status = 'active'
                     AND coalesce(b.new_code, mv.new_code, a.code) = n::text) LOOP
      n := n + 1;
    END LOOP;
    INSERT INTO coa_bump VALUES (r.id, r.entity_id, r.code, n::text);
  END LOOP;
END $$;

-- Every active account as it would stand after the move.
CREATE TEMP TABLE coa_after ON COMMIT DROP AS
SELECT a.entity_id, a.id, coalesce(b.new_code, mv.new_code, a.code) AS code, coalesce(mv.new_name, a.name) AS name
  FROM account_info a LEFT JOIN coa_move mv ON mv.id = a.id LEFT JOIN coa_bump b ON b.id = a.id
 WHERE a.record_status = 'active';

-- ---- the report ------------------------------------------------------------------------------

SELECT 'rows to move' AS check, count(*) AS rows, count(DISTINCT entity_id) AS companies FROM coa_move;

SELECT 'move' AS check, e.name AS company, mv.old_code, mv.old_name, mv.new_code, mv.new_name
  FROM coa_move mv JOIN entities e ON e.id = mv.entity_id
 ORDER BY e.name, mv.new_code;

SELECT 'own account out of the way' AS check, e.name AS company, a.code AS old_code, a.name, b.new_code
  FROM coa_bump b JOIN account_info a ON a.id = b.id JOIN entities e ON e.id = b.entity_id
 ORDER BY e.name, b.new_code;

SELECT 'kept (no match)' AS check, e.name AS company, a.code, a.name
  FROM account_info a JOIN entities e ON e.id = a.entity_id
 WHERE a.source = 'template' AND a.record_status = 'active'
   AND coalesce(a.xero_account_id, '') = '' AND a.active_xero_link IS NULL
   AND NOT EXISTS (SELECT 1 FROM coa_map m WHERE m.account_type = a.account_type::text
                                             AND lower(m.old_name) = lower(btrim(a.name)))
 ORDER BY e.name, a.code;

DO $$
DECLARE clashes TEXT;
BEGIN
  SELECT string_agg(format('%s: %s %s on %s accounts', e.name, c.what, c.value, c.n), '; ' ORDER BY e.name, c.value)
    INTO clashes
    FROM (SELECT x.entity_id, 'code' AS what, x.code AS value, count(*) AS n
            FROM coa_after x WHERE x.code IS NOT NULL AND x.entity_id IN (SELECT entity_id FROM coa_move)
           GROUP BY x.entity_id, x.code HAVING count(*) > 1
          UNION ALL
          SELECT x.entity_id, 'name', lower(x.name), count(*)
            FROM coa_after x WHERE x.entity_id IN (SELECT entity_id FROM coa_move)
           GROUP BY x.entity_id, lower(x.name) HAVING count(*) > 1) c
    JOIN entities e ON e.id = c.entity_id;
  IF clashes IS NOT NULL THEN
    RAISE EXCEPTION 'coa_14dec_renumber: a company would hold one code or name on two active accounts, nothing changed: %', clashes;
  END IF;
END $$;

-- ---- the change ------------------------------------------------------------------------------

-- The company's own accounts first, so the codes they leave are free (the Bill copy, then the row).
UPDATE entity_bill_account_xero x
   SET account_code = b.new_code
  FROM coa_bump b
 WHERE x.entity_id = b.entity_id AND x.account_code = b.old_code AND coalesce(x.xero_account_id, '') = '';

UPDATE account_info a SET code = b.new_code FROM coa_bump b WHERE a.id = b.id;

-- The Bill module's copy, matched by the old code as onboarding matches it.
UPDATE entity_bill_account_xero b
   SET account_code = mv.new_code, account_name = mv.new_name,
       account_type = CASE WHEN mv.new_type <> mv.old_type THEN 'EXPENSE' ELSE b.account_type END
  FROM coa_move mv
 WHERE b.entity_id = mv.entity_id AND b.account_code = mv.old_code AND coalesce(b.xero_account_id, '') = '';

-- account_info.type is Xero's spelling and its trigger derives account_type from it: both move.
UPDATE account_info a
   SET code = mv.new_code, name = mv.new_name,
       type = CASE WHEN mv.new_type <> mv.old_type THEN 'EXPENSE' ELSE a.type END,
       account_type = mv.new_type::account_type
  FROM coa_move mv
 WHERE a.id = mv.id;

UPDATE account_info SET description = NULL
 WHERE source = 'template' AND record_status = 'active' AND description IS NOT NULL
   AND coalesce(xero_account_id, '') = '' AND active_xero_link IS NULL;

-- ---- after -----------------------------------------------------------------------------------

SELECT 'after: template rows still on an old name' AS check, count(*) AS rows
  FROM account_info a JOIN coa_map m ON m.account_type = a.account_type::text AND lower(m.old_name) = lower(btrim(a.name))
 WHERE a.source = 'template' AND a.record_status = 'active'
   AND (a.code IS DISTINCT FROM m.new_code OR a.name IS DISTINCT FROM m.new_name)
   AND coalesce(a.xero_account_id, '') = '' AND a.active_xero_link IS NULL;

SELECT 'after: template rows with a description' AS check, count(*) AS rows
  FROM account_info
 WHERE source = 'template' AND record_status = 'active' AND description IS NOT NULL
   AND coalesce(xero_account_id, '') = '' AND active_xero_link IS NULL;
