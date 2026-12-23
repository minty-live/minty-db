-- ===========================================================================
-- pettycashv3 :: the seed data - reference lists, starter chart, subscription catalogue   (HAND-MAINTAINED)
--
--     psql "$URL" -v ON_ERROR_STOP=1 -f minty_db/schema/seed_catalogue.sql
--
-- WHY THIS FILE EXISTS. A database built from 01_schema_rebased.sql has no `billing_plan` and
-- no `billing_policy` rows, so no subscription journey can run against it: a trial start has no
-- plan to start and no window to take its dates from. Until 2026-10-07 those two tables only
-- ever arrived by MIGRATING a legacy database - 02_data_foundation_rebased.sql reads them out of
-- `pettycashv2` in the same database, which an empty one does not have - and nothing in any repo
-- created them (`manage.py plans list` is read-only and says so: "the catalog is edited by hand
-- in SQL"). The catalogue therefore lived in the databases it had been typed into, and nowhere in
-- version control. This file is the catalogue, in git. It is what makes a cold start usable:
-- without it, `stack-e2e.yml` fails its catalogue check and the subscription journeys cannot run.
--
-- THE VALUES are the ones both `pettycashv3_data` and `pettycashv3_supabase` carry, read
-- 2026-10-07; the two agree on every column. The row IDs are deliberately NOT reproduced: they
-- differ per database by design, and `code` is the natural key the application looks a plan up by
-- (see `billing/services/store.py`), so the ids are minted by the column default here.
--
-- IDEMPOTENT. Re-running changes nothing. It also never UPDATEs an existing row, so a price
-- edited in a database is never silently reverted by a later run - which is the other half of the
-- rule below.
--
-- CHANGING A PRICE OR A WINDOW is a business decision, not a migration: change the row in the
-- database AND this file in the same change, or the two drift and this file stops being the
-- record. The windows in particular are deliberate (the dunning ladder stops at 13 on purpose).
--
-- EVERYTHING A COLD START NEEDS (the user, 2026-12-23: one file, one place). Since 2026-12-23 this
-- file also holds the reference lists, copied from production's rows that day: 168 currencies (4
-- active), 249 countries (206 offered), 37 cash denominations (HKD, USD, SGD, KRW), the 6 roles,
-- the 2 modules, Minty's 14 sales methods and the 14 Dec starter chart (242 rows). A cold start is
-- one step:
--
--     python -m minty_db migrate        # on an EMPTY database: builds the schema, runs every
--                                       # migration; 0003_seed_catalogue runs THIS file
--
-- It also runs by hand (the psql line above), for a database whose migrations are already done.
-- Pinned by tests/test_cold_start.py. The ids of the reference rows are production's, so a cold
-- start matches production row for row; foreign keys go by natural key (a currency by its code),
-- so a database whose ids differ still takes this file. Users, companies and everything else
-- start empty; the first super admin is a sign-up made superadmin by hand.
-- ===========================================================================

BEGIN;

-- --------------------------------------------------------------------------
-- Currencies (ISO 4217). Only the active ones can be a company's currency (HKD, KRW, SGD, USD).
-- First: countries, cash denominations and billing plans point at them. Before 2026-12-23 this
-- file added HKD alone; ON CONFLICT keeps whatever row a database already has.
-- --------------------------------------------------------------------------
INSERT INTO pettycashv3.currency_info (id, currency_code, currency_name, symbol, decimal_places, is_active)
VALUES
  ('f68a2fcb-854b-46ed-9d86-4b781dad4ae6', 'AED', 'United Arab Emirates Dirham', '', 2, FALSE),
  ('860c5832-7a5a-45c5-8aec-20b026891fb3', 'AFN', 'Afghan Afghani', '', 2, FALSE),
  ('260016c0-0444-4612-b988-b3258237123d', 'ALL', 'Albanian Lek', '', 2, FALSE),
  ('57f4ba67-3844-48ed-b281-4eb9a4febd1d', 'AMD', 'Armenian Dram', '', 2, FALSE),
  ('eb3c1760-e7c3-4825-b87f-e0eefbac031f', 'ANG', 'Netherlands Antillean Guilder', '', 2, FALSE),
  ('7e934039-6ee8-4437-b352-4d46dad275e4', 'AOA', 'Angolan Kwanza', '', 2, FALSE),
  ('fe7688fc-bf0c-4a52-b98d-ef5406aea7d5', 'ARS', 'Argentine Peso', '', 2, FALSE),
  ('5e5e02f6-a95a-4025-a19e-a42883cff748', 'AUD', 'Australian Dollar', '', 2, FALSE),
  ('5526c175-52ab-4909-a3ff-4d215d105c4a', 'AWG', 'Aruban Guilder', '', 2, FALSE),
  ('b852b624-1e53-4325-8895-d91c7c83234a', 'AZN', 'Azerbaijani Manat', '', 2, FALSE),
  ('e5318090-9429-40f3-beb0-c725afe86d3e', 'BAM', 'Bosnia and Herzegovina Convertible Mark', '', 2, FALSE),
  ('603cf678-bf6e-48ca-b2ea-0cb638dabb2c', 'BBD', 'Barbadian Dollar', '', 2, FALSE),
  ('b9df4ef4-add7-446b-b584-0daa9b14c13c', 'BDT', 'Bangladeshi Taka', '', 2, FALSE),
  ('fe137ace-11b3-4ce5-8819-c55c2ac03fdf', 'BGN', 'Bulgarian Lev', '', 2, FALSE),
  ('36f93f35-365d-4ca4-8e0f-18b15566c0c6', 'BHD', 'Bahraini Dinar', '', 2, FALSE),
  ('4bc09798-6e3f-4f2f-8418-1620568c2247', 'BIF', 'Burundian Franc', '', 2, FALSE),
  ('92e22b3e-2586-4c6e-bcb5-e8723359e730', 'BMD', 'Bermudian Dollar', '', 2, FALSE),
  ('441fcb76-35b0-4bec-861f-6332e0e18bfa', 'BND', 'Brunei Dollar', '', 2, FALSE),
  ('ba45979b-911c-4b45-90de-8aa23505f010', 'BOB', 'Bolivian Boliviano', '', 2, FALSE),
  ('59f29839-0274-42b6-9128-828541aae695', 'BRL', 'Brazilian Real', '', 2, FALSE),
  ('f70fc3cb-aaac-4ff1-81e3-c50a1fce2ac6', 'BSD', 'Bahamian Dollar', '', 2, FALSE),
  ('38c1eb30-3722-4ba6-85ba-4bcdfcde7230', 'BTN', 'Bhutanese Ngultrum', '', 2, FALSE),
  ('54652275-f4ea-4771-95ea-0ecb5a99f01c', 'BWP', 'Botswana Pula', '', 2, FALSE),
  ('b71d9090-024b-43e2-8966-d73ec0cd7177', 'BYN', 'Belarusian Ruble', '', 2, FALSE),
  ('3dc66eea-9611-4280-85cf-35796faec0ea', 'BYR', 'Belarusian Ruble (expiring)', '', 2, FALSE),
  ('f7b9a8e1-0eb1-401c-912a-052273a240d9', 'BZD', 'Belize Dollar', '', 2, FALSE),
  ('6128ecf0-4ebc-439d-9586-3b99995712a1', 'CAD', 'Canadian Dollar', '', 2, FALSE),
  ('71478318-8ab2-45f7-9025-4064af117f0b', 'CDF', 'Congolese Franc', '', 2, FALSE),
  ('23f57393-010f-4642-8754-04c28eb97566', 'CHF', 'Swiss Franc', '', 2, FALSE),
  ('2faa97c7-fc0a-45b0-9956-f29709d911b5', 'CLF', 'Unidad de Fomento', '', 2, FALSE),
  ('33930999-33f7-49d0-aaf0-856afc3d0f0f', 'CLP', 'Chilean Peso', '', 2, FALSE),
  ('ba4f2cef-f692-4172-8551-996ce878deb4', 'CNY', 'Chinese Yuan', '', 2, FALSE),
  ('30705b73-7de6-48c1-b6ad-9968e00b3453', 'COP', 'Colombian Peso', '', 2, FALSE),
  ('441b7b09-1265-4d67-bfc9-39bec67415e4', 'CRC', 'Costa Rican Colón', '', 2, FALSE),
  ('d3f40d28-1610-4d55-8f43-25f7c1e27a36', 'CUC', 'Cuban Convertible Peso (expiring)', '', 2, FALSE),
  ('9b846489-e0a4-48db-b8f0-7052a75c376f', 'CUP', 'Cuban Peso', '', 2, FALSE),
  ('bf451808-8fde-448a-8626-c6053a5c5d9f', 'CVE', 'Cape Verdean Escudo', '', 2, FALSE),
  ('e21d2934-23e1-43a1-87f4-d717a3518c53', 'CZK', 'Czech Koruna', '', 2, FALSE),
  ('20503035-e86d-4eb6-914e-f922d70f75a1', 'DJF', 'Djiboutian Franc', '', 2, FALSE),
  ('58a64d08-00b7-4d1b-9d0b-c4b4b2dac7b1', 'DKK', 'Danish Krone', '', 2, FALSE),
  ('ce7e0391-dd92-4ce7-b53b-e365bca6f3aa', 'DOP', 'Dominican Peso', '', 2, FALSE),
  ('0348813e-e7b1-48c0-a3ed-2a58239ed31c', 'DZD', 'Algerian Dinar', '', 2, FALSE),
  ('10d20b4c-78e8-4301-981f-49012fcaea3f', 'EEK', 'Estonian Kroon (expiring)', '', 2, FALSE),
  ('5374c495-15cf-498c-923a-6390e1cb64f3', 'EGP', 'Egyptian Pound', '', 2, FALSE),
  ('48d0bed9-d352-4b61-a742-31d610dc9710', 'ERN', 'Eritrean Nakfa', '', 2, FALSE),
  ('6dfbed2c-6363-41b5-b156-2f23b2ffe99c', 'ETB', 'Ethiopian Birr', '', 2, FALSE),
  ('b0e4cbbc-00d9-4e55-8629-ac2dec79b387', 'EUR', 'Euro', '', 2, FALSE),
  ('87fc179a-b05c-485c-8ebb-23b01d3ad74a', 'FJD', 'Fijian Dollar', '', 2, FALSE),
  ('40613d62-fcf0-43ac-bd2a-451f7d6ec1eb', 'FKP', 'Falkland Island Pound', '', 2, FALSE),
  ('dd1600d9-4cd0-4c8f-944d-545f3e040ba3', 'GBP', 'British Pound', '', 2, FALSE),
  ('1433dfa4-fc4a-41de-912b-dfc266104957', 'GEL', 'Georgian Lari', '', 2, FALSE),
  ('4064602a-c7d5-45a0-94d7-54343ab8154a', 'GHS', 'Ghanaian Cedi', '', 2, FALSE),
  ('043f641c-ac3f-4d75-bcfa-6b71e4a2d75f', 'GIP', 'Gibraltar Pound', '', 2, FALSE),
  ('58d08ee3-0665-485e-9201-54f74daaf952', 'GMD', 'Gambian Dalasi', '', 2, FALSE),
  ('1247444b-8342-44b2-82ed-bc2ceaefeffe', 'GNF', 'Guinean Franc', '', 2, FALSE),
  ('3240f263-3935-4fba-a47a-22e4fe71320b', 'GTQ', 'Guatemalan Quetzal', '', 2, FALSE),
  ('2035f954-6a98-46ef-bb3a-3e888b663429', 'GYD', 'Guyanese Dollar', '', 2, FALSE),
  ('3cce6a04-a0fb-4128-b12c-6743776b81b1', 'HKD', 'Hong Kong Dollar', '', 2, TRUE),
  ('b9a05836-6ecc-4688-b84a-5ea59383a5be', 'HNL', 'Honduran Lempira', '', 2, FALSE),
  ('c408fa03-963e-43fd-8d17-963254aa98f5', 'HRK', 'Croatian Kuna', '', 2, FALSE),
  ('f60ac304-3398-49f7-bd63-670c440dc6f6', 'HTG', 'Haitian Gourde', '', 2, FALSE),
  ('84286b21-7861-4590-a08f-04aa5f404e5e', 'HUF', 'Hungarian Forint', '', 2, FALSE),
  ('d472cd15-75e8-4fb8-8ef9-8a6887cdd49c', 'IDR', 'Indonesian Rupiah', '', 2, FALSE),
  ('31906231-2662-442e-89f4-4b0dae937171', 'ILS', 'Israeli New Sheqel', '', 2, FALSE),
  ('c2ab63e6-e15a-44d4-b250-b45f23fee91b', 'INR', 'Indian Rupee', '', 2, FALSE),
  ('6750fcd9-47de-4d34-8d5a-f57f692da36a', 'IQD', 'Iraqi Dinar', '', 2, FALSE),
  ('c5f74d63-4ceb-455d-a437-719fe0ec151c', 'IRR', 'Iranian Rial', '', 2, FALSE),
  ('bbac8694-07df-491d-8384-732c65f6da95', 'ISK', 'Icelandic Króna', '', 2, FALSE),
  ('4a1af29e-6ebc-4b7e-b80f-ece984c8d245', 'JMD', 'Jamaican Dollar', '', 2, FALSE),
  ('918bbb50-5ba7-4fe0-8113-2608d25e2bd5', 'JOD', 'Jordanian Dinar', '', 2, FALSE),
  ('8312fbde-d521-49b8-a6d8-ccee13049ca4', 'JPY', 'Japanese Yen', '', 2, FALSE),
  ('5d06bcbd-49de-442e-8b38-451df6ec561a', 'KES', 'Kenyan Shilling', '', 2, FALSE),
  ('1f8fca2a-f9af-469e-9f58-170986fba905', 'KGS', 'Kyrgyzstani Som', '', 2, FALSE),
  ('3a3d9f97-9361-4aed-a8a0-e5d71f5c01da', 'KHR', 'Cambodian Riel', '', 2, FALSE),
  ('b5891a9b-0eed-495f-89b4-f76b982de9a2', 'KMF', 'Comorian Franc', '', 2, FALSE),
  ('09fc0b0a-3bfe-4cf2-934a-ef44163526ac', 'KPW', 'North Korean Won', '', 2, FALSE),
  ('94a53d8a-94b0-4e24-bf1e-77a5c2f6339e', 'KRW', 'South Korean Won', '', 2, TRUE),
  ('2cad82b0-4024-4aad-9793-fddc37b94761', 'KWD', 'Kuwaiti Dinar', '', 2, FALSE),
  ('b2270de1-4afe-4515-9e78-e6b6680995ac', 'KYD', 'Cayman Islands Dollar', '', 2, FALSE),
  ('78224729-f3ce-458f-9180-3e03ea3e859f', 'KZT', 'Kazakhstani Tenge', '', 2, FALSE),
  ('7e0e9545-f4a3-41a6-9202-9108dcb8dc83', 'LAK', 'Lao Kip', '', 2, FALSE),
  ('73436771-f7d8-4381-ba8e-19cf13d25cc5', 'LBP', 'Lebanese Pound', '', 2, FALSE),
  ('1dbadef3-7907-448d-828c-27c7a6f6bf0a', 'LKR', 'Sri Lankan Rupee', '', 2, FALSE),
  ('4ff046b9-d200-4be0-bf78-cc8218958e9c', 'LRD', 'Liberian Dollar', '', 2, FALSE),
  ('2d57d254-50d2-4e69-b524-a785dd923187', 'LSL', 'Lesotho Loti', '', 2, FALSE),
  ('e749d1c5-9b1e-4347-aad3-2307a9fc6746', 'LTL', 'Lithuanian Litas (expiring)', '', 2, FALSE),
  ('1cd9d6e1-c566-4343-9cb4-065328618186', 'LVL', 'Latvian Lats (expiring)', '', 2, FALSE),
  ('1e6a67de-c4b8-4b0b-9ad5-e905ef9a2a8e', 'LYD', 'Libyan Dinar', '', 2, FALSE),
  ('07068536-db9d-42eb-a3af-7274a1bb704e', 'MAD', 'Moroccan Dirham', '', 2, FALSE),
  ('aa75471d-c746-4981-aa10-25f9bb64b31b', 'MDL', 'Moldovan Leu', '', 2, FALSE),
  ('6ad4a644-b5d6-4339-8c24-72fc3425f48d', 'MGA', 'Malagasy Ariary', '', 2, FALSE),
  ('0c4ab8f3-173f-4281-b201-b6383daa33ae', 'MKD', 'Macedonian Denar', '', 2, FALSE),
  ('0d530af2-c8e9-42a5-b667-d8762f2bcdb0', 'MMK', 'Myanmar Kyat', '', 2, FALSE),
  ('e9207726-26f8-4df1-8193-38f61e28f0d1', 'MNT', 'Mongolian Tugrik', '', 2, FALSE),
  ('62ec8cb5-1ee4-43da-880e-ad756cb53fe1', 'MOP', 'Macanese Pataca', '', 2, FALSE),
  ('1aa0d643-525f-4e1c-926a-e2d06cea0695', 'MRO', 'Mauritanian Ouguiya (expiring)', '', 2, FALSE),
  ('11aaa9f6-c66e-4cd3-acd1-eb9bf8930e54', 'MRU', 'Mauritanian Ouguiya', '', 2, FALSE),
  ('b28b4c4d-25fa-40b2-b59d-4af7006a5326', 'MUR', 'Mauritian Rupee', '', 2, FALSE),
  ('71ff9192-5287-4dff-aaf1-2d4fcfcbc85e', 'MVR', 'Maldivian Rufiyaa', '', 2, FALSE),
  ('89397e25-f8d9-4548-a6d3-77ca13e42316', 'MWK', 'Malawian Kwacha', '', 2, FALSE),
  ('ee764919-2ba0-44db-877f-f221d76bb478', 'MXN', 'Mexican Peso', '', 2, FALSE),
  ('373fa6bc-70ae-4374-90bf-745ecd7397ac', 'MXV', 'Mexican Unidad de Inversion (UDI)', '', 2, FALSE),
  ('c5b2a009-46ad-4abe-b8c7-02687f8bc55c', 'MYR', 'Malaysian Ringgit', '', 2, FALSE),
  ('22a75758-0427-4b43-ac12-1e458f1f2aa8', 'MZN', 'Mozambican Metical', '', 2, FALSE),
  ('8eaa5841-4fdc-4932-a997-37da765fda9c', 'NAD', 'Namibian Dollar', '', 2, FALSE),
  ('cdddadd9-5ada-4521-b361-d8555b1ca840', 'NGN', 'Nigerian Naira', '', 2, FALSE),
  ('2e381eb8-99e5-4a4c-ae6c-8a98706e65b1', 'NIO', 'Nicaraguan Córdoba', '', 2, FALSE),
  ('39e6e9d0-123e-4fa8-9504-f69896f0ad47', 'NOK', 'Norwegian Krone', '', 2, FALSE),
  ('1c6df1c2-612c-4fce-a25e-71818ef877a0', 'NPR', 'Nepalese Rupee', '', 2, FALSE),
  ('a8c622f2-742c-4722-ba7c-6f280402428b', 'NZD', 'New Zealand Dollar', '', 2, FALSE),
  ('e581a395-27be-4d8f-bd77-85d20e85f31b', 'OMR', 'Omani Rial', '', 2, FALSE),
  ('a657a45a-2ca0-4ca8-9e25-aba9a830c93a', 'PAB', 'Panamanian Balboa', '', 2, FALSE),
  ('bcf7dead-aae6-4a93-bbf7-bae98fb16fb4', 'PEN', 'Peru Sol', '', 2, FALSE),
  ('a7c8ec53-519a-4e83-822f-7c820177d0f3', 'PGK', 'Papua New Guinean Kina', '', 2, FALSE),
  ('ef09dbd3-9c88-435b-bc48-ab462eaa791f', 'PHP', 'Philippine Peso', '', 2, FALSE),
  ('2e3d46cb-589d-42d8-b00c-158869f57629', 'PKR', 'Pakistani Rupee', '', 2, FALSE),
  ('96b39bc5-de20-4cd1-9889-f58d4747e949', 'PLN', 'Polish Zloty', '', 2, FALSE),
  ('91ca6fb8-c7a4-415d-affc-7bbc47a68d72', 'PYG', 'Paraguayan Guaraní', '', 2, FALSE),
  ('a846bd17-bd48-4f5d-b25b-380aa093d606', 'QAR', 'Qatari Riyal', '', 2, FALSE),
  ('35980edf-2a44-48dc-bd19-8c8998cf9768', 'RON', 'Romanian Leu', '', 2, FALSE),
  ('da689b25-e41a-49cb-8eb1-b5c9f24bd703', 'RSD', 'Serbian Dinar', '', 2, FALSE),
  ('2b92e758-4f18-40ff-9e6a-38eb4bedb61a', 'RUB', 'Russian Ruble', '', 2, FALSE),
  ('779ced6f-ddf2-44e8-9edc-c65cec48a344', 'RWF', 'Rwandan Franc', '', 2, FALSE),
  ('0e544330-a7df-4a28-bb48-28e75e144878', 'SAR', 'Saudi Riyal', '', 2, FALSE),
  ('0153e315-1ddd-462f-b1bd-8515674f5f0c', 'SBD', 'Solomon Islands Dollar', '', 2, FALSE),
  ('1aecaa35-6015-4620-8868-87a2d77209a3', 'SCR', 'Seychellois Rupee', '', 2, FALSE),
  ('0ca538a2-1638-43f4-88d2-7a865a2e4c3e', 'SDG', 'Sudanese Pound', '', 2, FALSE),
  ('b5c8c531-9edc-4bd4-a371-3af4ddb6df92', 'SEK', 'Swedish Krona', '', 2, FALSE),
  ('336dbc04-35e2-4362-a847-e95a2194b3da', 'SGD', 'Singapore Dollar', '', 2, TRUE),
  ('4354c569-4833-4c18-bc04-bd751a1fcbb1', 'SHP', 'Saint Helenian Pound', '', 2, FALSE),
  ('f80ae471-3013-4e3e-a58f-3452b156dab2', 'SKK', 'Slovak Koruna', '', 2, FALSE),
  ('3c095518-5d36-4592-a08d-31c29acdef28', 'SLE', 'Sierra Leonean Leone', '', 2, FALSE),
  ('6551f62b-c094-4f68-ad9d-3bab9a0ff948', 'SLL', 'Sierra Leonean Leone (expiring)', '', 2, FALSE),
  ('dd23d7e8-cdbb-4bd4-b70e-9716d0a6efc2', 'SOS', 'Somali Shilling', '', 2, FALSE),
  ('4ac30bdb-1e4b-4673-942b-0fa042719b76', 'SRD', 'Surinamese Dollar', '', 2, FALSE),
  ('ec27d525-64bd-4461-a233-60bc7dab2487', 'STD', 'São Tomé and Príncipe Dobra (expiring)', '', 2, FALSE),
  ('07ff369e-a40d-4b12-8893-94acc6b3413a', 'STN', 'São Tomé and Príncipe Dobra', '', 2, FALSE),
  ('073425d6-4c14-4dae-841e-8456335dacbc', 'SVC', 'Salvadoran Colón', '', 2, FALSE),
  ('3d7e431c-3a59-42ea-8378-970cd40342cd', 'SYP', 'Syrian Pound', '', 2, FALSE),
  ('89a1af61-9b35-4752-9e8f-dd2d1dc50d8c', 'SZL', 'Swazi Lilangeni', '', 2, FALSE),
  ('f1387ba3-2579-4d9f-acc2-c4d1ac3e2170', 'THB', 'Thai Baht', '', 2, FALSE),
  ('d6f4026e-6610-4495-aa52-4cc25a1ad449', 'TJS', 'Tajikistani Somoni', '', 2, FALSE),
  ('84a805ea-5560-4ff7-815b-a49e00cd0565', 'TMT', 'Turkmenistani Manat', '', 2, FALSE),
  ('058b4902-5563-4308-a6d5-7a5b47e2ff8d', 'TND', 'Tunisian Dinar', '', 2, FALSE),
  ('4e491106-62cf-4b83-a23d-3aa75add51d8', 'TOP', 'Tongan Pa''anga', '', 2, FALSE),
  ('469befe4-72bf-43cc-bfc6-220b39a9f2ab', 'TRY', 'Turkish Lira', '', 2, FALSE),
  ('a5f4a880-f501-4ba1-ba12-43b76d4c9332', 'TTD', 'Trinidad and Tobago Dollar', '', 2, FALSE),
  ('8e33994c-59bf-41d2-9d5f-f99fe9bf66b5', 'TWD', 'Taiwanese New Dollar', '', 2, FALSE),
  ('a47fc067-e5da-42df-8000-bab05c406736', 'TZS', 'Tanzanian Shilling', '', 2, FALSE),
  ('545a29bc-bc72-4335-903d-01c7a84023fe', 'UAH', 'Ukrainian Hryvnia', '', 2, FALSE),
  ('f89a98d8-a4ae-45bb-b038-3021be3ecd2a', 'UGX', 'Ugandan Shilling', '', 2, FALSE),
  ('1d924321-31b7-4ad2-8e0e-6b4d18e446bc', 'USD', 'United States Dollar', '', 2, TRUE),
  ('06b3abf9-ec08-4797-bf7c-b2d51028dc4b', 'UYU', 'Uruguayan Peso', '', 2, FALSE),
  ('d012af74-f81b-45c4-a149-71702f76d42a', 'UZS', 'Uzbekistani Som', '', 2, FALSE),
  ('7336c6ed-4b9c-47cf-b850-2d00f5597a9a', 'VEF', 'Venezuelan Bolívar Fuerte (expiring)', '', 2, FALSE),
  ('6e7aeb76-4d81-4b23-95ad-76db56f62b4e', 'VES', 'Venezuelan Bolívar Soberano', '', 2, FALSE),
  ('ab5075fe-e500-44fa-903b-8db839766dd7', 'VND', 'Vietnamese Dong', '', 2, FALSE),
  ('2ce07dfa-0535-4579-b045-97c624f6e749', 'VUV', 'Vanuatu Vatu', '', 2, FALSE),
  ('31c31d3f-e332-4ecf-aaea-f164832507eb', 'WST', 'Samoan Tala', '', 2, FALSE),
  ('1c0daf44-ff0f-4a54-a167-ad9e4af7f54e', 'XAF', 'Central African CFA Franc', '', 2, FALSE),
  ('89da98c7-b825-4ae4-aba8-e8b9a45d771d', 'XCD', 'East Caribbean Dollar', '', 2, FALSE),
  ('b66b4fcf-5540-4fb5-9755-468f909740e0', 'XOF', 'West African CFA Franc', '', 2, FALSE),
  ('f9715b08-1a62-456f-8c92-c51b716de2b1', 'XPF', 'CFP Franc', '', 2, FALSE),
  ('0725b48f-3ab9-4bf2-a1c8-7e078e748263', 'YER', 'Yemeni Rial', '', 2, FALSE),
  ('acb5c6c3-63c5-492c-a4a1-191a6e5cb64a', 'ZAR', 'South African Rand', '', 2, FALSE),
  ('f79b7017-de0b-4ccb-bea6-4d0d55a54a46', 'ZMK', 'Zambian Kwacha (expiring)', '', 2, FALSE),
  ('a4e6c010-52cf-4f21-9e6e-75e1999394b7', 'ZMW', 'Zambian Kwacha', '', 2, FALSE),
  ('67d6eedc-aab5-425b-a5e3-ae260b1da920', 'ZWD', 'Zimbabwean Dollar', '', 2, FALSE)
ON CONFLICT (currency_code) DO NOTHING;

-- --------------------------------------------------------------------------
-- Countries (ISO 3166), each with its currency by code (Antarctica and South Sudan have none).
-- The 43 GDPR-law countries are off (minty-db v0.27, patch 2026-12-09_country_availability.sql).
-- A company's time zone comes from its country (minty_shared.time.COUNTRY_TIMEZONES).
-- --------------------------------------------------------------------------
INSERT INTO pettycashv3.country_info
  (country_code, alpha3_code, country_name_en, currency_id, phone_code, is_active, display_order)
SELECT v.country_code, v.alpha3_code, v.country_name_en, c.id, v.phone_code, v.is_active, v.display_order
  FROM (VALUES
  ('AD', 'AND', 'Andorra', 'EUR', '+376', TRUE, 999),
  ('AE', 'ARE', 'United Arab Emirates', 'AED', '+971', TRUE, 999),
  ('AF', 'AFG', 'Afghanistan', 'AFN', '+93', TRUE, 999),
  ('AG', 'ATG', 'Antigua & Barbuda', 'XCD', '+1', TRUE, 999),
  ('AI', 'AIA', 'Anguilla', 'XCD', '+1', TRUE, 999),
  ('AL', 'ALB', 'Albania', 'ALL', '+355', TRUE, 999),
  ('AM', 'ARM', 'Armenia', 'AMD', '+374', TRUE, 999),
  ('AO', 'AGO', 'Angola', 'AOA', '+244', TRUE, 999),
  ('AQ', 'ATA', 'Antarctica', NULL, '+672', TRUE, 999),
  ('AR', 'ARG', 'Argentina', 'ARS', '+54', TRUE, 999),
  ('AS', 'ASM', 'American Samoa', 'USD', '+1', TRUE, 999),
  ('AT', 'AUT', 'Austria', 'EUR', '+43', FALSE, 999),
  ('AU', 'AUS', 'Australia', 'AUD', '+61', TRUE, 4),
  ('AW', 'ABW', 'Aruba', 'AWG', '+297', TRUE, 999),
  ('AX', 'ALA', 'Åland Islands', 'EUR', '+358', FALSE, 999),
  ('AZ', 'AZE', 'Azerbaijan', 'AZN', '+994', TRUE, 999),
  ('BA', 'BIH', 'Bosnia & Herzegovina', 'BAM', '+387', TRUE, 999),
  ('BB', 'BRB', 'Barbados', 'BBD', '+1', TRUE, 999),
  ('BD', 'BGD', 'Bangladesh', 'BDT', '+880', TRUE, 999),
  ('BE', 'BEL', 'Belgium', 'EUR', '+32', FALSE, 999),
  ('BF', 'BFA', 'Burkina Faso', 'XOF', '+226', TRUE, 999),
  ('BG', 'BGR', 'Bulgaria', 'BGN', '+359', FALSE, 999),
  ('BH', 'BHR', 'Bahrain', 'BHD', '+973', TRUE, 999),
  ('BI', 'BDI', 'Burundi', 'BIF', '+257', TRUE, 999),
  ('BJ', 'BEN', 'Benin', 'XOF', '+229', TRUE, 999),
  ('BL', 'BLM', 'St. Barthélemy', 'EUR', '+590', TRUE, 999),
  ('BM', 'BMU', 'Bermuda', 'BMD', '+1', TRUE, 999),
  ('BN', 'BRN', 'Brunei', 'BND', '+673', TRUE, 999),
  ('BO', 'BOL', 'Bolivia', 'BOB', '+591', TRUE, 999),
  ('BQ', 'BES', 'Caribbean Netherlands', 'USD', '+599', TRUE, 999),
  ('BR', 'BRA', 'Brazil', 'BRL', '+55', TRUE, 999),
  ('BS', 'BHS', 'Bahamas', 'BSD', '+1', TRUE, 999),
  ('BT', 'BTN', 'Bhutan', 'INR', '+975', TRUE, 999),
  ('BV', 'BVT', 'Bouvet Island', 'NOK', '+47', TRUE, 999),
  ('BW', 'BWA', 'Botswana', 'BWP', '+267', TRUE, 999),
  ('BY', 'BLR', 'Belarus', 'BYN', '+375', TRUE, 999),
  ('BZ', 'BLZ', 'Belize', 'BZD', '+501', TRUE, 999),
  ('CA', 'CAN', 'Canada', 'CAD', '+1', TRUE, 999),
  ('CC', 'CCK', 'Cocos (Keeling) Islands', 'AUD', '+61', TRUE, 999),
  ('CD', 'COD', 'Congo - Kinshasa', 'CDF', '+243', TRUE, 999),
  ('CF', 'CAF', 'Central African Republic', 'XAF', '+236', TRUE, 999),
  ('CG', 'COG', 'Congo - Brazzaville', 'XAF', '+242', TRUE, 999),
  ('CH', 'CHE', 'Switzerland', 'CHF', '+41', FALSE, 999),
  ('CI', 'CIV', 'Côte d’Ivoire', 'XOF', '+225', TRUE, 999),
  ('CK', 'COK', 'Cook Islands', 'NZD', '+682', TRUE, 999),
  ('CL', 'CHL', 'Chile', 'CLP', '+56', TRUE, 999),
  ('CM', 'CMR', 'Cameroon', 'XAF', '+237', TRUE, 999),
  ('CN', 'CHN', 'China', 'CNY', '+86', TRUE, 999),
  ('CO', 'COL', 'Colombia', 'COP', '+57', TRUE, 999),
  ('CR', 'CRI', 'Costa Rica', 'CRC', '+506', TRUE, 999),
  ('CU', 'CUB', 'Cuba', 'CUP', '+53', TRUE, 999),
  ('CV', 'CPV', 'Cape Verde', 'CVE', '+238', TRUE, 999),
  ('CW', 'CUW', 'Curaçao', 'ANG', '+599', TRUE, 999),
  ('CX', 'CXR', 'Christmas Island', 'AUD', '+61', TRUE, 999),
  ('CY', 'CYP', 'Cyprus', 'EUR', '+357', FALSE, 999),
  ('CZ', 'CZE', 'Czechia', 'CZK', '+420', FALSE, 999),
  ('DE', 'DEU', 'Germany', 'EUR', '+49', FALSE, 999),
  ('DJ', 'DJI', 'Djibouti', 'DJF', '+253', TRUE, 999),
  ('DK', 'DNK', 'Denmark', 'DKK', '+45', FALSE, 999),
  ('DM', 'DMA', 'Dominica', 'XCD', '+1', TRUE, 999),
  ('DO', 'DOM', 'Dominican Republic', 'DOP', '+1', TRUE, 999),
  ('DZ', 'DZA', 'Algeria', 'DZD', '+213', TRUE, 999),
  ('EC', 'ECU', 'Ecuador', 'USD', '+593', TRUE, 999),
  ('EE', 'EST', 'Estonia', 'EUR', '+372', FALSE, 999),
  ('EG', 'EGY', 'Egypt', 'EGP', '+20', TRUE, 999),
  ('EH', 'ESH', 'Western Sahara', 'MAD', '+212', TRUE, 999),
  ('ER', 'ERI', 'Eritrea', 'ERN', '+291', TRUE, 999),
  ('ES', 'ESP', 'Spain', 'EUR', '+34', FALSE, 999),
  ('ET', 'ETH', 'Ethiopia', 'ETB', '+251', TRUE, 999),
  ('FI', 'FIN', 'Finland', 'EUR', '+358', FALSE, 999),
  ('FJ', 'FJI', 'Fiji', 'FJD', '+679', TRUE, 999),
  ('FK', 'FLK', 'Falkland Islands', 'FKP', '+500', TRUE, 999),
  ('FM', 'FSM', 'Micronesia', 'USD', '+691', TRUE, 999),
  ('FO', 'FRO', 'Faroe Islands', 'DKK', '+298', TRUE, 999),
  ('FR', 'FRA', 'France', 'EUR', '+33', FALSE, 999),
  ('GA', 'GAB', 'Gabon', 'XAF', '+241', TRUE, 999),
  ('GB', 'GBR', 'United Kingdom', 'GBP', '+44', FALSE, 999),
  ('GD', 'GRD', 'Grenada', 'XCD', '+1', TRUE, 999),
  ('GE', 'GEO', 'Georgia', 'GEL', '+995', TRUE, 999),
  ('GF', 'GUF', 'French Guiana', 'EUR', '+594', FALSE, 999),
  ('GG', 'GGY', 'Guernsey', 'GBP', '+44', FALSE, 999),
  ('GH', 'GHA', 'Ghana', 'GHS', '+233', TRUE, 999),
  ('GI', 'GIB', 'Gibraltar', 'GIP', '+350', FALSE, 999),
  ('GL', 'GRL', 'Greenland', 'DKK', '+299', TRUE, 999),
  ('GM', 'GMB', 'Gambia', 'GMD', '+220', TRUE, 999),
  ('GN', 'GIN', 'Guinea', 'GNF', '+224', TRUE, 999),
  ('GP', 'GLP', 'Guadeloupe', 'EUR', '+590', FALSE, 999),
  ('GQ', 'GNQ', 'Equatorial Guinea', 'XAF', '+240', TRUE, 999),
  ('GR', 'GRC', 'Greece', 'EUR', '+30', FALSE, 999),
  ('GS', 'SGS', 'South Georgia & South Sandwich Islands', 'GBP', '+500', TRUE, 999),
  ('GT', 'GTM', 'Guatemala', 'GTQ', '+502', TRUE, 999),
  ('GU', 'GUM', 'Guam', 'USD', '+1', TRUE, 999),
  ('GW', 'GNB', 'Guinea-Bissau', 'XOF', '+245', TRUE, 999),
  ('GY', 'GUY', 'Guyana', 'GYD', '+592', TRUE, 999),
  ('HK', 'HKG', 'Hong Kong SAR China', 'HKD', '+852', TRUE, 1),
  ('HM', 'HMD', 'Heard & McDonald Islands', 'AUD', '+672', TRUE, 999),
  ('HN', 'HND', 'Honduras', 'HNL', '+504', TRUE, 999),
  ('HR', 'HRV', 'Croatia', 'EUR', '+385', FALSE, 999),
  ('HT', 'HTI', 'Haiti', 'HTG', '+509', TRUE, 999),
  ('HU', 'HUN', 'Hungary', 'HUF', '+36', FALSE, 999),
  ('ID', 'IDN', 'Indonesia', 'IDR', '+62', TRUE, 999),
  ('IE', 'IRL', 'Ireland', 'EUR', '+353', FALSE, 999),
  ('IL', 'ISR', 'Israel', 'ILS', '+972', TRUE, 999),
  ('IM', 'IMN', 'Isle of Man', 'GBP', '+44', FALSE, 999),
  ('IN', 'IND', 'India', 'INR', '+91', TRUE, 999),
  ('IO', 'IOT', 'British Indian Ocean Territory', 'USD', '+246', TRUE, 999),
  ('IQ', 'IRQ', 'Iraq', 'IQD', '+964', TRUE, 999),
  ('IR', 'IRN', 'Iran', 'IRR', '+98', TRUE, 999),
  ('IS', 'ISL', 'Iceland', 'ISK', '+354', FALSE, 999),
  ('IT', 'ITA', 'Italy', 'EUR', '+39', FALSE, 999),
  ('JE', 'JEY', 'Jersey', 'GBP', '+44', FALSE, 999),
  ('JM', 'JAM', 'Jamaica', 'JMD', '+1', TRUE, 999),
  ('JO', 'JOR', 'Jordan', 'JOD', '+962', TRUE, 999),
  ('JP', 'JPN', 'Japan', 'JPY', '+81', TRUE, 999),
  ('KE', 'KEN', 'Kenya', 'KES', '+254', TRUE, 999),
  ('KG', 'KGZ', 'Kyrgyzstan', 'KGS', '+996', TRUE, 999),
  ('KH', 'KHM', 'Cambodia', 'KHR', '+855', TRUE, 999),
  ('KI', 'KIR', 'Kiribati', 'AUD', '+686', TRUE, 999),
  ('KM', 'COM', 'Comoros', 'KMF', '+269', TRUE, 999),
  ('KN', 'KNA', 'St. Kitts & Nevis', 'XCD', '+1', TRUE, 999),
  ('KP', 'PRK', 'North Korea', 'KPW', '+850', TRUE, 999),
  ('KR', 'KOR', 'South Korea', 'KRW', '+82', TRUE, 3),
  ('KW', 'KWT', 'Kuwait', 'KWD', '+965', TRUE, 999),
  ('KY', 'CYM', 'Cayman Islands', 'KYD', '+1', TRUE, 999),
  ('KZ', 'KAZ', 'Kazakhstan', 'KZT', '+7', TRUE, 999),
  ('LA', 'LAO', 'Laos', 'LAK', '+856', TRUE, 999),
  ('LB', 'LBN', 'Lebanon', 'LBP', '+961', TRUE, 999),
  ('LC', 'LCA', 'St. Lucia', 'XCD', '+1', TRUE, 999),
  ('LI', 'LIE', 'Liechtenstein', 'CHF', '+423', FALSE, 999),
  ('LK', 'LKA', 'Sri Lanka', 'LKR', '+94', TRUE, 999),
  ('LR', 'LBR', 'Liberia', 'LRD', '+231', TRUE, 999),
  ('LS', 'LSO', 'Lesotho', 'ZAR', '+266', TRUE, 999),
  ('LT', 'LTU', 'Lithuania', 'EUR', '+370', FALSE, 999),
  ('LU', 'LUX', 'Luxembourg', 'EUR', '+352', FALSE, 999),
  ('LV', 'LVA', 'Latvia', 'EUR', '+371', FALSE, 999),
  ('LY', 'LBY', 'Libya', 'LYD', '+218', TRUE, 999),
  ('MA', 'MAR', 'Morocco', 'MAD', '+212', TRUE, 999),
  ('MC', 'MCO', 'Monaco', 'EUR', '+377', TRUE, 999),
  ('MD', 'MDA', 'Moldova', 'MDL', '+373', TRUE, 999),
  ('ME', 'MNE', 'Montenegro', 'EUR', '+382', TRUE, 999),
  ('MF', 'MAF', 'St. Martin', 'EUR', '+590', FALSE, 999),
  ('MG', 'MDG', 'Madagascar', 'MGA', '+261', TRUE, 999),
  ('MH', 'MHL', 'Marshall Islands', 'USD', '+692', TRUE, 999),
  ('MK', 'MKD', 'North Macedonia', 'MKD', '+389', TRUE, 999),
  ('ML', 'MLI', 'Mali', 'XOF', '+223', TRUE, 999),
  ('MM', 'MMR', 'Myanmar (Burma)', 'MMK', '+95', TRUE, 999),
  ('MN', 'MNG', 'Mongolia', 'MNT', '+976', TRUE, 999),
  ('MO', 'MAC', 'Macao SAR China', 'MOP', '+853', TRUE, 999),
  ('MP', 'MNP', 'Northern Mariana Islands', 'USD', '+1', TRUE, 999),
  ('MQ', 'MTQ', 'Martinique', 'EUR', '+596', FALSE, 999),
  ('MR', 'MRT', 'Mauritania', 'MRU', '+222', TRUE, 999),
  ('MS', 'MSR', 'Montserrat', 'XCD', '+1', TRUE, 999),
  ('MT', 'MLT', 'Malta', 'EUR', '+356', FALSE, 999),
  ('MU', 'MUS', 'Mauritius', 'MUR', '+230', TRUE, 999),
  ('MV', 'MDV', 'Maldives', 'MVR', '+960', TRUE, 999),
  ('MW', 'MWI', 'Malawi', 'MWK', '+265', TRUE, 999),
  ('MX', 'MEX', 'Mexico', 'MXN', '+52', TRUE, 999),
  ('MY', 'MYS', 'Malaysia', 'MYR', '+60', TRUE, 999),
  ('MZ', 'MOZ', 'Mozambique', 'MZN', '+258', TRUE, 999),
  ('NA', 'NAM', 'Namibia', 'ZAR', '+264', TRUE, 999),
  ('NC', 'NCL', 'New Caledonia', 'XPF', '+687', TRUE, 999),
  ('NE', 'NER', 'Niger', 'XOF', '+227', TRUE, 999),
  ('NF', 'NFK', 'Norfolk Island', 'AUD', '+672', TRUE, 999),
  ('NG', 'NGA', 'Nigeria', 'NGN', '+234', TRUE, 999),
  ('NI', 'NIC', 'Nicaragua', 'NIO', '+505', TRUE, 999),
  ('NL', 'NLD', 'Netherlands', 'EUR', '+31', FALSE, 999),
  ('NO', 'NOR', 'Norway', 'NOK', '+47', FALSE, 999),
  ('NP', 'NPL', 'Nepal', 'NPR', '+977', TRUE, 999),
  ('NR', 'NRU', 'Nauru', 'AUD', '+674', TRUE, 999),
  ('NU', 'NIU', 'Niue', 'NZD', '+683', TRUE, 999),
  ('NZ', 'NZL', 'New Zealand', 'NZD', '+64', TRUE, 999),
  ('OM', 'OMN', 'Oman', 'OMR', '+968', TRUE, 999),
  ('PA', 'PAN', 'Panama', 'PAB', '+507', TRUE, 999),
  ('PE', 'PER', 'Peru', 'PEN', '+51', TRUE, 999),
  ('PF', 'PYF', 'French Polynesia', 'XPF', '+689', TRUE, 999),
  ('PG', 'PNG', 'Papua New Guinea', 'PGK', '+675', TRUE, 999),
  ('PH', 'PHL', 'Philippines', 'PHP', '+63', TRUE, 999),
  ('PK', 'PAK', 'Pakistan', 'PKR', '+92', TRUE, 999),
  ('PL', 'POL', 'Poland', 'PLN', '+48', FALSE, 999),
  ('PM', 'SPM', 'St. Pierre & Miquelon', 'EUR', '+508', TRUE, 999),
  ('PN', 'PCN', 'Pitcairn Islands', 'NZD', '+64', TRUE, 999),
  ('PR', 'PRI', 'Puerto Rico', 'USD', '+1', TRUE, 999),
  ('PS', 'PSE', 'Palestinian Territories', 'ILS', '+970', TRUE, 999),
  ('PT', 'PRT', 'Portugal', 'EUR', '+351', FALSE, 999),
  ('PW', 'PLW', 'Palau', 'USD', '+680', TRUE, 999),
  ('PY', 'PRY', 'Paraguay', 'PYG', '+595', TRUE, 999),
  ('QA', 'QAT', 'Qatar', 'QAR', '+974', TRUE, 999),
  ('RE', 'REU', 'Réunion', 'EUR', '+262', FALSE, 999),
  ('RO', 'ROU', 'Romania', 'RON', '+40', FALSE, 999),
  ('RS', 'SRB', 'Serbia', 'RSD', '+381', TRUE, 999),
  ('RU', 'RUS', 'Russia', 'RUB', '+7', TRUE, 999),
  ('RW', 'RWA', 'Rwanda', 'RWF', '+250', TRUE, 999),
  ('SA', 'SAU', 'Saudi Arabia', 'SAR', '+966', TRUE, 999),
  ('SB', 'SLB', 'Solomon Islands', 'SBD', '+677', TRUE, 999),
  ('SC', 'SYC', 'Seychelles', 'SCR', '+248', TRUE, 999),
  ('SD', 'SDN', 'Sudan', 'SDG', '+249', TRUE, 999),
  ('SE', 'SWE', 'Sweden', 'SEK', '+46', FALSE, 999),
  ('SG', 'SGP', 'Singapore', 'SGD', '+65', TRUE, 2),
  ('SH', 'SHN', 'St. Helena', 'SHP', '+290', TRUE, 999),
  ('SI', 'SVN', 'Slovenia', 'EUR', '+386', FALSE, 999),
  ('SJ', 'SJM', 'Svalbard & Jan Mayen', 'NOK', '+47', TRUE, 999),
  ('SK', 'SVK', 'Slovakia', 'EUR', '+421', FALSE, 999),
  ('SL', 'SLE', 'Sierra Leone', 'SLE', '+232', TRUE, 999),
  ('SM', 'SMR', 'San Marino', 'EUR', '+378', TRUE, 999),
  ('SN', 'SEN', 'Senegal', 'XOF', '+221', TRUE, 999),
  ('SO', 'SOM', 'Somalia', 'SOS', '+252', TRUE, 999),
  ('SR', 'SUR', 'Suriname', 'SRD', '+597', TRUE, 999),
  ('SS', 'SSD', 'South Sudan', NULL, '+211', TRUE, 999),
  ('ST', 'STP', 'São Tomé & Príncipe', 'STN', '+239', TRUE, 999),
  ('SV', 'SLV', 'El Salvador', 'USD', '+503', TRUE, 999),
  ('SX', 'SXM', 'Sint Maarten', 'ANG', '+1', TRUE, 999),
  ('SY', 'SYR', 'Syria', 'SYP', '+963', TRUE, 999),
  ('SZ', 'SWZ', 'Eswatini', 'SZL', '+268', TRUE, 999),
  ('TC', 'TCA', 'Turks & Caicos Islands', 'USD', '+1', TRUE, 999),
  ('TD', 'TCD', 'Chad', 'XAF', '+235', TRUE, 999),
  ('TF', 'ATF', 'French Southern Territories', 'EUR', '+262', TRUE, 999),
  ('TG', 'TGO', 'Togo', 'XOF', '+228', TRUE, 999),
  ('TH', 'THA', 'Thailand', 'THB', '+66', TRUE, 999),
  ('TJ', 'TJK', 'Tajikistan', 'TJS', '+992', TRUE, 999),
  ('TK', 'TKL', 'Tokelau', 'NZD', '+690', TRUE, 999),
  ('TL', 'TLS', 'Timor-Leste', 'USD', '+670', TRUE, 999),
  ('TM', 'TKM', 'Turkmenistan', 'TMT', '+993', TRUE, 999),
  ('TN', 'TUN', 'Tunisia', 'TND', '+216', TRUE, 999),
  ('TO', 'TON', 'Tonga', 'TOP', '+676', TRUE, 999),
  ('TR', 'TUR', 'Türkiye', 'TRY', '+90', TRUE, 999),
  ('TT', 'TTO', 'Trinidad & Tobago', 'TTD', '+1', TRUE, 999),
  ('TV', 'TUV', 'Tuvalu', 'AUD', '+688', TRUE, 999),
  ('TW', 'TWN', 'Taiwan', 'TWD', '+886', TRUE, 999),
  ('TZ', 'TZA', 'Tanzania', 'TZS', '+255', TRUE, 999),
  ('UA', 'UKR', 'Ukraine', 'UAH', '+380', TRUE, 999),
  ('UG', 'UGA', 'Uganda', 'UGX', '+256', TRUE, 999),
  ('UM', 'UMI', 'U.S. Outlying Islands', 'USD', '+1', TRUE, 999),
  ('US', 'USA', 'United States', 'USD', '+1', TRUE, 5),
  ('UY', 'URY', 'Uruguay', 'UYU', '+598', TRUE, 999),
  ('UZ', 'UZB', 'Uzbekistan', 'UZS', '+998', TRUE, 999),
  ('VA', 'VAT', 'Vatican City', 'EUR', '+39', TRUE, 999),
  ('VC', 'VCT', 'St. Vincent & Grenadines', 'XCD', '+1', TRUE, 999),
  ('VE', 'VEN', 'Venezuela', 'VES', '+58', TRUE, 999),
  ('VG', 'VGB', 'British Virgin Islands', 'USD', '+1', TRUE, 999),
  ('VI', 'VIR', 'U.S. Virgin Islands', 'USD', '+1', TRUE, 999),
  ('VN', 'VNM', 'Vietnam', 'VND', '+84', TRUE, 999),
  ('VU', 'VUT', 'Vanuatu', 'VUV', '+678', TRUE, 999),
  ('WF', 'WLF', 'Wallis & Futuna', 'XPF', '+681', TRUE, 999),
  ('WS', 'WSM', 'Samoa', 'WST', '+685', TRUE, 999),
  ('YE', 'YEM', 'Yemen', 'YER', '+967', TRUE, 999),
  ('YT', 'MYT', 'Mayotte', 'EUR', '+262', FALSE, 999),
  ('ZA', 'ZAF', 'South Africa', 'ZAR', '+27', TRUE, 999),
  ('ZM', 'ZMB', 'Zambia', 'ZMW', '+260', TRUE, 999),
  ('ZW', 'ZWE', 'Zimbabwe', 'USD', '+263', TRUE, 999)
  ) AS v (country_code, alpha3_code, country_name_en, currency_code, phone_code, is_active, display_order)
  LEFT JOIN pettycashv3.currency_info c ON c.currency_code = v.currency_code
ON CONFLICT (country_code) DO NOTHING;

-- --------------------------------------------------------------------------
-- Notes and coins for Petty Cash's Cash Count, per currency (everyday circulation only; USD, SGD
-- and KRW since patch 2026-11-25_cash_denominations_usd_sgd_krw.sql). An active currency with
-- none shows "No active denominations".
-- --------------------------------------------------------------------------
INSERT INTO pettycashv3.cash_info (id, currency_id, type, cash_value, cash_name, description, is_active, display_order)
SELECT v.id::uuid, c.id, v.type::pettycashv3.cash_type, v.cash_value, v.cash_name, v.description, v.is_active, v.display_order
  FROM (VALUES
  ('2922f73c-c0f8-2093-00ad-59517aa31c80', 'HKD', 'note', 1000.00, '$1,000', 'HK$1,000 note', TRUE, 1),
  ('14d69607-5c24-62f4-3991-b63a7ff234a5', 'HKD', 'note', 500.00, '$500', 'HK$500 note', TRUE, 2),
  ('87595a6c-a084-7629-186d-b3f8751f6009', 'HKD', 'note', 100.00, '$100', 'HK$100 note', TRUE, 3),
  ('781b571f-17a9-5bcc-49e1-40b1e8bcc110', 'HKD', 'note', 50.00, '$50', 'HK$50 note', TRUE, 4),
  ('99dcd7bb-953a-7ec5-ec68-9b1d5c17069b', 'HKD', 'note', 20.00, '$20', 'HK$20 note', TRUE, 5),
  ('5d02698a-3d6c-93a2-85a3-78a9f7bb6b63', 'HKD', 'note', 10.00, '$10', 'HK$10 note', TRUE, 6),
  ('134a6806-a29f-e1a2-6975-f2a0dc6eece7', 'HKD', 'coin', 5.00, '$5', 'HK$5 coin', TRUE, 7),
  ('f8676688-b4e3-00e2-0287-465b9ad6a255', 'HKD', 'coin', 2.00, '$2', 'HK$2 coin', TRUE, 8),
  ('e903c08a-9cf1-9da4-302f-2a01e5896bd6', 'HKD', 'coin', 1.00, '$1', 'HK$1 coin', TRUE, 9),
  ('61420d32-2764-46c2-8908-03fff8f7980d', 'KRW', 'note', 50000.00, '50,000', 'KRW 50,000 note', TRUE, 1),
  ('97ddfb40-8817-4feb-a879-64da93019501', 'KRW', 'note', 10000.00, '10,000', 'KRW 10,000 note', TRUE, 2),
  ('d2ddbeb2-f7c1-45bf-96d8-0f35486a29a4', 'KRW', 'note', 5000.00, '5,000', 'KRW 5,000 note', TRUE, 3),
  ('3259f46a-534d-4992-a9a8-ce6d269ba3be', 'KRW', 'note', 1000.00, '1,000', 'KRW 1,000 note', TRUE, 4),
  ('900a03eb-2f17-41e9-849d-d775a60e5959', 'KRW', 'coin', 500.00, '500', 'KRW 500 coin', TRUE, 5),
  ('753534b5-ba7c-4cc8-ba44-4a2ee9ebfc44', 'KRW', 'coin', 100.00, '100', 'KRW 100 coin', TRUE, 6),
  ('5128491c-ecdf-4b44-9641-77597be267a4', 'KRW', 'coin', 50.00, '50', 'KRW 50 coin', TRUE, 7),
  ('87f1cc8a-8362-4803-b80d-776bc7e774a1', 'KRW', 'coin', 10.00, '10', 'KRW 10 coin', TRUE, 8),
  ('b3597428-34dc-4bb8-9c6d-71c81e97c715', 'SGD', 'note', 100.00, '100', 'SGD 100 note', TRUE, 1),
  ('b9fcec26-8fed-4117-9e6f-406e3352a39a', 'SGD', 'note', 50.00, '50', 'SGD 50 note', TRUE, 2),
  ('80126bf0-44eb-471b-b013-ca17e6c942b1', 'SGD', 'note', 10.00, '10', 'SGD 10 note', TRUE, 3),
  ('dd3a3ecd-4c1a-4a49-92e4-d072f8ed1305', 'SGD', 'note', 5.00, '5', 'SGD 5 note', TRUE, 4),
  ('d084550a-f79b-46f4-b1b3-d4d354d7409a', 'SGD', 'note', 2.00, '2', 'SGD 2 note', TRUE, 5),
  ('79fc2130-2247-4df1-a1ee-9a2131a582d1', 'SGD', 'coin', 1.00, '1', 'SGD 1 coin', TRUE, 6),
  ('ecdcade6-2e6c-4e1c-8d0f-2f41539a9407', 'SGD', 'coin', 0.50, '0.50', 'SGD 0.50 coin', TRUE, 7),
  ('7d2800e7-064f-418c-adc9-7a7d34b07d1a', 'SGD', 'coin', 0.20, '0.20', 'SGD 0.20 coin', TRUE, 8),
  ('6c812f8d-a08a-4e72-a0b5-8cc8c2cd7943', 'SGD', 'coin', 0.10, '0.10', 'SGD 0.10 coin', TRUE, 9),
  ('89498bf2-15e4-459a-9b84-d6882315e7e0', 'SGD', 'coin', 0.05, '0.05', 'SGD 0.05 coin', TRUE, 10),
  ('c4f5862b-4f62-4002-a5a7-0fd54df281d4', 'USD', 'note', 100.00, '100', 'USD 100 note', TRUE, 1),
  ('d41da666-be9b-4183-899c-f0978d4722a5', 'USD', 'note', 50.00, '50', 'USD 50 note', TRUE, 2),
  ('2a73ec55-e41e-47b5-947e-de92151ebf6f', 'USD', 'note', 20.00, '20', 'USD 20 note', TRUE, 3),
  ('b1f8b224-5410-49a9-a4fe-d04ce3612101', 'USD', 'note', 10.00, '10', 'USD 10 note', TRUE, 4),
  ('8132532c-6493-495b-812c-c37705fb3f16', 'USD', 'note', 5.00, '5', 'USD 5 note', TRUE, 5),
  ('c3f87758-8ebe-4b8a-bcf9-3a48cca23aba', 'USD', 'note', 1.00, '1', 'USD 1 note', TRUE, 6),
  ('e4455f77-efe3-4b55-9a9c-6b031a487b45', 'USD', 'coin', 0.25, '0.25', 'USD 0.25 coin', TRUE, 7),
  ('5061a11e-de7d-478a-85d8-b1bc6b2b6efc', 'USD', 'coin', 0.10, '0.10', 'USD 0.10 coin', TRUE, 8),
  ('dca5ef22-5353-4671-a48a-378001bad162', 'USD', 'coin', 0.05, '0.05', 'USD 0.05 coin', TRUE, 9),
  ('7d0447be-e1ad-4ea0-8d36-a7b63f99609a', 'USD', 'coin', 0.01, '0.01', 'USD 0.01 coin', TRUE, 10)
  ) AS v (id, currency_code, type, cash_value, cash_name, description, is_active, display_order)
  JOIN pettycashv3.currency_info c ON c.currency_code = v.currency_code
ON CONFLICT (currency_id, cash_value) DO NOTHING;

-- --------------------------------------------------------------------------
-- A member's role in a company (user_entity.role_id). The super admin is user.system_role, not
-- this table's 'Super Admin' row.
-- --------------------------------------------------------------------------
INSERT INTO pettycashv3.role (id, name, description)
VALUES
  ('40a8a849-7685-4342-b659-ed0bc49752e2', 'Accountant', 'Financial oversight and reporting'),
  ('2ba2bc29-9207-450c-ae17-1556fa685c84', 'Admin', 'Full administrative access to the entity'),
  ('b05dd2b4-fe59-47b5-a9d4-7972036530aa', 'Cashier', 'Handles cash transactions and daily reports'),
  ('497e071c-bd8b-42f5-92a4-76c0fff03fea', 'Entity Base', 'Basic entity-level access'),
  ('f7c81f6d-01d9-4a2f-b091-234a0675469f', 'Shop Manager', 'Manages shop operations and staff'),
  ('cea052a4-935b-4b70-9a04-417ba36a2ad5', 'Super Admin', 'System-wide administrative access')
ON CONFLICT (name) DO NOTHING;

-- --------------------------------------------------------------------------
-- The two modules (entity_function_map). Both rows are is_active = false in production, as here.
-- --------------------------------------------------------------------------
INSERT INTO pettycashv3.entity_function (id, function_code, function_name, description, is_active, display_order)
SELECT v.id::uuid, v.function_code::pettycashv3.module_code, v.function_name, v.description, v.is_active, v.display_order
  FROM (VALUES
  ('7836ad13-ec65-47bb-869c-b5cb5702312e', 'PETTY_CASH', 'Petty Cash', 'Petty cash module — track and reimburse small office expenses.', FALSE, 999),
  ('8da19d1d-fca9-4539-8316-3bc2b5862fe7', 'PAYMENT_REQUEST', 'Payment Request', 'Payment request module — capture vendor bills and reconcile with the ledger.', FALSE, 999)
  ) AS v (id, function_code, function_name, description, is_active, display_order)
ON CONFLICT (function_code) DO NOTHING;

-- --------------------------------------------------------------------------
-- Minty's sales methods (sale_info with no entity_id, owner 2026-11-12): offered to every company,
-- never renamed or deleted. A company's own methods are its own rows, not seed.
-- --------------------------------------------------------------------------
INSERT INTO pettycashv3.sale_info (id, type, sale_name, value_name, display_order, enabled)
SELECT v.id::uuid, v.type::pettycashv3.sale_type, v.sale_name, v.value_name, v.display_order, v.enabled
  FROM (VALUES
  ('273be1b1-0965-4399-b06a-33b3f1f557b5', 'electronic', 'JCB', 'jcb_sales', 0, TRUE),
  ('000728f8-552a-4313-8595-2a7beb252a84', 'electronic', 'PayMe', 'payme_sales', 0, TRUE),
  ('1ff7c47e-31de-4642-81a5-05d1cb6815fa', 'electronic', 'Visa', 'visa_sales', 1, TRUE),
  ('bc93983d-9f1c-4da7-a149-8d2c3a1f1310', 'electronic', 'Alipay', 'alipay_sales', 2, TRUE),
  ('4b0efe53-d3a6-4f9a-8a5d-8f2e656d0d78', 'electronic', 'WeChat Pay', 'wechat_sales', 3, TRUE),
  ('2b7e5217-62f3-40d9-8ee5-5e462faddd7b', 'electronic', 'Mastercard', 'master_sales', 4, TRUE),
  ('d0c608ad-350a-4b4d-9eaf-33fe7b27a008', 'electronic', 'UnionPay', 'unionpay_sales', 5, TRUE),
  ('c55ad6d1-decd-416f-a43e-2d08cb537200', 'electronic', 'Amex', 'amex_sales', 6, TRUE),
  ('874441a5-f9e1-4a16-a34c-8babd4b5a011', 'electronic', 'Octopus', 'octopus_sales', 7, TRUE),
  ('b1d15db2-2949-43a8-bfd5-167b61a9dd6e', 'electronic', 'Bank Transfer', 'bank_transfer_sales', 8, TRUE),
  ('478c6bd2-fa36-4762-afb2-3720b82f1491', 'delivery', 'Foodpanda', 'foodpanda_sales', 1, TRUE),
  ('9a053c3b-31e1-48b5-a55c-d2a4ff7f41e2', 'delivery', 'Keeta', 'keeta_sales', 2, TRUE),
  ('5f392d3e-33e4-45f9-b043-f77e1086a34d', 'delivery', 'OpenRice', 'openrice_sales', 3, TRUE),
  ('2dfb1178-1653-48b7-9c5f-b97c91bf88b8', 'other', 'Cash', 'cash_sales', 0, TRUE)
  ) AS v (id, type, sale_name, value_name, display_order, enabled)
ON CONFLICT ((lower(sale_name))) WHERE entity_id IS NULL DO NOTHING;

-- --------------------------------------------------------------------------
-- The starter chart (account_template): the 14 Dec 2026 chart, the Aggregate sheet of the
-- accounting team's "Minty_Chart_of_Accounts_by_Business_Type" (the owner, 2026-12-21) - what
-- Auto Fill copies into a new company's chart of accounts. 242 rows: F&B, retail, service and
-- general, each with and without cash sales, plus 6 rows every set shares. No descriptions.
-- `is_system` is generated, so it is not listed.
--
-- The SAME rows, with the same ids, are patch 2026-12-23_account_template_14dec.sql, which put the
-- chart on the databases that had the old one (run by migration 0002). A chart change changes
-- both files: tests/test_cold_start.py fails while they differ. ON CONFLICT has no target, as the
-- chart has unique rules besides its id (one code, one name, one role per set).
-- --------------------------------------------------------------------------
INSERT INTO pettycashv3.account_template (id, country_code, business_type, uses_sales_cash, code, name, type,
                                          description, ticked_by_default, pettycash_default,
                                          payment_request_default, pettycash_role, sort_order)
VALUES
  ('ec690790-6002-4513-af05-fd1e0ef8ae38'::uuid, NULL, NULL, NULL, '1011', 'Petty Cash', 'bank', NULL, true, false, false, 'petty_cash', 10),
  ('4c7b3081-8306-49b8-8ac2-9bf3f53fb040'::uuid, NULL, NULL, NULL, '1021', 'Bank Account', 'bank', NULL, true, false, false, 'bank', 20),
  ('c9e191c1-24be-4578-a742-1b8a3d1cfb73'::uuid, NULL, NULL, NULL, '2100', 'Amount Due to Director', 'current_liability', NULL, true, false, false, 'director', 30),
  ('7d07a9e4-2ca8-4c85-9ab4-1a0148163102'::uuid, NULL, NULL, NULL, '3001', 'Share capital', 'equity', NULL, true, false, false, NULL, 40),
  ('bcf46780-ad28-4fd1-9f16-2cae2a08f642'::uuid, NULL, NULL, NULL, '3002', 'Retained earnings', 'equity', NULL, true, false, false, NULL, 50),
  ('221a89b5-14e4-401b-929f-ac0693745373'::uuid, NULL, NULL, NULL, '6998', 'Cash over/shortage', 'expense', NULL, true, false, false, 'discrepancy', 380),
  ('3fcab834-e5c6-4f2d-9ee0-149e8b3cba88'::uuid, NULL, 'fnb', false, '4012', 'Credit Card Sales', 'sales', NULL, true, false, false, NULL, 70),
  ('64fcbf80-d4ca-4424-a285-a01011c9992f'::uuid, NULL, 'fnb', false, '4013', 'Delivery sales', 'sales', NULL, true, false, false, NULL, 80),
  ('de930f84-d942-4dbc-aa21-dade5df51310'::uuid, NULL, 'fnb', false, '4021', 'Bank interest income', 'sales', NULL, true, false, false, NULL, 100),
  ('b326b079-171f-4acf-9082-2bc22e019acb'::uuid, NULL, 'fnb', false, '4022', 'Other income', 'sales', NULL, true, false, false, NULL, 110),
  ('e5f97ef0-f4b5-4aea-ac5f-af82d7c05730'::uuid, NULL, 'fnb', false, '5001', 'Purchase of inventories', 'direct_costs', NULL, true, true, true, NULL, 120),
  ('b11f05c2-54d3-46d0-8789-0ba4f03cfbbd'::uuid, NULL, 'fnb', false, '6101', 'Rent', 'expense', NULL, true, true, true, NULL, 130),
  ('c27313a4-1e32-422d-ad4b-c56cdeab5990'::uuid, NULL, 'fnb', false, '6102', 'Building management fee', 'expense', NULL, true, true, true, NULL, 140),
  ('70cde78e-f63f-47c6-a6f6-a25ffec9429a'::uuid, NULL, 'fnb', false, '6103', 'Government rent and rates', 'expense', NULL, true, true, true, NULL, 150),
  ('fb25f6b4-2565-4dff-babc-91249ade8ff1'::uuid, NULL, 'fnb', false, '6104', 'Utilities', 'expense', NULL, true, true, true, NULL, 160),
  ('b9196f2c-c1f6-4e4c-a160-91556d9c63ce'::uuid, NULL, 'fnb', false, '6201', 'Wages and Salaries', 'expense', NULL, true, true, true, NULL, 170),
  ('f3ca72a5-c0cd-4864-832e-df975535f913'::uuid, NULL, 'fnb', false, '6202', 'MPF expense', 'expense', NULL, true, true, true, NULL, 180),
  ('9d2bedf2-9639-41a9-bec2-d99625d844be'::uuid, NULL, 'fnb', false, '6203', 'Employee meals', 'expense', NULL, true, true, true, NULL, 190),
  ('4ef1db91-aaff-4689-919d-b02b18242155'::uuid, NULL, 'fnb', false, '6204', 'Employee housing', 'expense', NULL, true, true, true, NULL, 200),
  ('28354ad9-d7a9-4db8-9d7b-b3fdc0bf82ad'::uuid, NULL, 'fnb', false, '6205', 'Employee Benefits', 'expense', NULL, true, true, true, NULL, 210),
  ('9869f466-b8eb-4abd-94ad-e7eba4e0bae0'::uuid, NULL, 'fnb', false, '6301', 'Professional Expense', 'expense', NULL, true, true, true, NULL, 220),
  ('e0cb9dc1-b62a-4cfc-8124-a4706ae85863'::uuid, NULL, 'fnb', false, '6302', 'Marketing & Advertising', 'expense', NULL, true, true, true, NULL, 230),
  ('23688d45-866b-42a6-a13b-5830a5d027c0'::uuid, NULL, 'fnb', false, '6303', 'Entertainment Expense', 'expense', NULL, true, true, true, NULL, 240),
  ('d1fd2f4a-1922-4d23-9f5f-7dc365e61bcb'::uuid, NULL, 'fnb', false, '6304', 'Delivery platform fee', 'expense', NULL, true, true, true, NULL, 250),
  ('af932ac3-5088-4218-931a-cfddf7a0fc1a'::uuid, NULL, 'fnb', false, '6901', 'Supplies and Consumables', 'expense', NULL, true, true, true, NULL, 260),
  ('885c0cb9-1681-4d98-96bb-96c48b3ffdae'::uuid, NULL, 'fnb', false, '6902', 'Repairs and Maintenance', 'expense', NULL, true, true, true, NULL, 270),
  ('632db04f-f955-4d35-a5f3-dc95f2f61452'::uuid, NULL, 'fnb', false, '6903', 'Freight & Courier', 'expense', NULL, true, true, true, NULL, 280),
  ('883b171b-f6bb-4dc2-8663-bd7dd44cca44'::uuid, NULL, 'fnb', false, '6904', 'Licenses and Permits', 'expense', NULL, true, true, true, NULL, 290),
  ('afae5252-11e7-422f-8eef-2f2effdedc95'::uuid, NULL, 'fnb', false, '6905', 'Packaging expense', 'expense', NULL, true, true, true, NULL, 300),
  ('c00be54a-a056-4184-ad0f-db937e8cf751'::uuid, NULL, 'fnb', false, '6906', 'Travel expense', 'expense', NULL, true, true, true, NULL, 310),
  ('042e9180-32f5-4db4-88d9-d3fbaa6ec356'::uuid, NULL, 'fnb', false, '6907', 'Insurance expense', 'expense', NULL, true, true, true, NULL, 320),
  ('b8e8ce10-ebb8-46c5-a80e-3c2c6a1c15f9'::uuid, NULL, 'fnb', false, '6908', 'Stationery and Printing', 'expense', NULL, true, true, true, NULL, 330),
  ('348f01cc-1ee2-4bb8-b478-bf3d5e122d90'::uuid, NULL, 'fnb', false, '6909', 'System and Subscription Expense', 'expense', NULL, true, true, true, NULL, 340),
  ('895bab61-88c8-4892-8471-dfa4ef6bc8ca'::uuid, NULL, 'fnb', false, '6910', 'Cleaning Expense', 'expense', NULL, true, true, true, NULL, 350),
  ('8658d6ef-c460-45f4-bbab-f91652206ac2'::uuid, NULL, 'fnb', false, '6911', 'Bank fee', 'expense', NULL, true, true, true, NULL, 360),
  ('648a2b0a-467e-44f0-aa88-5b15e87108f7'::uuid, NULL, 'fnb', false, '6912', 'Telephone and Internet', 'expense', NULL, true, true, true, NULL, 370),
  ('05f02495-af13-4323-b200-59463c1fadac'::uuid, NULL, 'fnb', false, '6999', 'Other Expense', 'expense', NULL, true, true, true, NULL, 390),
  ('bbc4e451-fe0b-4266-9d48-4f8cb25910fc'::uuid, NULL, 'fnb', true, '4011', 'Cash Sales', 'sales', NULL, true, false, false, 'cash_sale', 60),
  ('7627fab5-9276-4c3a-be2b-9ffbec7a6267'::uuid, NULL, 'fnb', true, '4012', 'Credit Card Sales', 'sales', NULL, true, false, false, NULL, 70),
  ('de1d5f85-4569-4926-adc6-7603d9fcb5f0'::uuid, NULL, 'fnb', true, '4013', 'Delivery sales', 'sales', NULL, true, false, false, NULL, 80),
  ('4dac3324-8737-4ed1-9994-387d07e20c3e'::uuid, NULL, 'fnb', true, '4021', 'Bank interest income', 'sales', NULL, true, false, false, NULL, 100),
  ('320882ca-8aca-4cc0-8583-97a9700e09e2'::uuid, NULL, 'fnb', true, '4022', 'Other income', 'sales', NULL, true, false, false, NULL, 110),
  ('f2c5c390-78a0-4fe2-a058-820f8434b055'::uuid, NULL, 'fnb', true, '5001', 'Purchase of inventories', 'direct_costs', NULL, true, true, true, NULL, 120),
  ('172f08a8-aac1-4032-bc4f-98c46dd3a7e9'::uuid, NULL, 'fnb', true, '6101', 'Rent', 'expense', NULL, true, true, true, NULL, 130),
  ('f2809171-3d7f-4412-b33b-9c945150e835'::uuid, NULL, 'fnb', true, '6102', 'Building management fee', 'expense', NULL, true, true, true, NULL, 140),
  ('5527031b-bd6a-49e5-b3d8-7435a9245618'::uuid, NULL, 'fnb', true, '6103', 'Government rent and rates', 'expense', NULL, true, true, true, NULL, 150),
  ('153f0d86-4bdd-40cb-8a77-5c0cc316ff23'::uuid, NULL, 'fnb', true, '6104', 'Utilities', 'expense', NULL, true, true, true, NULL, 160),
  ('dffd4270-be13-4608-aa08-548b8cb49884'::uuid, NULL, 'fnb', true, '6201', 'Wages and Salaries', 'expense', NULL, true, true, true, NULL, 170),
  ('523bdd40-c299-4b32-b16d-3f05db63abac'::uuid, NULL, 'fnb', true, '6202', 'MPF expense', 'expense', NULL, true, true, true, NULL, 180),
  ('647721c4-31f4-44fb-b3ca-351d124e84c7'::uuid, NULL, 'fnb', true, '6203', 'Employee meals', 'expense', NULL, true, true, true, NULL, 190),
  ('2dc6d954-16f5-499a-ae0e-081d2aa80204'::uuid, NULL, 'fnb', true, '6204', 'Employee housing', 'expense', NULL, true, true, true, NULL, 200),
  ('c68c97e9-77ed-4386-822d-7b44f485fa71'::uuid, NULL, 'fnb', true, '6205', 'Employee Benefits', 'expense', NULL, true, true, true, NULL, 210),
  ('c118b595-6163-4daf-9f6f-610787476fb3'::uuid, NULL, 'fnb', true, '6301', 'Professional Expense', 'expense', NULL, true, true, true, NULL, 220),
  ('ba68e7c2-8dff-4486-8366-0d57a3aab422'::uuid, NULL, 'fnb', true, '6302', 'Marketing & Advertising', 'expense', NULL, true, true, true, NULL, 230),
  ('506e1563-0ecc-45e6-a402-f2dad197e281'::uuid, NULL, 'fnb', true, '6303', 'Entertainment Expense', 'expense', NULL, true, true, true, NULL, 240),
  ('e7d1a801-daf2-47b6-b03e-71f11c3413a8'::uuid, NULL, 'fnb', true, '6304', 'Delivery platform fee', 'expense', NULL, true, true, true, NULL, 250),
  ('9369d964-bb76-4434-beaf-eb2c1cec23a9'::uuid, NULL, 'fnb', true, '6901', 'Supplies and Consumables', 'expense', NULL, true, true, true, NULL, 260),
  ('c101a48a-46bd-4d81-8812-0a0cce574cd1'::uuid, NULL, 'fnb', true, '6902', 'Repairs and Maintenance', 'expense', NULL, true, true, true, NULL, 270),
  ('7e5147ca-fa97-4e00-bbd6-68d134c62b47'::uuid, NULL, 'fnb', true, '6903', 'Freight & Courier', 'expense', NULL, true, true, true, NULL, 280),
  ('e561fcdc-76f3-4cd3-8626-e68adf4ede9b'::uuid, NULL, 'fnb', true, '6904', 'Licenses and Permits', 'expense', NULL, true, true, true, NULL, 290),
  ('a8d8bd21-7665-4433-b68b-8e18203da440'::uuid, NULL, 'fnb', true, '6905', 'Packaging expense', 'expense', NULL, true, true, true, NULL, 300),
  ('7a2b9304-0319-4d0f-b6d6-d785a6be94fb'::uuid, NULL, 'fnb', true, '6906', 'Travel expense', 'expense', NULL, true, true, true, NULL, 310),
  ('b9574150-a215-40d0-bbeb-193e97e50af9'::uuid, NULL, 'fnb', true, '6907', 'Insurance expense', 'expense', NULL, true, true, true, NULL, 320),
  ('9fcd85d6-e71c-480f-b7a4-a25637b48a89'::uuid, NULL, 'fnb', true, '6908', 'Stationery and Printing', 'expense', NULL, true, true, true, NULL, 330),
  ('f31bbecf-e285-4daa-bf06-b0a1362fc192'::uuid, NULL, 'fnb', true, '6909', 'System and Subscription Expense', 'expense', NULL, true, true, true, NULL, 340),
  ('b30acaf1-eb58-450d-8786-0700a63a723f'::uuid, NULL, 'fnb', true, '6910', 'Cleaning Expense', 'expense', NULL, true, true, true, NULL, 350),
  ('f23dc995-a6c5-427d-8805-3afa770f566b'::uuid, NULL, 'fnb', true, '6911', 'Bank fee', 'expense', NULL, true, true, true, NULL, 360),
  ('805e2917-64a7-44d1-bd17-cad727ef50e9'::uuid, NULL, 'fnb', true, '6912', 'Telephone and Internet', 'expense', NULL, true, true, true, NULL, 370),
  ('7b3a7796-da32-4782-b5d3-a98be144d23c'::uuid, NULL, 'fnb', true, '6999', 'Other Expense', 'expense', NULL, true, true, true, NULL, 390),
  ('3d729d4f-5942-434a-b4bf-74be9c542620'::uuid, NULL, 'retail', false, '4012', 'Credit Card Sales', 'sales', NULL, true, false, false, NULL, 70),
  ('0df66be7-05c0-4999-9281-cb70e7e3a6b3'::uuid, NULL, 'retail', false, '4021', 'Bank interest income', 'sales', NULL, true, false, false, NULL, 100),
  ('3edfb13f-0263-4f09-91e3-63962c938266'::uuid, NULL, 'retail', false, '4022', 'Other income', 'sales', NULL, true, false, false, NULL, 110),
  ('828af7ad-d558-4e1b-b713-64a67ef6d6db'::uuid, NULL, 'retail', false, '5001', 'Purchase of inventories', 'direct_costs', NULL, true, true, true, NULL, 120),
  ('e7c18024-e7e7-4517-8fde-2271c0bad8fc'::uuid, NULL, 'retail', false, '6101', 'Rent', 'expense', NULL, true, true, true, NULL, 130),
  ('92dc9e30-041f-4dde-9f0a-0ddcc389a9c9'::uuid, NULL, 'retail', false, '6102', 'Building management fee', 'expense', NULL, true, true, true, NULL, 140),
  ('5aabcaa6-b8b2-41e9-90e7-6f5815803290'::uuid, NULL, 'retail', false, '6103', 'Government rent and rates', 'expense', NULL, true, true, true, NULL, 150),
  ('78873447-7e7c-4718-8cf3-8395c6e45510'::uuid, NULL, 'retail', false, '6104', 'Utilities', 'expense', NULL, true, true, true, NULL, 160),
  ('23692e13-0d80-45d4-8a9b-714c6de5ead7'::uuid, NULL, 'retail', false, '6201', 'Wages and Salaries', 'expense', NULL, true, true, true, NULL, 170),
  ('0c2a7b6d-8884-4256-bb37-4cbaba424b6c'::uuid, NULL, 'retail', false, '6202', 'MPF expense', 'expense', NULL, true, true, true, NULL, 180),
  ('d97315a0-dfd1-4408-af41-bb6680ab0ece'::uuid, NULL, 'retail', false, '6203', 'Employee meals', 'expense', NULL, true, true, true, NULL, 190),
  ('75705572-0776-4b0b-8813-719a94410253'::uuid, NULL, 'retail', false, '6204', 'Employee housing', 'expense', NULL, true, true, true, NULL, 200),
  ('7fd43ec0-7feb-40e9-952f-d18d74f805f1'::uuid, NULL, 'retail', false, '6205', 'Employee Benefits', 'expense', NULL, true, true, true, NULL, 210),
  ('3c51908c-e95e-4a6d-8089-4bc775c137ac'::uuid, NULL, 'retail', false, '6301', 'Professional Expense', 'expense', NULL, true, true, true, NULL, 220),
  ('42b51875-f1c6-4a64-96d0-5ecbde3e79ef'::uuid, NULL, 'retail', false, '6302', 'Marketing & Advertising', 'expense', NULL, true, true, true, NULL, 230),
  ('66b8bc21-bb4a-4812-9f97-66ebd03b8de9'::uuid, NULL, 'retail', false, '6303', 'Entertainment Expense', 'expense', NULL, true, true, true, NULL, 240),
  ('d3834e37-d7d9-4bde-ab95-98ad34e79edd'::uuid, NULL, 'retail', false, '6901', 'Supplies and Consumables', 'expense', NULL, true, true, true, NULL, 260),
  ('5818e3a6-98ab-47b8-837a-291a2616cded'::uuid, NULL, 'retail', false, '6902', 'Repairs and Maintenance', 'expense', NULL, true, true, true, NULL, 270),
  ('07596087-444d-494a-8f9c-78f768a86263'::uuid, NULL, 'retail', false, '6903', 'Freight & Courier', 'expense', NULL, true, true, true, NULL, 280),
  ('a4395148-12c0-4ddd-ac1d-2d7d6ade09ed'::uuid, NULL, 'retail', false, '6904', 'Licenses and Permits', 'expense', NULL, true, true, true, NULL, 290),
  ('b5591cdf-1efa-490b-975a-d69c6be4d090'::uuid, NULL, 'retail', false, '6905', 'Packaging expense', 'expense', NULL, true, true, true, NULL, 300),
  ('f1800435-b5b3-4d96-89c3-74e31a1959da'::uuid, NULL, 'retail', false, '6906', 'Travel expense', 'expense', NULL, true, true, true, NULL, 310),
  ('a42df972-1551-41b3-8870-469d1da4cfa7'::uuid, NULL, 'retail', false, '6907', 'Insurance expense', 'expense', NULL, true, true, true, NULL, 320),
  ('e9439e69-a7e7-4390-a18a-6e2e43e9dde6'::uuid, NULL, 'retail', false, '6908', 'Stationery and Printing', 'expense', NULL, true, true, true, NULL, 330),
  ('2e96dffe-c60e-4e9b-ada9-29bb9b4de77a'::uuid, NULL, 'retail', false, '6909', 'System and Subscription Expense', 'expense', NULL, true, true, true, NULL, 340),
  ('33fdc142-acce-48a5-93d9-8b3d5c6f3f63'::uuid, NULL, 'retail', false, '6910', 'Cleaning Expense', 'expense', NULL, true, true, true, NULL, 350),
  ('adfce86f-d3c7-458b-9c4c-2f20a9569dae'::uuid, NULL, 'retail', false, '6911', 'Bank fee', 'expense', NULL, true, true, true, NULL, 360),
  ('208f3dd5-d0bb-4ea7-8450-8a8702755974'::uuid, NULL, 'retail', false, '6912', 'Telephone and Internet', 'expense', NULL, true, true, true, NULL, 370),
  ('b6721486-f5f2-4f94-82bf-271103a7a9b6'::uuid, NULL, 'retail', false, '6999', 'Other Expense', 'expense', NULL, true, true, true, NULL, 390),
  ('ac3aeaae-c131-4c52-9e19-5541213d0e99'::uuid, NULL, 'retail', true, '4011', 'Cash Sales', 'sales', NULL, true, false, false, 'cash_sale', 60),
  ('7cee850c-1e41-45ad-a279-2c878ce3020b'::uuid, NULL, 'retail', true, '4012', 'Credit Card Sales', 'sales', NULL, true, false, false, NULL, 70),
  ('9e953a5a-0b10-4a59-af58-1a42885640ab'::uuid, NULL, 'retail', true, '4021', 'Bank interest income', 'sales', NULL, true, false, false, NULL, 100),
  ('ee81084c-5843-457c-9166-cc46515b7aac'::uuid, NULL, 'retail', true, '4022', 'Other income', 'sales', NULL, true, false, false, NULL, 110),
  ('3923ae9a-f9a2-4911-b27d-01bd20bdabe4'::uuid, NULL, 'retail', true, '5001', 'Purchase of inventories', 'direct_costs', NULL, true, true, true, NULL, 120),
  ('a11c0ef4-c3c2-42f1-b307-3ba90d2d21a0'::uuid, NULL, 'retail', true, '6101', 'Rent', 'expense', NULL, true, true, true, NULL, 130),
  ('fe0b25e1-57ae-4d7b-b69a-cfcc713a054f'::uuid, NULL, 'retail', true, '6102', 'Building management fee', 'expense', NULL, true, true, true, NULL, 140),
  ('afb38d45-201c-4070-a688-430e895050ea'::uuid, NULL, 'retail', true, '6103', 'Government rent and rates', 'expense', NULL, true, true, true, NULL, 150),
  ('53743634-fa68-49f3-894d-9738a0dbb44c'::uuid, NULL, 'retail', true, '6104', 'Utilities', 'expense', NULL, true, true, true, NULL, 160),
  ('8a1eac01-7a8c-4599-aa58-96fde7808408'::uuid, NULL, 'retail', true, '6201', 'Wages and Salaries', 'expense', NULL, true, true, true, NULL, 170),
  ('d73614cb-e169-40a2-8068-e55c2c343cb3'::uuid, NULL, 'retail', true, '6202', 'MPF expense', 'expense', NULL, true, true, true, NULL, 180),
  ('e872280c-ecdf-4198-9c59-7eefc4bdd17c'::uuid, NULL, 'retail', true, '6203', 'Employee meals', 'expense', NULL, true, true, true, NULL, 190),
  ('21904c9b-099a-499d-919a-62880124b3dc'::uuid, NULL, 'retail', true, '6204', 'Employee housing', 'expense', NULL, true, true, true, NULL, 200),
  ('1dab875b-e340-4fd3-b1e5-6a4a74398fc5'::uuid, NULL, 'retail', true, '6205', 'Employee Benefits', 'expense', NULL, true, true, true, NULL, 210),
  ('0e7aa9ad-5154-4873-8d73-8c5738549572'::uuid, NULL, 'retail', true, '6301', 'Professional Expense', 'expense', NULL, true, true, true, NULL, 220),
  ('41e76bd7-9cf4-4760-95a0-ba895d10d526'::uuid, NULL, 'retail', true, '6302', 'Marketing & Advertising', 'expense', NULL, true, true, true, NULL, 230),
  ('42415edd-b8fb-4027-9134-4429e372f009'::uuid, NULL, 'retail', true, '6303', 'Entertainment Expense', 'expense', NULL, true, true, true, NULL, 240),
  ('84aeef1e-5269-492d-b9de-c5985f0b2ecd'::uuid, NULL, 'retail', true, '6901', 'Supplies and Consumables', 'expense', NULL, true, true, true, NULL, 260),
  ('a83bb63b-24bd-450c-b9bc-32b20c050c47'::uuid, NULL, 'retail', true, '6902', 'Repairs and Maintenance', 'expense', NULL, true, true, true, NULL, 270),
  ('09e36fb6-3751-4117-a416-91d49cca7f74'::uuid, NULL, 'retail', true, '6903', 'Freight & Courier', 'expense', NULL, true, true, true, NULL, 280),
  ('3b421d8d-0980-4bbe-8d11-bdea0019f6a9'::uuid, NULL, 'retail', true, '6904', 'Licenses and Permits', 'expense', NULL, true, true, true, NULL, 290),
  ('bb0e2341-1a34-43bb-a688-8cc33573683d'::uuid, NULL, 'retail', true, '6905', 'Packaging expense', 'expense', NULL, true, true, true, NULL, 300),
  ('3691a977-6a00-4ab5-8ffc-bbb36f01eb91'::uuid, NULL, 'retail', true, '6906', 'Travel expense', 'expense', NULL, true, true, true, NULL, 310),
  ('214aadd9-fbb6-46d9-b301-88b0d29a4936'::uuid, NULL, 'retail', true, '6907', 'Insurance expense', 'expense', NULL, true, true, true, NULL, 320),
  ('fc581929-688f-4bd1-a486-5e053c35015c'::uuid, NULL, 'retail', true, '6908', 'Stationery and Printing', 'expense', NULL, true, true, true, NULL, 330),
  ('1842f945-e38c-455c-971a-5138c35f2c25'::uuid, NULL, 'retail', true, '6909', 'System and Subscription Expense', 'expense', NULL, true, true, true, NULL, 340),
  ('a41285d5-9356-4b41-82de-005daa5302fd'::uuid, NULL, 'retail', true, '6910', 'Cleaning Expense', 'expense', NULL, true, true, true, NULL, 350),
  ('3f7a4114-e669-48ab-8a3c-88f62166b8b1'::uuid, NULL, 'retail', true, '6911', 'Bank fee', 'expense', NULL, true, true, true, NULL, 360),
  ('9302badd-4402-4d92-97ec-f7fd6e8beea3'::uuid, NULL, 'retail', true, '6912', 'Telephone and Internet', 'expense', NULL, true, true, true, NULL, 370),
  ('02bb44ce-0b0d-4434-83ce-d6626b0e0967'::uuid, NULL, 'retail', true, '6999', 'Other Expense', 'expense', NULL, true, true, true, NULL, 390),
  ('2ba23e92-ed8c-4cbb-b541-53a94d71bd50'::uuid, NULL, 'service', false, '4012', 'Credit Card Sales', 'sales', NULL, true, false, false, NULL, 70),
  ('0853013d-676c-4eba-99e8-2333f79fadde'::uuid, NULL, 'service', false, '4021', 'Bank interest income', 'sales', NULL, true, false, false, NULL, 100),
  ('4b31ab38-a078-449c-ac36-269bf13f3e30'::uuid, NULL, 'service', false, '4022', 'Other income', 'sales', NULL, true, false, false, NULL, 110),
  ('3b3d524b-21d4-49e7-b6cf-57f7132f35ff'::uuid, NULL, 'service', false, '6101', 'Rent', 'expense', NULL, true, true, true, NULL, 130),
  ('8af73d73-3026-4304-a5c2-c4213f85f6a9'::uuid, NULL, 'service', false, '6102', 'Building management fee', 'expense', NULL, true, true, true, NULL, 140),
  ('bfbba5b5-3e81-411d-9558-86587dba86c6'::uuid, NULL, 'service', false, '6103', 'Government rent and rates', 'expense', NULL, true, true, true, NULL, 150),
  ('348ab49a-7f49-46f5-832e-e1b5070d8efd'::uuid, NULL, 'service', false, '6104', 'Utilities', 'expense', NULL, true, true, true, NULL, 160),
  ('8b6f2ed3-df17-4062-8f71-e0db66a7371a'::uuid, NULL, 'service', false, '6201', 'Wages and Salaries', 'expense', NULL, true, true, true, NULL, 170),
  ('19a09a70-1e3d-4058-aeb5-3d2c6a588842'::uuid, NULL, 'service', false, '6202', 'MPF expense', 'expense', NULL, true, true, true, NULL, 180),
  ('23d558cc-d327-4c82-8271-0ed88bc546a4'::uuid, NULL, 'service', false, '6203', 'Employee meals', 'expense', NULL, true, true, true, NULL, 190),
  ('dcc0ad69-dd9c-414e-8f9b-e431929d56e4'::uuid, NULL, 'service', false, '6204', 'Employee housing', 'expense', NULL, true, true, true, NULL, 200),
  ('ca1a77f9-03e9-498c-b8f8-c80f6def920c'::uuid, NULL, 'service', false, '6205', 'Employee Benefits', 'expense', NULL, true, true, true, NULL, 210),
  ('ac63984e-fc64-4579-96a6-816b3898598b'::uuid, NULL, 'service', false, '6301', 'Professional Expense', 'expense', NULL, true, true, true, NULL, 220),
  ('c73608eb-e452-4fd8-8f58-763b915d2ca9'::uuid, NULL, 'service', false, '6302', 'Marketing & Advertising', 'expense', NULL, true, true, true, NULL, 230),
  ('0b2c2b29-3a0f-4651-92ff-b12b2a0e1d29'::uuid, NULL, 'service', false, '6303', 'Entertainment Expense', 'expense', NULL, true, true, true, NULL, 240),
  ('125542d5-3769-48fd-845a-dfa348047c63'::uuid, NULL, 'service', false, '6901', 'Supplies and Consumables', 'expense', NULL, true, true, true, NULL, 260),
  ('40003722-47d8-4aa8-8385-e18a71827aab'::uuid, NULL, 'service', false, '6902', 'Repairs and Maintenance', 'expense', NULL, true, true, true, NULL, 270),
  ('e789de48-01ef-40dc-9ddc-2d66a9dce716'::uuid, NULL, 'service', false, '6903', 'Freight & Courier', 'expense', NULL, true, true, true, NULL, 280),
  ('e2abcbbb-3963-4318-b2e6-5513de7d5adb'::uuid, NULL, 'service', false, '6904', 'Licenses and Permits', 'expense', NULL, true, true, true, NULL, 290),
  ('60bbace7-5a01-4270-a3ce-a791f110b858'::uuid, NULL, 'service', false, '6906', 'Travel expense', 'expense', NULL, true, true, true, NULL, 310),
  ('0e866192-40b3-4079-b7bd-9f64d638ddb1'::uuid, NULL, 'service', false, '6907', 'Insurance expense', 'expense', NULL, true, true, true, NULL, 320),
  ('aead9615-f280-49d7-8e44-14b2de6b5960'::uuid, NULL, 'service', false, '6908', 'Stationery and Printing', 'expense', NULL, true, true, true, NULL, 330),
  ('2798c1a2-e73c-4a2a-bd60-66f8070529d1'::uuid, NULL, 'service', false, '6909', 'System and Subscription Expense', 'expense', NULL, true, true, true, NULL, 340),
  ('132d06bc-e9d7-4ce4-8956-448d8aa22bef'::uuid, NULL, 'service', false, '6910', 'Cleaning Expense', 'expense', NULL, true, true, true, NULL, 350),
  ('9c6a79fa-ffbc-473f-9cf2-92da5937e8d1'::uuid, NULL, 'service', false, '6911', 'Bank fee', 'expense', NULL, true, true, true, NULL, 360),
  ('ca7ffa3c-f920-4050-b35d-a4dbdc82b713'::uuid, NULL, 'service', false, '6912', 'Telephone and Internet', 'expense', NULL, true, true, true, NULL, 370),
  ('fb7da24c-c949-4414-9529-1a71113cfea7'::uuid, NULL, 'service', false, '6999', 'Other Expense', 'expense', NULL, true, true, true, NULL, 390),
  ('02810a85-11d7-4a88-9e6c-cd89b4b799f1'::uuid, NULL, 'service', true, '4011', 'Cash Sales', 'sales', NULL, true, false, false, 'cash_sale', 60),
  ('6e2c07cc-855c-450a-8e63-58e69680176d'::uuid, NULL, 'service', true, '4012', 'Credit Card Sales', 'sales', NULL, true, false, false, NULL, 70),
  ('ed2cd844-55ab-4be1-aa9a-b4bdfe2ad452'::uuid, NULL, 'service', true, '4021', 'Bank interest income', 'sales', NULL, true, false, false, NULL, 100),
  ('efcfff41-485f-455a-be3c-28bc4e07bdee'::uuid, NULL, 'service', true, '4022', 'Other income', 'sales', NULL, true, false, false, NULL, 110),
  ('dcbd8ea6-874d-4569-9501-3f39fa69d88e'::uuid, NULL, 'service', true, '6101', 'Rent', 'expense', NULL, true, true, true, NULL, 130),
  ('088887e8-0b4e-4f88-b501-7cb3c96c6251'::uuid, NULL, 'service', true, '6102', 'Building management fee', 'expense', NULL, true, true, true, NULL, 140),
  ('fb0b82d6-b2bd-48cd-8cea-dc97c48f71ae'::uuid, NULL, 'service', true, '6103', 'Government rent and rates', 'expense', NULL, true, true, true, NULL, 150),
  ('48705640-bcce-434f-a03e-a17086f1471d'::uuid, NULL, 'service', true, '6104', 'Utilities', 'expense', NULL, true, true, true, NULL, 160),
  ('ac03eec2-0225-41ff-96e8-4a814e0c0ba9'::uuid, NULL, 'service', true, '6201', 'Wages and Salaries', 'expense', NULL, true, true, true, NULL, 170),
  ('99e427a4-baf6-441e-8497-c99154c00de1'::uuid, NULL, 'service', true, '6202', 'MPF expense', 'expense', NULL, true, true, true, NULL, 180),
  ('623d1fd3-4a37-402e-9a51-0dd27042661c'::uuid, NULL, 'service', true, '6203', 'Employee meals', 'expense', NULL, true, true, true, NULL, 190),
  ('667150b7-0f08-4964-b9ff-67da90f7d4e3'::uuid, NULL, 'service', true, '6204', 'Employee housing', 'expense', NULL, true, true, true, NULL, 200),
  ('03d57ee3-afa5-49a4-b55f-27cfc808102f'::uuid, NULL, 'service', true, '6205', 'Employee Benefits', 'expense', NULL, true, true, true, NULL, 210),
  ('5746c31b-33f1-49dd-a779-62d88694e85d'::uuid, NULL, 'service', true, '6301', 'Professional Expense', 'expense', NULL, true, true, true, NULL, 220),
  ('39cb25a5-e4ed-4020-83b4-40d063567ec7'::uuid, NULL, 'service', true, '6302', 'Marketing & Advertising', 'expense', NULL, true, true, true, NULL, 230),
  ('d839e1b7-fd03-40fd-ac53-333d8ed4499b'::uuid, NULL, 'service', true, '6303', 'Entertainment Expense', 'expense', NULL, true, true, true, NULL, 240),
  ('02719e6f-4f56-449f-9a6e-ec3122dc9dfd'::uuid, NULL, 'service', true, '6901', 'Supplies and Consumables', 'expense', NULL, true, true, true, NULL, 260),
  ('29a58615-ab31-4764-b010-8142ad1d1730'::uuid, NULL, 'service', true, '6902', 'Repairs and Maintenance', 'expense', NULL, true, true, true, NULL, 270),
  ('22c3a0fc-8922-486c-88db-054ec3d616f2'::uuid, NULL, 'service', true, '6903', 'Freight & Courier', 'expense', NULL, true, true, true, NULL, 280),
  ('2f5c99db-f471-4039-acd0-20b8c69a2f1c'::uuid, NULL, 'service', true, '6904', 'Licenses and Permits', 'expense', NULL, true, true, true, NULL, 290),
  ('fe18b799-5897-4f30-a50c-559c43406ec9'::uuid, NULL, 'service', true, '6906', 'Travel expense', 'expense', NULL, true, true, true, NULL, 310),
  ('5b73348c-6ca2-4af5-9808-04f698e975ce'::uuid, NULL, 'service', true, '6907', 'Insurance expense', 'expense', NULL, true, true, true, NULL, 320),
  ('dc30ed74-d517-4187-8472-f3a47ab21272'::uuid, NULL, 'service', true, '6908', 'Stationery and Printing', 'expense', NULL, true, true, true, NULL, 330),
  ('564e2652-48d4-44e3-9da4-2e6827f9d297'::uuid, NULL, 'service', true, '6909', 'System and Subscription Expense', 'expense', NULL, true, true, true, NULL, 340),
  ('d72d4937-fabd-43b4-b791-ebf4f466f512'::uuid, NULL, 'service', true, '6910', 'Cleaning Expense', 'expense', NULL, true, true, true, NULL, 350),
  ('1068cc27-330c-439a-bbc4-c8c69f35a56e'::uuid, NULL, 'service', true, '6911', 'Bank fee', 'expense', NULL, true, true, true, NULL, 360),
  ('ca275423-0f64-4344-b9b0-8b8006e6bf42'::uuid, NULL, 'service', true, '6912', 'Telephone and Internet', 'expense', NULL, true, true, true, NULL, 370),
  ('3ce4b9ee-785e-4aa7-9006-10365e9fa753'::uuid, NULL, 'service', true, '6999', 'Other Expense', 'expense', NULL, true, true, true, NULL, 390),
  ('f7c308b4-4e7a-4035-b5e0-6d7b54c13bed'::uuid, NULL, 'general', false, '4012', 'Credit Card Sales', 'sales', NULL, true, false, false, NULL, 70),
  ('0aae804a-9d6e-4b9b-ac92-ba8566593ee8'::uuid, NULL, 'general', false, '4014', 'Sales - others (e.g. online sales)', 'sales', NULL, true, false, false, NULL, 90),
  ('72246b0f-dc53-48a8-8fd1-d09861747d49'::uuid, NULL, 'general', false, '4021', 'Bank interest income', 'sales', NULL, true, false, false, NULL, 100),
  ('db59f4a5-b2a7-469b-bce3-dd87844a0d41'::uuid, NULL, 'general', false, '4022', 'Other income', 'sales', NULL, true, false, false, NULL, 110),
  ('60f13c8d-8109-44cd-8b25-9840d8893b7f'::uuid, NULL, 'general', false, '5001', 'Purchase of inventories', 'direct_costs', NULL, true, true, true, NULL, 120),
  ('8b29a7e3-c6d5-4bde-b136-e2952a986509'::uuid, NULL, 'general', false, '6101', 'Rent', 'expense', NULL, true, true, true, NULL, 130),
  ('89c79a6b-5288-44d3-8efa-5fd12ab89732'::uuid, NULL, 'general', false, '6102', 'Building management fee', 'expense', NULL, true, true, true, NULL, 140),
  ('25f74614-ac71-421c-b374-dfa57dc0b1ce'::uuid, NULL, 'general', false, '6103', 'Government rent and rates', 'expense', NULL, true, true, true, NULL, 150),
  ('4db47767-07c6-4681-9a0d-f9cdb9ec35c3'::uuid, NULL, 'general', false, '6104', 'Utilities', 'expense', NULL, true, true, true, NULL, 160),
  ('8d04e1d0-6760-42f0-8119-4459569040a6'::uuid, NULL, 'general', false, '6201', 'Wages and Salaries', 'expense', NULL, true, true, true, NULL, 170),
  ('e3e8236b-1e8a-4bc0-b863-3bf1c2f741ac'::uuid, NULL, 'general', false, '6202', 'MPF expense', 'expense', NULL, true, true, true, NULL, 180),
  ('e0658945-f1fa-4c81-9faa-043fd90048d4'::uuid, NULL, 'general', false, '6203', 'Employee meals', 'expense', NULL, true, true, true, NULL, 190),
  ('f4f738f0-c527-48de-becb-149d70063852'::uuid, NULL, 'general', false, '6204', 'Employee housing', 'expense', NULL, true, true, true, NULL, 200),
  ('95c6d7cd-addd-450f-b6b4-12d70a98dff1'::uuid, NULL, 'general', false, '6205', 'Employee Benefits', 'expense', NULL, true, true, true, NULL, 210),
  ('7fe7ac7d-c22d-4d40-8e1d-f77c4d672fee'::uuid, NULL, 'general', false, '6301', 'Professional Expense', 'expense', NULL, true, true, true, NULL, 220),
  ('a09203d9-e075-4ab9-be78-bd5db4f80ac6'::uuid, NULL, 'general', false, '6302', 'Marketing & Advertising', 'expense', NULL, true, true, true, NULL, 230),
  ('731a5eff-9bd9-4a59-9acf-5615a2258b69'::uuid, NULL, 'general', false, '6303', 'Entertainment Expense', 'expense', NULL, true, true, true, NULL, 240),
  ('649e27e8-d53b-4a14-a430-aaeef626ff2b'::uuid, NULL, 'general', false, '6901', 'Supplies and Consumables', 'expense', NULL, true, true, true, NULL, 260),
  ('ced59be0-7aa7-4922-a546-8875438071e9'::uuid, NULL, 'general', false, '6902', 'Repairs and Maintenance', 'expense', NULL, true, true, true, NULL, 270),
  ('d8508f95-e668-47ee-9ba0-285bf8e9e95e'::uuid, NULL, 'general', false, '6903', 'Freight & Courier', 'expense', NULL, true, true, true, NULL, 280),
  ('25be3341-1c27-4b04-8443-33493486aeb6'::uuid, NULL, 'general', false, '6904', 'Licenses and Permits', 'expense', NULL, true, true, true, NULL, 290),
  ('89f4a7bc-11d0-4f02-a47e-314b1d9b082d'::uuid, NULL, 'general', false, '6906', 'Travel expense', 'expense', NULL, true, true, true, NULL, 310),
  ('cf36f3f9-96ce-4502-98cd-6914153ced99'::uuid, NULL, 'general', false, '6907', 'Insurance expense', 'expense', NULL, true, true, true, NULL, 320),
  ('8f7ec148-6ef6-44d9-b480-983fb88b4fbe'::uuid, NULL, 'general', false, '6908', 'Stationery and Printing', 'expense', NULL, true, true, true, NULL, 330),
  ('76231a24-97af-430e-b99b-8bcdb42335f6'::uuid, NULL, 'general', false, '6909', 'System and Subscription Expense', 'expense', NULL, true, true, true, NULL, 340),
  ('db7ccd7b-1448-477f-8082-fc654de9473f'::uuid, NULL, 'general', false, '6910', 'Cleaning Expense', 'expense', NULL, true, true, true, NULL, 350),
  ('3d254901-f7a3-4aa9-bab3-44a6f3f61500'::uuid, NULL, 'general', false, '6911', 'Bank fee', 'expense', NULL, true, true, true, NULL, 360),
  ('dd4a4c4e-b182-4b81-81c0-5d882de8b7da'::uuid, NULL, 'general', false, '6912', 'Telephone and Internet', 'expense', NULL, true, true, true, NULL, 370),
  ('f478d259-3e8e-4edd-ab5d-4b3fbc0f09c2'::uuid, NULL, 'general', false, '6999', 'Other Expense', 'expense', NULL, true, true, true, NULL, 390),
  ('b26109c5-5fcc-4191-b192-d3fdc21effc4'::uuid, NULL, 'general', true, '4011', 'Cash Sales', 'sales', NULL, true, false, false, 'cash_sale', 60),
  ('fbb8790f-f2e2-4e45-86ac-3d8b8d94170d'::uuid, NULL, 'general', true, '4012', 'Credit Card Sales', 'sales', NULL, true, false, false, NULL, 70),
  ('71d28f15-9faf-464a-ba80-f3971bca7434'::uuid, NULL, 'general', true, '4014', 'Sales - others (e.g. online sales)', 'sales', NULL, true, false, false, NULL, 90),
  ('e3f3eaed-f231-49e4-8108-50acdb5fae74'::uuid, NULL, 'general', true, '4021', 'Bank interest income', 'sales', NULL, true, false, false, NULL, 100),
  ('07ec88eb-5c5b-42e7-9ac3-6a53592aac6a'::uuid, NULL, 'general', true, '4022', 'Other income', 'sales', NULL, true, false, false, NULL, 110),
  ('e534128f-c144-4f79-88fb-9ef6a074cddf'::uuid, NULL, 'general', true, '5001', 'Purchase of inventories', 'direct_costs', NULL, true, true, true, NULL, 120),
  ('42a7269b-a974-4558-80da-421ffa76eb52'::uuid, NULL, 'general', true, '6101', 'Rent', 'expense', NULL, true, true, true, NULL, 130),
  ('9ecae2b3-db19-491e-b321-abbe7f7bf35f'::uuid, NULL, 'general', true, '6102', 'Building management fee', 'expense', NULL, true, true, true, NULL, 140),
  ('2c8fe8d7-d268-4b4c-9f5a-5c172d121546'::uuid, NULL, 'general', true, '6103', 'Government rent and rates', 'expense', NULL, true, true, true, NULL, 150),
  ('a98690d9-483b-44cc-bef8-c15f0679ecbd'::uuid, NULL, 'general', true, '6104', 'Utilities', 'expense', NULL, true, true, true, NULL, 160),
  ('f75dc958-6206-4779-a336-1aa749863630'::uuid, NULL, 'general', true, '6201', 'Wages and Salaries', 'expense', NULL, true, true, true, NULL, 170),
  ('1f24d115-86b0-4941-84f9-67c3f3488e60'::uuid, NULL, 'general', true, '6202', 'MPF expense', 'expense', NULL, true, true, true, NULL, 180),
  ('d9b815a6-19b9-4e1a-a02f-6e04434b2fce'::uuid, NULL, 'general', true, '6203', 'Employee meals', 'expense', NULL, true, true, true, NULL, 190),
  ('745644c2-0b61-4af9-bac1-162d669e8de6'::uuid, NULL, 'general', true, '6204', 'Employee housing', 'expense', NULL, true, true, true, NULL, 200),
  ('eb8034c8-0198-40f4-a152-e9506ad8c406'::uuid, NULL, 'general', true, '6205', 'Employee Benefits', 'expense', NULL, true, true, true, NULL, 210),
  ('1ab3fcfc-0d84-41c8-9bd9-3e16d71263e4'::uuid, NULL, 'general', true, '6301', 'Professional Expense', 'expense', NULL, true, true, true, NULL, 220),
  ('4f0ca48c-2f31-47b7-9e27-554cef55d162'::uuid, NULL, 'general', true, '6302', 'Marketing & Advertising', 'expense', NULL, true, true, true, NULL, 230),
  ('aac7858a-12c1-4b04-a3ea-6b68fdf9ca74'::uuid, NULL, 'general', true, '6303', 'Entertainment Expense', 'expense', NULL, true, true, true, NULL, 240),
  ('95a8179f-1102-442e-8871-e9b282575215'::uuid, NULL, 'general', true, '6901', 'Supplies and Consumables', 'expense', NULL, true, true, true, NULL, 260),
  ('ee8601c9-5ccd-4fa8-875a-7650bd56d1db'::uuid, NULL, 'general', true, '6902', 'Repairs and Maintenance', 'expense', NULL, true, true, true, NULL, 270),
  ('a5ee06be-5103-478a-a278-37bf6f26a610'::uuid, NULL, 'general', true, '6903', 'Freight & Courier', 'expense', NULL, true, true, true, NULL, 280),
  ('ae1d7a65-d47a-4bfa-af0f-70cf23151ad5'::uuid, NULL, 'general', true, '6904', 'Licenses and Permits', 'expense', NULL, true, true, true, NULL, 290),
  ('c218b585-46e7-4d5f-b381-77d4b090243f'::uuid, NULL, 'general', true, '6906', 'Travel expense', 'expense', NULL, true, true, true, NULL, 310),
  ('5648b573-7c8d-4fe2-970d-929a7a60845e'::uuid, NULL, 'general', true, '6907', 'Insurance expense', 'expense', NULL, true, true, true, NULL, 320),
  ('ed3a120d-6184-4cdd-b997-cd36e1a8a5de'::uuid, NULL, 'general', true, '6908', 'Stationery and Printing', 'expense', NULL, true, true, true, NULL, 330),
  ('a8ec20c8-e24a-4e36-907e-bec9e55bde67'::uuid, NULL, 'general', true, '6909', 'System and Subscription Expense', 'expense', NULL, true, true, true, NULL, 340),
  ('ceb09661-097a-446f-b940-1445fd8713a8'::uuid, NULL, 'general', true, '6910', 'Cleaning Expense', 'expense', NULL, true, true, true, NULL, 350),
  ('1c34c2be-15a9-43d8-9135-52896f1a7ef9'::uuid, NULL, 'general', true, '6911', 'Bank fee', 'expense', NULL, true, true, true, NULL, 360),
  ('f1ace5ea-8ac8-4381-98f9-e595dbdbfa55'::uuid, NULL, 'general', true, '6912', 'Telephone and Internet', 'expense', NULL, true, true, true, NULL, 370),
  ('85ae9c84-878e-4a52-9979-61fa7a3bb3b6'::uuid, NULL, 'general', true, '6999', 'Other Expense', 'expense', NULL, true, true, true, NULL, 390)
ON CONFLICT DO NOTHING;

-- --------------------------------------------------------------------------
-- The price catalogue.
--
-- `amount` is an INTEGER in the minor unit of `currency` - 28000 is HKD 280.00, not 28,000.
-- `code` is the module combination the plan covers, in module codes, sorted and joined by `+`:
-- a company on both modules is billed the combined plan, which is why
-- `PAYMENT_REQUEST+PETTY_CASH` is cheaper than the two singles together.
--
-- THE PLAN WORD BILL IS GONE (2026-11-03, schema item 20 reversed). Until then the rows said
-- `BILL` / `BILL+PETTY_CASH` while the module code said PAYMENT_REQUEST. The rows were renamed
-- by hand in each database, checked with a SELECT before and after (no migration records it):
-- local `postgres` and `pettycashv3_data`, Supabase `development` and `pettycashv3`. A database
-- still holding BILL rows must be renamed, not re-seeded: ON CONFLICT (code) would add the new
-- rows beside the old ones.
-- --------------------------------------------------------------------------
INSERT INTO pettycashv3.billing_plan (code, display_name, amount, currency, interval_months, is_active)
VALUES
  ('PETTY_CASH',                 'Petty Cash',      28000, 'HKD', 1, TRUE),
  ('PAYMENT_REQUEST',            'Payment Request', 28000, 'HKD', 1, TRUE),
  ('PAYMENT_REQUEST+PETTY_CASH', 'Super Minty',     40000, 'HKD', 1, TRUE)
ON CONFLICT (code) DO NOTHING;

-- --------------------------------------------------------------------------
-- The policy row. One row, ever: `ck_billing_policy_singleton` is CHECK (id = 1).
--
--   trial_days               a module's free trial, in days
--   paid_cancel_access_days  access kept after a PAID subscription is cancelled
--   past_due_window_days     how long an unpaid subscription stays past_due before access goes
--                            (CHECK >= 3). 15 (owner, 2026-12-15; 7 from 2026-12-12 to then). The
--                            General Terms' section 7 ("may suspend" after seven days) is
--                            unchanged: it permits suspending later
--   retry_offsets_days       the dunning ladder, in days after the invoice: days 1, 4, 7, 10 and
--                            13. The last retry must leave two days inside the window
--                            (policy.MIN_SETTLE_GAP_DAYS) or the API falls back to its defaults.
--
-- Every value below is also the column's DEFAULT in 01_schema_rebased.sql. They are written out
-- anyway, because this file is meant to be the readable record of what the numbers are.
-- --------------------------------------------------------------------------
INSERT INTO pettycashv3.billing_policy
  (id, trial_days, paid_cancel_access_days, past_due_window_days, retry_offsets_days, updated_by)
VALUES
  (1, 30, 30, 15, '1,4,7,10,13', 'seed_catalogue.sql')
ON CONFLICT (id) DO NOTHING;

-- --------------------------------------------------------------------------
-- The AI readers' policy row (owner, 2026-11-18). One row, ever: `ck_ai_policy_singleton`.
--
--   primary_model  the model every read tries first
--   backup_model   tried once when the first errors, times out or is rate-limited (NULL = none)
--   cycle_hkd      each company's AI allowance in HKD with its subscription (the user, 2026-12-02):
--                  one for its module trial, then one each billing period while it pays, the first
--                  prorated like billing. HKD 20, never billed to the company. NULL = none.
--   hkd_per_usd    a read's USD cost to the HKD it is charged (Google's rate for the HKD billing
--                  account, 7.8455, checked 2026-11-26).
--   user_reads_per_minute   one person's answered reads in any rolling minute, receipts and
--                  invoices together, every company (the user, 2026-12-02: 10). NULL = no cap.
--   receipt_reader_on, invoice_reader_on   Petty Cash's receipt reader and Payment Request's
--                  invoice reader switched on (owner, 2026-11-20; a reader ships dark otherwise)
--   timeout_s, max_output_tokens, thinking_level, max_file_mb   each model call's limit, the
--                  reply's token budget (thinking included), how hard it thinks, the largest
--                  document read. Every read runs on Vertex AI's global endpoint (owner,
--                  2026-11-23: no region setting).
--   model_prices   each model's Vertex AI list price, USD per 1M tokens (the user, 2026-11-24;
--                  global endpoint, standard tier, checked 2026-11-24) - what ai_read.estimated_cost
--                  is worked out from. Every model the policy names must have one.
-- --------------------------------------------------------------------------
INSERT INTO pettycashv3.ai_policy (id, primary_model, backup_model,
                                  receipt_reader_on, invoice_reader_on, timeout_s, max_output_tokens,
                                  thinking_level, max_file_mb, model_prices, cycle_hkd, hkd_per_usd,
                                  user_reads_per_minute, updated_by)
VALUES
  (1, 'gemini-3.5-flash-lite', NULL, true, true, 25, 4096, 'low', 10,
   '{"gemini-3.5-flash-lite": {"input": 0.30, "output": 2.50, "cached_input": 0.03},
     "gemini-3.5-flash": {"input": 1.50, "output": 9.00, "cached_input": 0.15}}',
   20, 7.8455, 10, 'seed_catalogue.sql')
ON CONFLICT (id) DO NOTHING;

COMMIT;

-- --------------------------------------------------------------------------
-- What is now there. `manage.py plans list` in minty-subscription-api prints the same catalogue
-- from the application's side, and is the quickest proof a service reaches this database.
-- --------------------------------------------------------------------------
SELECT code, display_name, amount, currency, interval_months, is_active
  FROM pettycashv3.billing_plan
 ORDER BY code;

SELECT id, trial_days, paid_cancel_access_days, past_due_window_days, retry_offsets_days
  FROM pettycashv3.billing_policy;

SELECT id, primary_model, backup_model, cycle_hkd, hkd_per_usd
  FROM pettycashv3.ai_policy;

SELECT t.name AS seeded_table, t.n AS row_count
  FROM (VALUES
    ('currency_info',    (SELECT count(*) FROM pettycashv3.currency_info)),
    ('country_info',     (SELECT count(*) FROM pettycashv3.country_info)),
    ('cash_info',        (SELECT count(*) FROM pettycashv3.cash_info)),
    ('role',             (SELECT count(*) FROM pettycashv3.role)),
    ('entity_function',  (SELECT count(*) FROM pettycashv3.entity_function)),
    ('sale_info',        (SELECT count(*) FROM pettycashv3.sale_info WHERE entity_id IS NULL)),
    ('account_template', (SELECT count(*) FROM pettycashv3.account_template))
  ) AS t (name, n);
