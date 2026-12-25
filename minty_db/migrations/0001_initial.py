"""The whole schema as one migration.

The DATABASE half runs the reviewed file, minty_db/schema/01_schema_rebased.sql (RunSchemaFile);
the STATE half is every model, so Django's picture matches what the file built. An existing
database is baselined (`python -m minty_db migrate --baseline` records this without running it).
From 0002 on, migrations are ordinary Django operations.

2026-12-22 (the user): 0002 on each run one patch from minty_db/schema/patches/ (RunPatch), so the
"0001 stays the only migration" notes below are history. This STATE half still carries every model.
One migration per live patch: 0002_release_2026_12_23 is the 23 Dec production patch.

v0.2 and v0.3 (2026-10-30) regenerated the STATE half only: the unique rules, reverse names,
ordering and Django-only relations the models gained change nothing in a database that has 0001.

v0.4 (2026-11-03): the three Xero unique keys (uq_eax_account, uq_ebax_entity_xero_account,
uq_xcs_entity_contact) are in the schema file, so a fresh build has them. 0001 stays the only
migration until the owner says otherwise: a database already recorded at 0001 gets them from
the hand-run patch minty_db/schema/patches/2026-11-03_xero_unique_keys.sql.

v0.5 (2026-11-10): Xero optional, EXPAND - the schema file's last section (the Xero copies
xero_account/xero_contact, account_module, the two change logs, account_match_draft,
account_template, and Minty's own columns beside the Xero ones on account_info, xero_contact_sync,
entities, bill, bill_line and report_expense). Schema changes stay baseline (owner, 2026-11-10):
a database already at 0001 gets it from patches/2026-11-10_xero_optional_expand.sql (the way back
is its _down.sql); the STATE half gained the same models. Also v0.5: entities.archived_at and
archived_by_user_id (archiving a company, owner 2026-11-10; patches/2026-11-10_entity_archived.sql),
and the client tracker's fifteen-column view with no archived company (patches/2026-11-10_tracker_view.sql).

v0.9 (2026-11-13): entities.subscriber_user_id - who holds a company's subscription (owner: its
creator at first, moved by a handover, mirrors the payer once billing is confirmed; NULL = not
assigned). A database already at 0001 gets it from patches/2026-11-13_entity_subscriber.sql.

v0.10 (2026-11-16): uq_entities_connected_xero_org - one Xero organisation, at most one company
that is not disconnected (the database half of accounts-api's connect check; a disconnected company
keeps its organisation and is never counted). A database already at 0001 gets it from
patches/2026-11-16_entity_one_connected_org.sql.

v0.11 (2026-11-17): entities.sells_electronic and sells_delivery - Accounting Setup's Electronic
Payment and Delivery sales accounts ticked or not (NULL = not chosen, the business type decides).
A database already at 0001 gets them from patches/2026-11-17_entity_sales_ticks.sql.

v0.12 (2026-11-17): entity_pettycash_settings.electronic_sale_account_id and
delivery_sale_account_id - Sales - Electronic Payment's and Sales - Delivery's account codes, as
cash_sale_account_id is Sales - Cash's. A database already at 0001 gets them from
patches/2026-11-17_sales_account_codes.sql.

v0.13 (2026-11-18): ai_policy (one row: the AI readers' models, the one-time default grant and extra
caps), ai_grant (each company's AI allowances) and ai_read (one row per AI read, charged to a
grant). A database already at 0001 gets them from patches/2026-11-18_ai_policy_and_reads.sql.

v0.14 (2026-11-19): minty_merge and minty_merge_record (each merge of two accounts or two contacts,
and every record it moved), and report.edit_version / saved_by_user_id (a step save from an older
version is refused). A database already at 0001 gets them from patches/2026-11-19_merges_and_report_version.sql.
Also v0.14: report_expense and bill gain original_currency, original_amount, exchange_rate,
exchange_rate_date, exchange_rate_basis and exchange_rate_source (how an AI-read amount in another
currency was converted), from patches/2026-11-19_exchange_rate.sql.

v0.15 (2026-11-20): ai_policy gains receipt_reader_on, invoice_reader_on, timeout_s,
max_output_tokens, thinking_level, max_file_mb and location - the AI readers' settings, once each
service's environment. A database already at 0001 gets them from patches/2026-11-20_ai_reader_settings.sql.

v0.16 (2026-11-20): ai_grant gains ended_at and ended_by (a superuser ended the grant early: when,
and who). A database already at 0001 gets them from patches/2026-11-20_ai_grant_ended.sql.

v0.17 (2026-11-23): account_code_from_xero reads any Xero code longer than 10 characters as a name
(account_info.code empty), not only a bank account's - a non-bank account named in its code made a
Xero connect fail. No model changes. A database already at 0001 gets it from
patches/2026-11-23_long_xero_codes.sql. Also v0.17 (owner, 2026-11-23: "no need for setting region"):
ai_policy.location and ck_ai_policy_location go - every AI read runs on Vertex AI's global endpoint
(minty-shared v0.12). The STATE half lost the field. A database already at 0001 loses them from
patches/2026-11-23_drop_ai_policy_location.sql.

v0.18 (2026-11-24, the user): Xero matching without merging - one Minty account per Xero account in
account_match_draft (uq_account_match_draft_xero; the STATE half's xero_account is one-to-one);
contact_match_draft, the matching screen's contacts step (each supplier's Xero contact or "new in
Xero", each daily-closing contact still to choose); and trg_account_info_fill fills account_info.code
from Xero's code only while it is empty (Minty Code + Xero Code). A database already at 0001 gets them
from patches/2026-11-24_strict_matching.sql.

v0.19 (2026-11-24, the user): ai_policy.model_prices - each model's Vertex AI list price (USD per 1M
tokens: input, output, cached_input), what every read's estimated cost is worked out from, with
ck_ai_policy_prices (a policy names no model without a price). A database already at 0001 gets it
from patches/2026-11-24_ai_model_prices.sql.

v0.20 (2026-11-26, the user): entity_pettycash_settings.opening_skipped_at - onboarding's "Skip for
now" on the Opening Balance step; the balance stays not set (NULL, never 0) and the first petty cash
report asks for it. entity_setup_summary ends with it. A database already at 0001 gets it from
patches/2026-11-26_opening_skipped_at.sql.

v0.21 (2026-11-27, the user): account_info.minty_changed_at and xero_contact_sync.minty_changed_at -
changed in Minty while Xero was off. A disconnected company is Minty-only, its linked accounts and
contacts edited there; a reconnect then opens the matching for them and Finish clears the mark. A
database already at 0001 gets them from patches/2026-11-27_minty_changed_at.sql.

v0.22 (2026-11-27, the user): the AI allowance follows the subscription - ai_grant's source gains
'trial' (one 30-day AI trial per company, uq_ai_grant_one_trial) and 'cycle' (one grant per billing
period, uq_ai_grant_cycle on its end), and ai_policy gains cycle_tokens (a period's tokens). A
database already at 0001 gets them from patches/2026-11-27_ai_grant_cycles.sql.

v0.23 (2026-12-02, the user): the AI allowance in Hong Kong dollars - ai_grant.hkd_total and the
'credit' source, ai_read.cost_hkd (a read's cost in HKD, fixed when it finishes), ai_policy.cycle_hkd
(the HKD a module trial or billing period brings) and ai_policy.hkd_per_usd. A database already at
0001 gets them from patches/2026-12-02_ai_hkd_allowance.sql.
Also: ai_policy.user_reads_per_minute (one person's AI reads a minute, default 10) and the index
idx_ai_read_user_created, from patches/2026-12-02_ai_user_rate.sql.

v0.24 (2026-12-03, the user): ai_policy loses default_grant and cycle_tokens (unread since
minty-shared v0.31) and limit_rules (extra caps over every company, never set). A database already
at 0001 drops them with patches/2026-12-03_ai_policy_retired_columns.sql.

Also v0.23 (2026-12-02, the T&C rework on Daily Minty, slice 2): terms_consent.document - which
document was accepted (terms, privacy, beta_transition; uq_terms_consent_user_document_version, one
row per person, document and version, replaces uq_terms_consent_user_version) - user.beta_account
(the accounts the cutover load brings from the live backup) and marketing_consent (every marketing
choice). A database already at 0001 gets them from patches/2026-12-02_legal_documents_marketing.sql.
v0.25 (2026-12-07, the owner): report.deposit_correction - the cash the till holds beyond its
counted notes because the day's deposit was corrected after submit (signed; NULL = never
corrected). A database already at 0001 gets it from patches/2026-12-07_report_deposit_correction.sql.
v0.26 (2026-12-08, the owner): entity_view - when each person last opened each company (Select
Company's "Last viewed" sort), one row per person and company. A database already at 0001 gets it
from patches/2026-12-08_entity_view.sql.
v0.28 (2026-12-09, the owner): several Minty accounts may share one Xero account (never merged; a
Xero BANK account still takes one, in accounts-api) - uq_account_entity_xero,
uq_account_active_xero_link and uq_account_match_draft_xero become plain indexes; xero_matching
gains 'chart_replaced'. A database already at 0001 gets it from
patches/2026-12-09_many_accounts_one_xero_account.sql.
v0.29 (2026-12-11, the owner): per-module trial activation - entity_module_subscription.confirmed_at
(only a confirmed trial converts) - and entity_billing_consent as an append-only per-module history
(function_code, action, actor_user_id, plan_id, amount, currency; the (entity, payer) unique key
goes, the old company rows stay as history). A database already at 0001 gets it from
patches/2026-12-11_per_module_consent.sql; its data half (the reviewed backfill) from
patches/2026-12-11_per_module_consent_backfill.sql. The same v0.29 patch makes
entity_billing_consent append-only in the database (trg_ebcon_append_only) and lets
subscription_audit_log.payer_user_id be NULL (a trial nobody activated is audited too).
Also v0.29 (2026-12-12, the user): pettycash_settings_history - who changed the Petty Cash start
date or opening balance, when, old -> new. A database already at 0001 gets it from
patches/2026-12-12_pettycash_settings_history.sql.
v0.30 (2026-12-12, the owner): subscription_arrears - the unpaid days of a paid module whose
past-due window ran out, per company and module, owed until it is reactivated. A database
already at 0001 gets it from patches/2026-12-12_subscription_arrears.sql.
v0.32 (2026-12-12, the owner): invite + transfer in one step - subscription_transfer.invitation_id
(the admin invitation sent with the offer) and to_user_id NULL while the offer waits on it
(ck_st_recipient). A database already at 0001 gets it from
patches/2026-12-12_transfer_invitation.sql.
v0.34 (2026-12-21, the owner): notice_dismissal - a pop-up a person closed (first use: the
trial-ending reminder, one row per checkpoint), unique per person and notice key. A database
already at 0001 gets it from patches/2026-12-21_notice_dismissal.sql.
v0.35 (2026-12-21, the user): entity_pettycash_settings.cash_addition_bank_account_id - the bank a
company cash addition comes from, apart from the deposit bank. A database already at 0001 gets it
(each company's deposit bank copied in) from patches/2026-12-21_cash_addition_bank.sql.
v0.37 (2026-12-21, the user): business_type gains 'other' ("None of these") and
ck_entities_business_type_live - a live company always has a business type. A database already at
0001 gets them (live companies without one set to 'other') from
patches/2026-12-21_business_type_other.sql, then patches/2026-12-21_business_type_required.sql.
v0.39 (2026-12-22, the user): ui_event - page events (page_view, page_leave) and errors
(error_shown, js_error, api_error, job_error), written by accounts-api and every service, read by
minty-admin, kept 90 days (pages) / 180 days (errors). A database already at 0001 gets it from patches/2026-12-22_ui_event.sql.
v0.40 (2026-12-23, the user): ai_read_answer - what the AI answered on a read (the suggestions sent
to the browser) and, once saved, the expense line or bill it became and what the person submitted.
A database already at 0001 gets it from patches/2026-12-23_ai_read_answer.sql (migration 0003_release_next).
v0.41 (2026-12-24, the user): xero_rate_budget - one shared Xero call budget per organisation
(a token bucket) for every service and worker that calls Xero. A database already at 0001 gets it
from patches/2026-12-24_xero_rate_budget.sql (migration 0003_release_next).
v0.42 (2026-12-24, the user): xero_contact_org_link - each contact's Xero link per organisation,
recorded by trg_xcs_remember_link and kept when the contact lets go of it, so switching back to an
organisation restores its links (no copy of every supplier). A database already at 0001 gets it
(backfilled) from patches/2026-12-24_xero_contact_org_link.sql (migration 0003_release_next).
"""

# Generated by Django 5.2.18 on 2026-10-30 08:55

import uuid
from decimal import Decimal

import django.db.models.constraints
import django.db.models.deletion
import django.db.models.functions.datetime
from django.db import migrations, models

import minty_db.fields
import minty_db.operations


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[minty_db.operations.RunSchemaFile()],
            state_operations=[
                migrations.CreateModel(
                    name="EntitySetupSummary",
                    fields=[
                        ("entity_id", models.UUIDField(primary_key=True, serialize=False)),
                        (
                            "entity_name",
                            models.CharField(blank=True, max_length=100, null=True),
                        ),
                        (
                            "entity_status",
                            minty_db.fields.PgEnumField("entity_status", blank=True, max_length=12, null=True),
                        ),
                        ("currency_id", models.UUIDField(blank=True, null=True)),
                        (
                            "country_code",
                            minty_db.fields.CharNField(blank=True, max_length=2, null=True),
                        ),
                        ("xero_connected", models.BooleanField(blank=True, null=True)),
                        ("xero_org_linked", models.BooleanField(blank=True, null=True)),
                        ("xero_org_id", models.CharField(blank=True, max_length=36, null=True)),
                        (
                            "xero_tenant_name",
                            models.CharField(blank=True, max_length=255, null=True),
                        ),
                        ("last_connected_at", models.DateTimeField(blank=True, null=True)),
                        ("connected_by_user_id", models.UUIDField(blank=True, null=True)),
                        (
                            "connected_by_username",
                            models.CharField(blank=True, max_length=150, null=True),
                        ),
                        (
                            "pettycash_module_enabled",
                            models.BooleanField(blank=True, null=True),
                        ),
                        ("bill_module_enabled", models.BooleanField(blank=True, null=True)),
                        ("pettycash_accounts_set", models.IntegerField(blank=True, null=True)),
                        (
                            "pettycash_accounts_total",
                            models.IntegerField(blank=True, null=True),
                        ),
                        ("pettycash_contacts_set", models.IntegerField(blank=True, null=True)),
                        (
                            "pettycash_contacts_total",
                            models.IntegerField(blank=True, null=True),
                        ),
                        ("xero_accounts_synced", models.BigIntegerField(blank=True, null=True)),
                        ("bill_accounts_set", models.BigIntegerField(blank=True, null=True)),
                        (
                            "bill_accounts_default",
                            models.BigIntegerField(blank=True, null=True),
                        ),
                        (
                            "opening_balance",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        ("start_date", models.DateField(blank=True, null=True)),
                        (
                            "pettycash_account_name",
                            models.CharField(blank=True, max_length=80, null=True),
                        ),
                        (
                            "pettycash_account_code",
                            models.CharField(blank=True, max_length=50, null=True),
                        ),
                        (
                            "bank_account_name",
                            models.CharField(blank=True, max_length=80, null=True),
                        ),
                        (
                            "bank_account_code",
                            models.CharField(blank=True, max_length=50, null=True),
                        ),
                        (
                            "cash_sale_account_name",
                            models.CharField(blank=True, max_length=80, null=True),
                        ),
                        (
                            "cash_sale_account_code",
                            models.CharField(blank=True, max_length=50, null=True),
                        ),
                        (
                            "discrepancy_bank_account_name",
                            models.CharField(blank=True, max_length=80, null=True),
                        ),
                        (
                            "discrepancy_bank_account_code",
                            models.CharField(blank=True, max_length=50, null=True),
                        ),
                        (
                            "discrepancy_account_name",
                            models.CharField(blank=True, max_length=80, null=True),
                        ),
                        (
                            "discrepancy_account_code",
                            models.CharField(blank=True, max_length=50, null=True),
                        ),
                        (
                            "director_account_name",
                            models.CharField(blank=True, max_length=80, null=True),
                        ),
                        (
                            "director_account_code",
                            models.CharField(blank=True, max_length=50, null=True),
                        ),
                        (
                            "cash_sale_contact_name",
                            models.CharField(blank=True, max_length=150, null=True),
                        ),
                        (
                            "director_contact_name",
                            models.CharField(blank=True, max_length=150, null=True),
                        ),
                        (
                            "discrepancy_contact_name",
                            models.CharField(blank=True, max_length=150, null=True),
                        ),
                        (
                            "pettycash_settings_updated_at",
                            models.DateTimeField(blank=True, null=True),
                        ),
                    ],
                    options={
                        "db_table": "entity_setup_summary",
                        "managed": False,
                    },
                ),
                migrations.CreateModel(
                    name="ReportCashSummary",
                    fields=[
                        ("report_id", models.UUIDField(primary_key=True, serialize=False)),
                        (
                            "actual_cash_total",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        (
                            "cash_balance",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                    ],
                    options={
                        "db_table": "report_cash_summary",
                        "managed": False,
                    },
                ),
                migrations.CreateModel(
                    name="Tracker",
                    fields=[
                        (
                            "entities_name",
                            models.CharField(blank=True, db_column="entities.name", max_length=100, null=True),
                        ),
                        ("entity_id", models.UUIDField(primary_key=True, serialize=False)),
                        ("pettycash", models.BooleanField(blank=True, null=True)),
                        ("billing", models.BooleanField(blank=True, null=True)),
                        ("pc_latest_submitted", models.DateField(blank=True, null=True)),
                        ("pc_latest_submitted_date", models.DateTimeField(blank=True, null=True)),
                        ("pc_latest_published", models.DateField(blank=True, null=True)),
                        ("num_paid", models.BigIntegerField(blank=True, null=True)),
                        ("num_partialpaid", models.BigIntegerField(blank=True, null=True)),
                        ("num_unpaid", models.BigIntegerField(blank=True, null=True)),
                        ("num_published", models.BigIntegerField(blank=True, null=True)),
                        ("latest_bill_published", models.DateTimeField(blank=True, null=True)),
                        ("latest_bill_update", models.DateTimeField(blank=True, null=True)),
                        ("country_code", minty_db.fields.CharNField(blank=True, max_length=2, null=True)),
                        ("timezone", models.CharField(blank=True, max_length=30, null=True)),
                    ],
                    options={
                        "db_table": "tracker",
                        "managed": False,
                    },
                ),
                migrations.CreateModel(
                    name="Attachment",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("original_name", models.CharField(max_length=255)),
                        ("stored_name", models.CharField(max_length=255)),
                        ("file_path", models.TextField()),
                        ("file_extension", models.CharField(db_default="", max_length=20)),
                        ("mime_type", models.CharField(max_length=100)),
                        ("file_size", models.BigIntegerField(blank=True, null=True)),
                        ("storage_provider", models.CharField(db_default="s3", max_length=50)),
                        ("checksum_sha256", models.CharField(db_default="", max_length=128)),
                        ("uploaded_by", models.UUIDField(blank=True, null=True)),
                        ("is_deleted", models.BooleanField(db_default=False)),
                        ("deleted_at", models.DateTimeField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                    ],
                    options={
                        "db_table": "attachment",
                    },
                ),
                migrations.CreateModel(
                    name="Bill",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("entity_id", models.UUIDField()),
                        ("contact_id", models.UUIDField(blank=True, null=True)),
                        ("currency_id", models.UUIDField(blank=True, null=True)),
                        (
                            "contact_name",
                            models.CharField(blank=True, max_length=100, null=True),
                        ),
                        ("bill_number", models.CharField(blank=True, max_length=50, null=True)),
                        ("reference", models.CharField(db_default="", max_length=255)),
                        (
                            "status",
                            minty_db.fields.PgEnumField("bill_status", db_default="draft", max_length=14),
                        ),
                        (
                            "published",
                            minty_db.fields.PgEnumField("publish_state", db_default="draft", max_length=9),
                        ),
                        (
                            "amount",
                            models.DecimalField(db_default=Decimal("0"), decimal_places=2, max_digits=14),
                        ),
                        (
                            "amount_paid",
                            models.DecimalField(db_default=Decimal("0"), decimal_places=2, max_digits=14),
                        ),
                        ("description", models.TextField(db_default="")),
                        ("invoice_date", models.DateField(blank=True, null=True)),
                        ("due_date", models.DateField(blank=True, null=True)),
                        ("xero_account_code", models.CharField(db_default="", max_length=20)),
                        ("created_by", models.UUIDField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                    ],
                    options={
                        "db_table": "bill",
                    },
                ),
                migrations.CreateModel(
                    name="BillingPlan",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("code", models.CharField(max_length=100, unique=True)),
                        ("display_name", models.CharField(max_length=255)),
                        ("amount", models.IntegerField()),
                        ("currency", minty_db.fields.CharNField(max_length=3)),
                        ("interval_months", models.IntegerField(db_default=1)),
                        ("is_active", models.BooleanField(db_default=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                    ],
                    options={
                        "db_table": "billing_plan",
                    },
                ),
                migrations.CreateModel(
                    name="BillingPolicy",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        ("id", models.IntegerField(primary_key=True, serialize=False)),
                        ("trial_days", models.IntegerField(db_default=30)),
                        ("paid_cancel_access_days", models.IntegerField(db_default=30)),
                        ("past_due_window_days", models.IntegerField(db_default=15)),
                        (
                            "retry_offsets_days",
                            models.CharField(db_default="1,4,7,10,13", max_length=100),
                        ),
                        ("updated_by", models.CharField(blank=True, max_length=255, null=True)),
                    ],
                    options={
                        "db_table": "billing_policy",
                    },
                ),
                migrations.CreateModel(
                    name="CurrencyInfo",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        (
                            "currency_code",
                            minty_db.fields.CharNField(max_length=3, unique=True),
                        ),
                        ("currency_name", models.CharField(max_length=100)),
                        ("symbol", models.CharField(db_default="", max_length=10)),
                        ("decimal_places", models.SmallIntegerField(db_default=2)),
                        ("is_active", models.BooleanField(db_default=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                    ],
                    options={
                        "db_table": "currency_info",
                    },
                ),
                migrations.CreateModel(
                    name="EmailOtp",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("email", models.CharField(max_length=100)),
                        ("code_hash", models.CharField(max_length=255)),
                        ("attempts", models.IntegerField(db_default=0)),
                        ("expires_at", models.DateTimeField()),
                        ("verified_at", models.DateTimeField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                    ],
                    options={
                        "db_table": "email_otp",
                    },
                ),
                migrations.CreateModel(
                    name="Entity",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        (
                            "country_code",
                            minty_db.fields.CharNField(blank=True, max_length=2, null=True),
                        ),
                        ("name", models.CharField(max_length=100)),
                        (
                            "status",
                            minty_db.fields.PgEnumField("entity_status", db_default="onboarding", max_length=12),
                        ),
                        (
                            "contact_phone",
                            models.CharField(blank=True, max_length=36, null=True),
                        ),
                        (
                            "business_email",
                            models.CharField(blank=True, max_length=100, null=True),
                        ),
                        (
                            "currency_format",
                            models.CharField(blank=True, max_length=30, null=True),
                        ),
                        ("timezone", models.CharField(blank=True, max_length=30, null=True)),
                        ("note", models.TextField(blank=True, null=True)),
                        ("xero_org_id", models.CharField(blank=True, max_length=36, null=True)),
                        (
                            "xero_tenant_name",
                            models.CharField(blank=True, max_length=255, null=True),
                        ),
                        (
                            "financial_year_end_day",
                            models.SmallIntegerField(blank=True, null=True),
                        ),
                        (
                            "financial_year_end_month",
                            models.SmallIntegerField(blank=True, null=True),
                        ),
                        (
                            "onboarding_saved_step",
                            models.IntegerField(blank=True, db_default=9, null=True),
                        ),
                        ("last_connected_at", models.DateTimeField(blank=True, null=True)),
                        ("last_accessed_at", models.DateTimeField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "currency",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="+",
                                to="minty_db.currencyinfo",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "entities",
                    },
                ),
                migrations.CreateModel(
                    name="EntityBillAccountXero",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("entity_id", models.UUIDField()),
                        ("account_code", models.CharField(max_length=150)),
                        ("account_name", models.CharField(db_default="", max_length=150)),
                        ("account_type", models.CharField(db_default="", max_length=50)),
                        (
                            "xero_account_id",
                            models.CharField(blank=True, max_length=36, null=True),
                        ),
                        ("is_default", models.BooleanField(db_default=False)),
                        ("is_active", models.BooleanField(db_default=True)),
                        ("is_deleted", models.BooleanField(db_default=False)),
                        ("sort_order", models.IntegerField(db_default=0)),
                        ("created_by", models.UUIDField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                    ],
                    options={
                        "db_table": "entity_bill_account_xero",
                        "constraints": [
                            models.UniqueConstraint(
                                condition=models.Q(("xero_account_id", ""), _negated=True),
                                fields=("entity_id", "xero_account_id"),
                                name="uq_ebax_entity_xero_account",
                            )
                        ],
                    },
                ),
                migrations.CreateModel(
                    name="EntityFunction",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        (
                            "function_code",
                            minty_db.fields.PgEnumField("module_code", max_length=15, unique=True),
                        ),
                        ("function_name", models.CharField(max_length=150)),
                        ("description", models.TextField(db_default="")),
                        ("is_active", models.BooleanField(db_default=True)),
                        ("display_order", models.IntegerField(db_default=999)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                    ],
                    options={
                        "db_table": "entity_function",
                    },
                ),
                migrations.CreateModel(
                    name="PayerBillingGroup",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("stripe_payment_method_id", models.CharField(max_length=255)),
                        (
                            "billing_email",
                            models.CharField(blank=True, max_length=255, null=True),
                        ),
                        (
                            "billing_company",
                            models.CharField(blank=True, max_length=255, null=True),
                        ),
                        ("paid_through", models.DateTimeField(blank=True, null=True)),
                        ("dunning_started_at", models.DateTimeField(blank=True, null=True)),
                        ("dunning_attempts", models.IntegerField(db_default=0)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                    ],
                    options={
                        "db_table": "payer_billing_group",
                    },
                ),
                migrations.CreateModel(
                    name="Permission",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("code", models.CharField(max_length=100, unique=True)),
                        ("name", models.CharField(max_length=100)),
                        (
                            "description",
                            models.CharField(blank=True, max_length=255, null=True),
                        ),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                    ],
                    options={
                        "db_table": "permission",
                    },
                ),
                migrations.CreateModel(
                    name="Role",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("name", models.CharField(max_length=100, unique=True)),
                        (
                            "description",
                            models.CharField(blank=True, max_length=255, null=True),
                        ),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                    ],
                    options={
                        "db_table": "role",
                    },
                ),
                migrations.CreateModel(
                    name="SaleInfo",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        (
                            "type",
                            minty_db.fields.PgEnumField("sale_type", db_default="other", max_length=10),
                        ),
                        ("sale_name", models.CharField(max_length=80)),
                        ("value_name", models.CharField(blank=True, max_length=80, null=True)),
                        ("display_order", models.IntegerField(blank=True, null=True)),
                        ("enabled", models.BooleanField(db_default=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "sale_info",
                    },
                ),
                migrations.CreateModel(
                    name="SubscriptionInvoiceCounter",
                    fields=[
                        (
                            "period",
                            models.CharField(max_length=6, primary_key=True, serialize=False),
                        ),
                        ("last_value", models.IntegerField()),
                    ],
                    options={
                        "db_table": "subscription_invoice_counter",
                    },
                ),
                migrations.CreateModel(
                    name="User",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("username", models.CharField(max_length=150, unique=True)),
                        ("email", models.CharField(blank=True, max_length=254, null=True)),
                        ("password", models.CharField(max_length=255)),
                        ("first_name", models.CharField(db_default="", max_length=150)),
                        ("last_name", models.CharField(db_default="", max_length=150)),
                        ("user_phone", models.CharField(blank=True, max_length=20, null=True)),
                        (
                            "system_role",
                            minty_db.fields.PgEnumField("system_role", db_default="normal", max_length=10),
                        ),
                        ("is_active", models.BooleanField(db_default=True)),
                        ("approved", models.BooleanField(db_default=False)),
                        ("xero_user_id", models.UUIDField(blank=True, null=True)),
                        ("xero_email", models.CharField(blank=True, max_length=100, null=True)),
                        (
                            "reset_token",
                            models.CharField(blank=True, max_length=100, null=True),
                        ),
                        ("reset_token_expiry", models.DateTimeField(blank=True, null=True)),
                        ("signed_in_at", models.DateTimeField(blank=True, null=True)),
                        ("last_seen_at", models.DateTimeField(blank=True, null=True)),
                        ("last_login", models.DateTimeField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                    ],
                    options={
                        "db_table": "user",
                    },
                ),
                migrations.CreateModel(
                    name="BillAttachment",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        (
                            "attachment_role",
                            minty_db.fields.PgEnumField("bill_attachment_role", db_default="other", max_length=19),
                        ),
                        ("sort_order", models.IntegerField(db_default=0)),
                        ("note", models.TextField(db_default="")),
                        ("xero_attachment_id", models.CharField(db_default="", max_length=36)),
                        ("xero_filename", models.CharField(db_default="", max_length=255)),
                        ("created_by", models.UUIDField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "attachment",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.attachment",
                            ),
                        ),
                        (
                            "bill",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.bill",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "bill_attachment",
                    },
                ),
                migrations.CreateModel(
                    name="BillAudit",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("user_id", models.UUIDField(blank=True, null=True)),
                        ("action", models.CharField(max_length=100)),
                        ("detail", models.TextField()),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "bill",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.bill",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "bill_audit",
                    },
                ),
                migrations.CreateModel(
                    name="BillLine",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("description", models.TextField()),
                        (
                            "quantity",
                            models.DecimalField(db_default=Decimal("1"), decimal_places=4, max_digits=12),
                        ),
                        (
                            "unit_amount",
                            models.DecimalField(db_default=Decimal("0"), decimal_places=2, max_digits=14),
                        ),
                        (
                            "line_amount",
                            models.DecimalField(db_default=Decimal("0"), decimal_places=2, max_digits=14),
                        ),
                        ("account_code", models.CharField(db_default="", max_length=20)),
                        ("account_name", models.CharField(db_default="", max_length=150)),
                        ("tax_type", models.CharField(db_default="", max_length=30)),
                        ("sort_order", models.IntegerField(db_default=0)),
                        ("note", models.TextField(db_default="")),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "bill",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.bill",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "bill_line",
                    },
                ),
                migrations.CreateModel(
                    name="CountryInfo",
                    fields=[
                        (
                            "country_code",
                            minty_db.fields.CharNField(max_length=2, primary_key=True, serialize=False),
                        ),
                        (
                            "alpha3_code",
                            minty_db.fields.CharNField(blank=True, max_length=3, null=True),
                        ),
                        ("country_name_en", models.CharField(max_length=100)),
                        ("phone_code", models.CharField(blank=True, max_length=10, null=True)),
                        ("is_active", models.BooleanField(db_default=True)),
                        ("display_order", models.IntegerField(db_default=999)),
                        (
                            "currency",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="+",
                                to="minty_db.currencyinfo",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "country_info",
                    },
                ),
                migrations.CreateModel(
                    name="CashInfo",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        (
                            "type",
                            minty_db.fields.PgEnumField("cash_type", blank=True, max_length=4, null=True),
                        ),
                        ("cash_value", models.DecimalField(decimal_places=2, max_digits=12)),
                        ("cash_name", models.CharField(blank=True, max_length=20, null=True)),
                        ("description", models.TextField(blank=True, null=True)),
                        ("is_active", models.BooleanField(db_default=True)),
                        ("display_order", models.IntegerField(db_default=0)),
                        (
                            "currency",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="+",
                                to="minty_db.currencyinfo",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "cash_info",
                    },
                ),
                migrations.CreateModel(
                    name="EntityPettycashSettings",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "entity",
                            models.OneToOneField(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                primary_key=True,
                                related_name="+",
                                serialize=False,
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "opening_balance",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        ("start_date", models.DateField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                    ],
                    options={
                        "db_table": "entity_pettycash_settings",
                    },
                ),
                migrations.CreateModel(
                    name="AccountInfo",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("type", models.CharField(max_length=50)),
                        ("name", models.CharField(max_length=80)),
                        (
                            "xero_account_id",
                            models.CharField(blank=True, max_length=36, null=True),
                        ),
                        ("xero_code", models.CharField(blank=True, max_length=50, null=True)),
                        ("status", models.CharField(blank=True, max_length=50, null=True)),
                        ("class_type", models.CharField(blank=True, max_length=50, null=True)),
                        (
                            "bank_account_number",
                            models.CharField(blank=True, max_length=50, null=True),
                        ),
                        (
                            "bank_account_type",
                            models.CharField(blank=True, max_length=50, null=True),
                        ),
                        (
                            "description",
                            models.CharField(blank=True, max_length=255, null=True),
                        ),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "account_info",
                    },
                ),
                migrations.CreateModel(
                    name="EntityAccountXero",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("type", models.CharField(blank=True, max_length=50, null=True)),
                        ("xero_org_id", models.CharField(blank=True, max_length=36, null=True)),
                        (
                            "xero_account_id",
                            models.CharField(blank=True, max_length=36, null=True),
                        ),
                        ("name", models.CharField(blank=True, max_length=80, null=True)),
                        ("is_active", models.BooleanField(db_default=True)),
                        (
                            "account",
                            models.OneToOneField(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.accountinfo",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "entity_account_xero",
                    },
                ),
                migrations.CreateModel(
                    name="EntityBillCurrency",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("entity_id", models.UUIDField()),
                        ("currency_id", models.UUIDField()),
                        ("is_default", models.BooleanField(db_default=False)),
                        ("is_enabled", models.BooleanField(db_default=True)),
                        ("sort_order", models.IntegerField(db_default=0)),
                        ("created_by", models.UUIDField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                    ],
                    options={
                        "db_table": "entity_bill_currency",
                        "constraints": [
                            models.UniqueConstraint(
                                fields=("entity_id", "currency_id"),
                                name="uq_ebc_entity_currency",
                            )
                        ],
                    },
                ),
                migrations.CreateModel(
                    name="EntityCashDetail",
                    fields=[
                        (
                            "cash_type",
                            minty_db.fields.PgEnumField("cash_type", blank=True, max_length=4, null=True),
                        ),
                        (
                            "cash_instock",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        ("description", models.TextField(blank=True, null=True)),
                        (
                            "pk",
                            models.CompositePrimaryKey(
                                "entity",
                                "cash",
                                blank=True,
                                editable=False,
                                primary_key=True,
                                serialize=False,
                            ),
                        ),
                        (
                            "cash",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="+",
                                to="minty_db.cashinfo",
                            ),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "entity_cash_detail",
                    },
                ),
                migrations.CreateModel(
                    name="EntityCashSetting",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        ("is_active", models.BooleanField(db_default=True)),
                        ("display_order", models.IntegerField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "pk",
                            models.CompositePrimaryKey(
                                "entity",
                                "cash",
                                blank=True,
                                editable=False,
                                primary_key=True,
                                serialize=False,
                            ),
                        ),
                        (
                            "cash",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.cashinfo",
                            ),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "entity_cash_setting",
                    },
                ),
                migrations.CreateModel(
                    name="EntityFunctionMap",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        ("is_enabled", models.BooleanField(db_default=True)),
                        ("settings_json", models.JSONField(blank=True, null=True)),
                        ("enabled_at", models.DateTimeField(blank=True, null=True)),
                        ("disabled_at", models.DateTimeField(blank=True, null=True)),
                        ("created_by", models.UUIDField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "pk",
                            models.CompositePrimaryKey(
                                "entity",
                                "entity_function",
                                blank=True,
                                editable=False,
                                primary_key=True,
                                serialize=False,
                            ),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "entity_function",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="+",
                                to="minty_db.entityfunction",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "entity_function_map",
                    },
                ),
                migrations.CreateModel(
                    name="Invitation",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("email", models.CharField(max_length=150)),
                        ("first_name", models.CharField(blank=True, max_length=100, null=True)),
                        ("last_name", models.CharField(blank=True, max_length=100, null=True)),
                        ("role", minty_db.fields.PgEnumField("entity_role", max_length=12)),
                        ("token", models.CharField(max_length=64, unique=True)),
                        (
                            "status",
                            minty_db.fields.PgEnumField("invitation_status", db_default="pending", max_length=8),
                        ),
                        ("invited_by", models.UUIDField(blank=True, null=True)),
                        ("accepted_at", models.DateTimeField(blank=True, null=True)),
                        ("expires_at", models.DateTimeField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "invitation",
                    },
                ),
                migrations.CreateModel(
                    name="BillingAccountPaymentMethod",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("stripe_payment_method_id", models.CharField(max_length=255)),
                        ("is_default", models.BooleanField(db_default=False)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "billing_group",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="payment_methods",
                                to="minty_db.payerbillinggroup",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "billing_account_payment_method",
                    },
                ),
                migrations.CreateModel(
                    name="Payment",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("payment_date", models.DateField(blank=True, null=True)),
                        (
                            "amount",
                            models.DecimalField(db_default=Decimal("0"), decimal_places=2, max_digits=14),
                        ),
                        ("currency_id", models.UUIDField(blank=True, null=True)),
                        ("payment_method", models.CharField(db_default="", max_length=50)),
                        (
                            "payment_status",
                            minty_db.fields.PgEnumField("payment_status", db_default="pending", max_length=9),
                        ),
                        ("reference_no", models.CharField(db_default="", max_length=100)),
                        ("note", models.TextField(db_default="")),
                        ("xero_payment_id", models.CharField(db_default="", max_length=36)),
                        ("created_by", models.UUIDField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "bill",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.bill",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "payment",
                    },
                ),
                migrations.CreateModel(
                    name="PaymentAttachment",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        (
                            "attachment_role",
                            minty_db.fields.PgEnumField("payment_attachment_role", db_default="other", max_length=16),
                        ),
                        ("sort_order", models.IntegerField(db_default=0)),
                        ("note", models.TextField(db_default="")),
                        ("xero_attachment_id", models.CharField(db_default="", max_length=36)),
                        ("xero_filename", models.CharField(db_default="", max_length=255)),
                        ("created_by", models.UUIDField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "attachment",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.attachment",
                            ),
                        ),
                        (
                            "payment",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.payment",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "payment_attachment",
                    },
                ),
                migrations.CreateModel(
                    name="Report",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("transaction_date", models.DateField()),
                        ("next_transaction_date", models.DateField(blank=True, null=True)),
                        (
                            "status",
                            minty_db.fields.PgEnumField("report_status", db_default="draft", max_length=9),
                        ),
                        (
                            "publishing_status",
                            minty_db.fields.PgEnumField("publish_status", db_default="unpublished", max_length=11),
                        ),
                        (
                            "opening_balance",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        (
                            "cash_addition",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        (
                            "adjusted_opening_balance",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        (
                            "cashsale_total",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        (
                            "nocashsale_total",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        (
                            "total_sales",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        (
                            "expense_total",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        (
                            "bank_deposit",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        (
                            "closing_balance",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        (
                            "safe_box_balance",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        (
                            "discrepancy_amount",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        (
                            "discrepancy_type",
                            minty_db.fields.PgEnumField("discrepancy_type", db_default="none", max_length=5),
                        ),
                        (
                            "discrepancy_reason",
                            models.CharField(blank=True, max_length=300, null=True),
                        ),
                        (
                            "current_section",
                            models.CharField(blank=True, max_length=20, null=True),
                        ),
                        ("completed_sections", models.JSONField(blank=True, null=True)),
                        ("xero_integrated", models.BooleanField(blank=True, null=True)),
                        (
                            "cash_addition_type",
                            models.CharField(blank=True, max_length=20, null=True),
                        ),
                        ("created_by", models.UUIDField(blank=True, null=True)),
                        ("submitted_at", models.DateTimeField(blank=True, null=True)),
                        ("published_at", models.DateTimeField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "report",
                    },
                ),
                migrations.CreateModel(
                    name="ReportCashCount",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("quantity", models.IntegerField(db_default=0)),
                        ("cash_value", models.DecimalField(decimal_places=2, max_digits=12)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "cash",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="+",
                                to="minty_db.cashinfo",
                            ),
                        ),
                        (
                            "report",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.report",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "report_cash_count",
                    },
                ),
                migrations.CreateModel(
                    name="ReportExpense",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("item", models.CharField(blank=True, max_length=150, null=True)),
                        (
                            "amount",
                            models.DecimalField(db_default=Decimal("0"), decimal_places=2, max_digits=14),
                        ),
                        ("description", models.CharField(blank=True, max_length=300, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "account",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="+",
                                to="minty_db.accountinfo",
                            ),
                        ),
                        (
                            "report",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.report",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "report_expense",
                    },
                ),
                migrations.CreateModel(
                    name="ReportExpenseAttachment",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        (
                            "attachment_role",
                            minty_db.fields.PgEnumField("expense_attachment_role", db_default="receipt", max_length=7),
                        ),
                        ("sort_order", models.IntegerField(db_default=0)),
                        ("xero_attachment_id", models.CharField(db_default="", max_length=36)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "attachment",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.attachment",
                            ),
                        ),
                        (
                            "report_expense",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.reportexpense",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "report_expense_attachment",
                    },
                ),
                migrations.CreateModel(
                    name="RolePermission",
                    fields=[
                        (
                            "pk",
                            models.CompositePrimaryKey(
                                "role",
                                "permission",
                                blank=True,
                                editable=False,
                                primary_key=True,
                                serialize=False,
                            ),
                        ),
                        (
                            "permission",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.permission",
                            ),
                        ),
                        (
                            "role",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.role",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "role_permission",
                    },
                ),
                migrations.CreateModel(
                    name="ReportSale",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        (
                            "amount",
                            models.DecimalField(db_default=Decimal("0"), decimal_places=2, max_digits=14),
                        ),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "report",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.report",
                            ),
                        ),
                        (
                            "sale",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="+",
                                to="minty_db.saleinfo",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "report_sale",
                    },
                ),
                migrations.CreateModel(
                    name="EntitySaleSetting",
                    fields=[
                        ("is_active", models.BooleanField(db_default=True)),
                        ("display_order", models.IntegerField(blank=True, null=True)),
                        (
                            "pk",
                            models.CompositePrimaryKey(
                                "entity",
                                "sale",
                                blank=True,
                                editable=False,
                                primary_key=True,
                                serialize=False,
                            ),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "sale",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="entity_links",
                                to="minty_db.saleinfo",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "entity_sale_setting",
                    },
                ),
                migrations.CreateModel(
                    name="ShareLink",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("path_segment", models.CharField(max_length=255, unique=True)),
                        ("token", models.TextField()),
                        ("transaction_date", models.DateField()),
                        ("expires_at", models.DateTimeField()),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "share_link",
                    },
                ),
                migrations.CreateModel(
                    name="SubscriptionInvoice",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        (
                            "stripe_customer_id",
                            models.CharField(blank=True, max_length=255, null=True),
                        ),
                        (
                            "external_id",
                            models.CharField(blank=True, max_length=255, null=True),
                        ),
                        ("period_start", models.DateTimeField()),
                        ("period_end", models.DateTimeField()),
                        ("currency", minty_db.fields.CharNField(max_length=3)),
                        ("total", models.IntegerField(db_default=0)),
                        ("status", models.CharField(max_length=20)),
                        ("memo", models.CharField(blank=True, max_length=500, null=True)),
                        (
                            "payment_method",
                            models.CharField(blank=True, max_length=100, null=True),
                        ),
                        (
                            "hosted_invoice_url",
                            models.CharField(blank=True, max_length=500, null=True),
                        ),
                        (
                            "idempotency_key",
                            models.CharField(blank=True, max_length=255, null=True, unique=True),
                        ),
                        ("issued_at", models.DateTimeField(blank=True, null=True)),
                        ("paid_at", models.DateTimeField(blank=True, null=True)),
                        (
                            "invoice_number",
                            models.CharField(blank=True, max_length=40, null=True, unique=True),
                        ),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "billing_group",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="invoices",
                                to="minty_db.payerbillinggroup",
                            ),
                        ),
                        (
                            "payer_user",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="subscription_invoices",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "subscription_invoice",
                    },
                ),
                migrations.CreateModel(
                    name="SubscriptionInvoiceLine",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("entity_name", models.CharField(max_length=255)),
                        ("product_name", models.CharField(max_length=255)),
                        ("amount", models.IntegerField()),
                        ("kind", models.CharField(db_default="full", max_length=20)),
                        ("at", models.DateTimeField(blank=True, null=True)),
                        ("period_start", models.DateTimeField(blank=True, null=True)),
                        ("period_end", models.DateTimeField(blank=True, null=True)),
                        ("unit_amount", models.IntegerField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "invoice",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="lines",
                                to="minty_db.subscriptioninvoice",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "subscription_invoice_line",
                        "ordering": ("created_at",),
                    },
                ),
                migrations.CreateModel(
                    name="TermsConsent",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("terms_version", models.CharField(max_length=32)),
                        ("document_hash", models.CharField(max_length=64)),
                        (
                            "accepted_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        ("source", models.CharField(max_length=32)),
                        ("ip_address", models.CharField(blank=True, max_length=45, null=True)),
                        ("user_agent", models.CharField(blank=True, max_length=512, null=True)),
                        (
                            "user",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "terms_consent",
                    },
                ),
                migrations.CreateModel(
                    name="SubscriptionTransfer",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        (
                            "status",
                            minty_db.fields.PgEnumField("transfer_status", max_length=9),
                        ),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        ("expires_at", models.DateTimeField()),
                        ("responded_at", models.DateTimeField(blank=True, null=True)),
                        (
                            "accepted_billed_through",
                            models.DateTimeField(blank=True, null=True),
                        ),
                        ("accepted_anchor_at", models.DateTimeField(blank=True, null=True)),
                        ("quoted_amount", models.IntegerField(blank=True, null=True)),
                        (
                            "quoted_currency",
                            minty_db.fields.CharNField(blank=True, max_length=3, null=True),
                        ),
                        ("charge_attempt", models.IntegerField(db_default=0)),
                        ("charge_key", models.CharField(blank=True, max_length=120, null=True)),
                        (
                            "charge_invoice_id",
                            models.CharField(blank=True, max_length=64, null=True),
                        ),
                        ("collect_at", models.DateTimeField(blank=True, null=True)),
                        ("outcome_seen_at", models.DateTimeField(blank=True, null=True)),
                        ("note", models.CharField(blank=True, max_length=500, null=True)),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="subscription_transfers",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "from_user",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="transfers_offered",
                                to="minty_db.user",
                            ),
                        ),
                        (
                            "to_user",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="transfers_received",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "subscription_transfer",
                    },
                ),
                migrations.CreateModel(
                    name="SubscriptionEmailLog",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("event", models.CharField(max_length=40)),
                        ("dedupe_key", models.CharField(max_length=200)),
                        ("recipient", models.CharField(blank=True, max_length=200, null=True)),
                        ("status", models.CharField(max_length=20)),
                        ("error", models.CharField(blank=True, max_length=500, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "user",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="subscription_emails",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "subscription_email_log",
                    },
                ),
                migrations.CreateModel(
                    name="SubscriptionAuditLog",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        (
                            "function_code",
                            minty_db.fields.PgEnumField("module_code", max_length=15),
                        ),
                        ("action", models.CharField(max_length=40)),
                        (
                            "phase_before",
                            minty_db.fields.PgEnumField("subscription_phase", blank=True, max_length=16, null=True),
                        ),
                        (
                            "phase_after",
                            minty_db.fields.PgEnumField("subscription_phase", blank=True, max_length=16, null=True),
                        ),
                        ("app_access_until", models.DateTimeField(blank=True, null=True)),
                        ("extension_amount", models.IntegerField(blank=True, null=True)),
                        (
                            "extension_state",
                            minty_db.fields.PgEnumField("extension_state", blank=True, max_length=8, null=True),
                        ),
                        ("outcome", minty_db.fields.PgEnumField("audit_outcome", max_length=9)),
                        (
                            "cancel_reason",
                            models.CharField(blank=True, max_length=500, null=True),
                        ),
                        ("note", models.CharField(blank=True, max_length=500, null=True)),
                        ("payer_before", models.UUIDField(blank=True, null=True)),
                        ("payer_after", models.UUIDField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="subscription_audit",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "actor_user",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="+",
                                to="minty_db.user",
                            ),
                        ),
                        (
                            "payer_user",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="+",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "subscription_audit_log",
                    },
                ),
                migrations.CreateModel(
                    name="ReportHistory",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("action", models.CharField(max_length=50)),
                        (
                            "field_changed",
                            models.CharField(blank=True, max_length=255, null=True),
                        ),
                        ("old_value", models.TextField(blank=True, null=True)),
                        ("new_value", models.TextField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "report",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.report",
                            ),
                        ),
                        (
                            "user",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="+",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "report_history",
                    },
                ),
                migrations.AddField(
                    model_name="payerbillinggroup",
                    name="payer_user",
                    field=models.ForeignKey(
                        db_constraint=False,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="billing_groups",
                        to="minty_db.user",
                    ),
                ),
                migrations.CreateModel(
                    name="EntityModuleSubscription",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        (
                            "function_code",
                            minty_db.fields.PgEnumField("module_code", max_length=15),
                        ),
                        (
                            "phase",
                            minty_db.fields.PgEnumField("subscription_phase", max_length=16),
                        ),
                        ("app_access_until", models.DateTimeField(blank=True, null=True)),
                        ("trial_end", models.DateTimeField(blank=True, null=True)),
                        ("first_billed_at", models.DateTimeField(blank=True, null=True)),
                        ("billed_through", models.DateTimeField(blank=True, null=True)),
                        ("extension_amount", models.IntegerField(blank=True, null=True)),
                        (
                            "extension_state",
                            minty_db.fields.PgEnumField("extension_state", blank=True, max_length=8, null=True),
                        ),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="module_subscriptions",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "payer_user",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="paid_subscriptions",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "entity_module_subscription",
                    },
                ),
                migrations.CreateModel(
                    name="EntityBillingGroup",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("source", models.CharField(max_length=20)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="billing_groups",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "billing_group",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="entities",
                                to="minty_db.payerbillinggroup",
                            ),
                        ),
                        (
                            "payer_user",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="+",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "entity_billing_group",
                    },
                ),
                migrations.CreateModel(
                    name="EntityBillingConsent",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("source", models.CharField(max_length=20)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="billing_consents",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "user",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="billing_consents",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "entity_billing_consent",
                    },
                ),
                migrations.AddField(
                    model_name="entity",
                    name="connected_by_user",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="+",
                        to="minty_db.user",
                    ),
                ),
                migrations.AddField(
                    model_name="entity",
                    name="last_accessed_by_user",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.user",
                    ),
                ),
                migrations.CreateModel(
                    name="UserEntity",
                    fields=[
                        ("role", minty_db.fields.PgEnumField("entity_role", max_length=12)),
                        ("approved", models.BooleanField(db_default=False)),
                        ("joined_at", models.DateTimeField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "pk",
                            models.CompositePrimaryKey(
                                "user",
                                "entity",
                                blank=True,
                                editable=False,
                                primary_key=True,
                                serialize=False,
                            ),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "user",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "user_entity",
                    },
                ),
                migrations.CreateModel(
                    name="UserStripeCustomer",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("stripe_customer_id", models.CharField(max_length=255, unique=True)),
                        ("anchor_at", models.DateTimeField(blank=True, null=True)),
                        (
                            "currency",
                            minty_db.fields.CharNField(blank=True, max_length=3, null=True),
                        ),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "user",
                            models.OneToOneField(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="stripe_customer",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "user_stripe_customer",
                    },
                ),
                migrations.CreateModel(
                    name="UserToken",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("access_token", models.TextField(blank=True, null=True)),
                        (
                            "access_token_obtained_at",
                            models.DateTimeField(blank=True, null=True),
                        ),
                        ("access_token_expires_in", models.IntegerField(blank=True, null=True)),
                        ("refresh_token", models.TextField(blank=True, null=True)),
                        (
                            "refresh_token_last_used_at",
                            models.DateTimeField(blank=True, null=True),
                        ),
                        ("id_token", models.TextField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "user",
                            models.OneToOneField(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="token",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "user_token",
                    },
                ),
                migrations.CreateModel(
                    name="XeroBankTransaction",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("type", models.CharField(max_length=10)),
                        ("xero_contact_id", models.CharField(max_length=36)),
                        (
                            "xero_contact_name",
                            models.CharField(blank=True, max_length=100, null=True),
                        ),
                        ("unit_amount", models.DecimalField(decimal_places=2, max_digits=14)),
                        ("quantity", models.DecimalField(decimal_places=2, max_digits=12)),
                        ("xero_account_id", models.CharField(max_length=36)),
                        (
                            "xero_account_code",
                            models.CharField(blank=True, max_length=10, null=True),
                        ),
                        ("description", models.TextField(blank=True, null=True)),
                        ("xero_bank_account_id", models.CharField(max_length=36)),
                        ("xero_bank_transaction_id", models.CharField(max_length=36)),
                        (
                            "subtotal",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        (
                            "total_tax",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        (
                            "total",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                        ),
                        ("status", models.CharField(blank=True, max_length=10, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(
                                blank=True,
                                db_default=django.db.models.functions.datetime.Now(),
                                null=True,
                            ),
                        ),
                        (
                            "sync_report",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.report",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "xero_bank_transaction",
                    },
                ),
                migrations.CreateModel(
                    name="XeroBankTransfer",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("from_bank_account_id", models.CharField(max_length=36)),
                        ("to_bank_account_id", models.CharField(max_length=36)),
                        ("amount", models.DecimalField(decimal_places=2, max_digits=14)),
                        ("transfer_date", models.DateTimeField()),
                        ("xero_bank_transfer_id", models.CharField(max_length=36)),
                        ("from_bank_transaction_id", models.CharField(max_length=36)),
                        ("to_bank_transaction_id", models.CharField(max_length=36)),
                        ("status", models.CharField(blank=True, max_length=10, null=True)),
                        ("error_message", models.TextField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "sync_report",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.report",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "xero_bank_transfer",
                    },
                ),
                migrations.CreateModel(
                    name="XeroBillSync",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        (
                            "sync_direction",
                            minty_db.fields.PgEnumField("sync_direction", max_length=4),
                        ),
                        ("sync_type", models.CharField(max_length=30)),
                        (
                            "sync_status",
                            minty_db.fields.PgEnumField("sync_status", db_default="pending", max_length=10),
                        ),
                        ("request_type", models.CharField(db_default="", max_length=20)),
                        ("request_status", models.CharField(db_default="", max_length=30)),
                        ("request_contact_id", models.CharField(db_default="", max_length=36)),
                        (
                            "request_invoice_number",
                            models.CharField(db_default="", max_length=100),
                        ),
                        ("request_reference", models.CharField(db_default="", max_length=255)),
                        ("request_invoice_date", models.DateField(blank=True, null=True)),
                        ("request_due_date", models.DateField(blank=True, null=True)),
                        ("response_invoice_id", models.CharField(db_default="", max_length=36)),
                        ("response_status", models.CharField(db_default="", max_length=30)),
                        (
                            "response_amount_due",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True),
                        ),
                        (
                            "response_amount_paid",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True),
                        ),
                        (
                            "response_total",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True),
                        ),
                        (
                            "response_currency_code",
                            models.CharField(db_default="", max_length=10),
                        ),
                        ("http_status_code", models.IntegerField(blank=True, null=True)),
                        ("idempotency_key", models.CharField(db_default="", max_length=100)),
                        (
                            "response_invoice_number",
                            models.CharField(db_default="", max_length=100),
                        ),
                        ("xero_response_id", models.CharField(db_default="", max_length=36)),
                        ("xero_provider_name", models.CharField(db_default="", max_length=100)),
                        ("xero_datetime_utc", models.CharField(db_default="", max_length=100)),
                        ("retry_count", models.IntegerField(db_default=0)),
                        ("last_retry_at", models.DateTimeField(blank=True, null=True)),
                        ("has_errors", models.BooleanField(db_default=False)),
                        ("error_message", models.TextField(db_default="")),
                        ("requested_by", models.UUIDField(blank=True, null=True)),
                        ("requested_at", models.DateTimeField(blank=True, null=True)),
                        ("responded_at", models.DateTimeField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "bill",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.bill",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "xero_bill_sync",
                    },
                ),
                migrations.CreateModel(
                    name="XeroBillResponseLine",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("xero_line_item_id", models.CharField(db_default="", max_length=36)),
                        ("description", models.TextField(db_default="")),
                        (
                            "quantity",
                            models.DecimalField(db_default=Decimal("0"), decimal_places=4, max_digits=12),
                        ),
                        (
                            "unit_amount",
                            models.DecimalField(db_default=Decimal("0"), decimal_places=2, max_digits=12),
                        ),
                        (
                            "line_amount",
                            models.DecimalField(db_default=Decimal("0"), decimal_places=2, max_digits=12),
                        ),
                        ("tax_type", models.CharField(db_default="", max_length=30)),
                        (
                            "tax_amount",
                            models.DecimalField(db_default=Decimal("0"), decimal_places=2, max_digits=12),
                        ),
                        ("account_code", models.CharField(db_default="", max_length=20)),
                        ("account_id", models.CharField(db_default="", max_length=36)),
                        ("validation_errors", models.JSONField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "xero_bill_sync",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.xerobillsync",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "xero_bill_response_line",
                    },
                ),
                migrations.CreateModel(
                    name="XeroBillSyncLine",
                    fields=[
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("description", models.TextField(db_default="")),
                        (
                            "quantity",
                            models.DecimalField(db_default=Decimal("0"), decimal_places=4, max_digits=12),
                        ),
                        (
                            "unit_amount",
                            models.DecimalField(db_default=Decimal("0"), decimal_places=2, max_digits=12),
                        ),
                        (
                            "line_amount",
                            models.DecimalField(db_default=Decimal("0"), decimal_places=2, max_digits=12),
                        ),
                        ("account_code", models.CharField(db_default="", max_length=20)),
                        ("tax_type", models.CharField(db_default="", max_length=30)),
                        ("sort_order", models.IntegerField(db_default=0)),
                        (
                            "response_line_item_id",
                            models.CharField(db_default="", max_length=36),
                        ),
                        ("response_account_id", models.CharField(db_default="", max_length=36)),
                        (
                            "response_tax_amount",
                            models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True),
                        ),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "bill_line",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="+",
                                to="minty_db.billline",
                            ),
                        ),
                        (
                            "xero_bill_sync",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.xerobillsync",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "xero_bill_sync_line",
                    },
                ),
                migrations.CreateModel(
                    name="XeroBillSyncPayload",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("request_json", models.JSONField(blank=True, null=True)),
                        ("response_json", models.JSONField(blank=True, null=True)),
                        ("request_headers", models.JSONField(blank=True, null=True)),
                        ("response_headers", models.JSONField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "xero_bill_sync",
                            models.OneToOneField(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.xerobillsync",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "xero_bill_sync_payload",
                    },
                ),
                migrations.CreateModel(
                    name="XeroContactSync",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("xero_contact_id", models.CharField(max_length=36)),
                        ("xero_org_id", models.CharField(blank=True, max_length=36, null=True)),
                        ("name", models.CharField(max_length=150)),
                        ("category", models.CharField(blank=True, max_length=50, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "xero_contact_sync",
                        "constraints": [
                            models.UniqueConstraint(
                                fields=("entity", "xero_contact_id"),
                                name="uq_xcs_entity_contact",
                            )
                        ],
                    },
                ),
                migrations.AddField(
                    model_name="reportexpense",
                    name="contact",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.xerocontactsync",
                    ),
                ),
                migrations.CreateModel(
                    name="XeroReportSync",
                    fields=[
                        (
                            "updated_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "id",
                            models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False),
                        ),
                        ("sync_status", models.CharField(blank=True, max_length=20, null=True)),
                        ("reported_at", models.DateTimeField(blank=True, null=True)),
                        ("completed_at", models.DateTimeField(blank=True, null=True)),
                        ("xero_response_text", models.TextField(blank=True, null=True)),
                        (
                            "created_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "report",
                            models.OneToOneField(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.report",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "xero_report_sync",
                    },
                ),
                migrations.AddConstraint(
                    model_name="cashinfo",
                    constraint=models.UniqueConstraint(
                        fields=("currency", "cash_value"), name="cash_info_currency_value_key"
                    ),
                ),
                migrations.AddField(
                    model_name="entitypettycashsettings",
                    name="bank_account",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.accountinfo",
                    ),
                ),
                migrations.AddField(
                    model_name="entitypettycashsettings",
                    name="cash_sale_account",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.accountinfo",
                    ),
                ),
                migrations.AddField(
                    model_name="entitypettycashsettings",
                    name="cash_sale_contact",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.xerocontactsync",
                    ),
                ),
                migrations.AddField(
                    model_name="entitypettycashsettings",
                    name="director_account",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.accountinfo",
                    ),
                ),
                migrations.AddField(
                    model_name="entitypettycashsettings",
                    name="director_contact",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.xerocontactsync",
                    ),
                ),
                migrations.AddField(
                    model_name="entitypettycashsettings",
                    name="discrepancy_account",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.accountinfo",
                    ),
                ),
                migrations.AddField(
                    model_name="entitypettycashsettings",
                    name="discrepancy_bank_account",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.accountinfo",
                    ),
                ),
                migrations.AddField(
                    model_name="entitypettycashsettings",
                    name="discrepancy_contact",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.xerocontactsync",
                    ),
                ),
                migrations.AddField(
                    model_name="entitypettycashsettings",
                    name="pettycash_account",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.accountinfo",
                    ),
                ),
                migrations.AddConstraint(
                    model_name="accountinfo",
                    constraint=models.UniqueConstraint(
                        fields=("entity", "xero_account_id"), name="uq_account_entity_xero"
                    ),
                ),
                migrations.AddConstraint(
                    model_name="billingaccountpaymentmethod",
                    constraint=models.UniqueConstraint(
                        fields=("billing_group", "stripe_payment_method_id"),
                        name="uq_bapm_group_card",
                    ),
                ),
                migrations.AddConstraint(
                    model_name="billingaccountpaymentmethod",
                    constraint=models.UniqueConstraint(
                        condition=models.Q(("is_default", True)),
                        fields=("billing_group",),
                        name="uq_bapm_one_default",
                    ),
                ),
                migrations.AddConstraint(
                    model_name="report",
                    constraint=models.UniqueConstraint(
                        fields=("entity", "transaction_date"), name="report_entity_date_key"
                    ),
                ),
                migrations.AddConstraint(
                    model_name="reportcashcount",
                    constraint=models.UniqueConstraint(fields=("report", "cash"), name="report_cash_count_uq"),
                ),
                migrations.AddConstraint(
                    model_name="reportexpenseattachment",
                    constraint=models.UniqueConstraint(
                        fields=("report_expense", "attachment"),
                        name="uq_rea_expense_attachment",
                    ),
                ),
                migrations.AddConstraint(
                    model_name="reportsale",
                    constraint=models.UniqueConstraint(fields=("report", "sale"), name="report_sale_uq"),
                ),
                migrations.AddConstraint(
                    model_name="termsconsent",
                    constraint=models.UniqueConstraint(
                        fields=("user", "terms_version"), name="uq_terms_consent_user_version"
                    ),
                ),
                migrations.AddConstraint(
                    model_name="subscriptiontransfer",
                    constraint=models.UniqueConstraint(
                        condition=models.Q(("status__in", ["pending", "charging", "charged"])),
                        fields=("entity",),
                        name="idx_st_entity_open",
                    ),
                ),
                migrations.AddConstraint(
                    model_name="subscriptionemaillog",
                    constraint=models.UniqueConstraint(fields=("event", "dedupe_key"), name="uq_sub_email_event_key"),
                ),
                migrations.AddConstraint(
                    model_name="entitymodulesubscription",
                    constraint=models.UniqueConstraint(fields=("entity", "function_code"), name="uq_ems_entity_code"),
                ),
                migrations.AddConstraint(
                    model_name="entitybillinggroup",
                    constraint=models.UniqueConstraint(
                        fields=("entity", "payer_user"),
                        name="uq_entity_billing_group_entity_payer",
                    ),
                ),
                migrations.AddConstraint(
                    model_name="entitybillingconsent",
                    constraint=models.UniqueConstraint(
                        fields=("entity", "user"), name="uq_entity_billing_consent_entity_user"
                    ),
                ),
                migrations.CreateModel(
                    name="AccountTemplate",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("country_code", minty_db.fields.CharNField(blank=True, max_length=2, null=True)),
                        (
                            "business_type",
                            minty_db.fields.PgEnumField("business_type", blank=True, max_length=7, null=True),
                        ),
                        ("uses_sales_cash", models.BooleanField(blank=True, null=True)),
                        ("code", models.CharField(blank=True, max_length=10, null=True)),
                        ("name", models.CharField(max_length=150)),
                        ("type", minty_db.fields.PgEnumField("account_type", max_length=17)),
                        ("description", models.CharField(blank=True, max_length=255, null=True)),
                        ("ticked_by_default", models.BooleanField(db_default=True)),
                        ("pettycash_default", models.BooleanField(db_default=False)),
                        ("payment_request_default", models.BooleanField(db_default=False)),
                        (
                            "pettycash_role",
                            minty_db.fields.PgEnumField("pettycash_role", blank=True, max_length=11, null=True),
                        ),
                        (
                            "is_system",
                            models.GeneratedField(
                                db_persist=True,
                                expression=models.Case(
                                    models.When(
                                        pettycash_role__in=["petty_cash", "bank", "director"], then=models.Value(True)
                                    ),
                                    default=models.Value(False),
                                ),
                                output_field=models.BooleanField(blank=True, null=True),
                            ),
                        ),
                        ("sort_order", models.IntegerField(db_default=0)),
                    ],
                    options={
                        "db_table": "account_template",
                    },
                ),
                migrations.CreateModel(
                    name="XeroContact",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("xero_org_id", models.CharField(max_length=36)),
                        ("xero_guid", models.CharField(max_length=36)),
                        ("name", models.CharField(max_length=255)),
                        ("status", models.CharField(db_default="ACTIVE", max_length=50)),
                        ("synced_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                    ],
                    options={
                        "db_table": "xero_contact",
                    },
                ),
                migrations.AddField(
                    model_name="accountinfo",
                    name="account_type",
                    field=minty_db.fields.PgEnumField("account_type", blank=True, max_length=17, null=True),
                ),
                migrations.AddField(
                    model_name="accountinfo",
                    name="merged_into",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="+",
                        to="minty_db.accountinfo",
                    ),
                ),
                migrations.AddField(
                    model_name="accountinfo",
                    name="record_status",
                    field=minty_db.fields.PgEnumField("record_status", db_default="active", max_length=8),
                ),
                migrations.AddField(
                    model_name="xerocontactsync",
                    name="merged_into",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="+",
                        to="minty_db.xerocontactsync",
                    ),
                ),
                migrations.AddField(
                    model_name="xerocontactsync",
                    name="record_status",
                    field=minty_db.fields.PgEnumField("record_status", db_default="active", max_length=8),
                ),
                migrations.AddField(
                    model_name="accountinfo",
                    name="code",
                    field=models.CharField(blank=True, max_length=10, null=True),
                ),
                migrations.AddField(
                    model_name="accountinfo",
                    name="created_by",
                    field=models.UUIDField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="accountinfo",
                    name="is_system",
                    field=models.BooleanField(db_default=False),
                ),
                migrations.AddField(
                    model_name="accountinfo",
                    name="source",
                    field=minty_db.fields.PgEnumField("record_source", db_default="xero", max_length=8),
                ),
                migrations.AddField(
                    model_name="bill",
                    name="published_contact_name",
                    field=models.CharField(blank=True, max_length=255, null=True),
                ),
                migrations.AddField(
                    model_name="billline",
                    name="account_id",
                    field=models.UUIDField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="billline",
                    name="published_account_code",
                    field=models.CharField(blank=True, max_length=10, null=True),
                ),
                migrations.AddField(
                    model_name="billline",
                    name="published_account_name",
                    field=models.CharField(blank=True, max_length=150, null=True),
                ),
                migrations.AddField(
                    model_name="entity",
                    name="business_type",
                    field=minty_db.fields.PgEnumField("business_type", blank=True, max_length=7, null=True),
                ),
                migrations.AddField(
                    model_name="entity",
                    name="setup_mode",
                    field=minty_db.fields.PgEnumField("setup_mode", blank=True, max_length=5, null=True),
                ),
                migrations.AddField(
                    model_name="entity",
                    name="uses_sales_cash",
                    field=models.BooleanField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="entity",
                    name="xero_publish_from",
                    field=models.DateField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="entity",
                    name="xero_matching",
                    field=minty_db.fields.PgEnumField("xero_matching", blank=True, max_length=12, null=True),
                ),
                migrations.AddField(
                    model_name="entity",
                    name="xero_status",
                    field=minty_db.fields.PgEnumField("xero_status", db_default="not_connected", max_length=13),
                ),
                migrations.AddField(
                    model_name="reportexpense",
                    name="published_account_code",
                    field=models.CharField(blank=True, max_length=10, null=True),
                ),
                migrations.AddField(
                    model_name="reportexpense",
                    name="published_account_name",
                    field=models.CharField(blank=True, max_length=150, null=True),
                ),
                migrations.AddField(
                    model_name="reportexpense",
                    name="published_contact_name",
                    field=models.CharField(blank=True, max_length=255, null=True),
                ),
                migrations.AddField(
                    model_name="xerocontactsync",
                    name="created_by",
                    field=models.UUIDField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="xerocontactsync",
                    name="email",
                    field=models.CharField(blank=True, max_length=255, null=True),
                ),
                migrations.AddField(
                    model_name="xerocontactsync",
                    name="is_customer",
                    field=models.BooleanField(db_default=False),
                ),
                migrations.AddField(
                    model_name="xerocontactsync",
                    name="is_supplier",
                    field=models.BooleanField(db_default=True),
                ),
                migrations.AddField(
                    model_name="xerocontactsync",
                    name="phone",
                    field=models.CharField(blank=True, max_length=50, null=True),
                ),
                migrations.AddField(
                    model_name="xerocontactsync",
                    name="source",
                    field=minty_db.fields.PgEnumField("record_source", db_default="xero", max_length=8),
                ),
                migrations.AlterField(
                    model_name="xerocontactsync",
                    name="xero_contact_id",
                    field=models.CharField(blank=True, max_length=36, null=True),
                ),
                migrations.CreateModel(
                    name="AccountChangeLog",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("entity_id", models.UUIDField()),
                        ("batch_id", models.UUIDField()),
                        ("kind", minty_db.fields.PgEnumField("record_change_kind", max_length=15)),
                        ("before_code", models.CharField(blank=True, max_length=10, null=True)),
                        ("before_name", models.CharField(blank=True, max_length=150, null=True)),
                        (
                            "before_type",
                            minty_db.fields.PgEnumField("account_type", blank=True, max_length=17, null=True),
                        ),
                        ("after_code", models.CharField(blank=True, max_length=10, null=True)),
                        ("after_name", models.CharField(blank=True, max_length=150, null=True)),
                        (
                            "after_type",
                            minty_db.fields.PgEnumField("account_type", blank=True, max_length=17, null=True),
                        ),
                        ("xero_org_id", models.CharField(blank=True, max_length=36, null=True)),
                        ("xero_guid", models.CharField(blank=True, max_length=36, null=True)),
                        ("changed_by", models.UUIDField(blank=True, null=True)),
                        ("changed_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        (
                            "account",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.accountinfo",
                            ),
                        ),
                        (
                            "merged_into",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.accountinfo",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "account_change_log",
                    },
                ),
                migrations.CreateModel(
                    name="AccountModule",
                    fields=[
                        ("updated_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        ("entity_id", models.UUIDField()),
                        ("module_code", minty_db.fields.PgEnumField("module_code", max_length=15)),
                        ("is_active", models.BooleanField(db_default=True)),
                        ("is_default", models.BooleanField(db_default=False)),
                        ("sort_order", models.IntegerField(db_default=0)),
                        ("created_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        (
                            "pk",
                            models.CompositePrimaryKey(
                                "account", "module_code", blank=True, editable=False, primary_key=True, serialize=False
                            ),
                        ),
                        (
                            "account",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.accountinfo",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "account_module",
                    },
                ),
                migrations.CreateModel(
                    name="ContactChangeLog",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("entity_id", models.UUIDField()),
                        ("batch_id", models.UUIDField()),
                        ("kind", minty_db.fields.PgEnumField("record_change_kind", max_length=15)),
                        ("before_name", models.CharField(blank=True, max_length=255, null=True)),
                        ("after_name", models.CharField(blank=True, max_length=255, null=True)),
                        ("xero_org_id", models.CharField(blank=True, max_length=36, null=True)),
                        ("xero_guid", models.CharField(blank=True, max_length=36, null=True)),
                        ("changed_by", models.UUIDField(blank=True, null=True)),
                        ("changed_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        (
                            "contact",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.xerocontactsync",
                            ),
                        ),
                        (
                            "merged_into",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.xerocontactsync",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "contact_change_log",
                    },
                ),
                migrations.CreateModel(
                    name="XeroAccount",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("xero_org_id", models.CharField(max_length=36)),
                        ("xero_guid", models.CharField(max_length=36)),
                        ("code", models.CharField(blank=True, max_length=10, null=True)),
                        ("name", models.CharField(max_length=150)),
                        ("xero_type", models.CharField(max_length=50)),
                        ("xero_class", models.CharField(blank=True, max_length=50, null=True)),
                        ("status", models.CharField(db_default="ACTIVE", max_length=50)),
                        ("bank_account_number", models.CharField(blank=True, max_length=50, null=True)),
                        ("bank_account_type", models.CharField(blank=True, max_length=50, null=True)),
                        ("synced_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "xero_account",
                    },
                ),
                migrations.CreateModel(
                    name="AccountMatchDraft",
                    fields=[
                        (
                            "account",
                            models.OneToOneField(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                primary_key=True,
                                related_name="+",
                                serialize=False,
                                to="minty_db.accountinfo",
                            ),
                        ),
                        ("entity_id", models.UUIDField()),
                        ("picked_by", models.UUIDField(blank=True, null=True)),
                        ("picked_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        (
                            "xero_account",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.xeroaccount",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "account_match_draft",
                    },
                ),
                migrations.AddField(
                    model_name="accountinfo",
                    name="xero_account_link",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="+",
                        to="minty_db.xeroaccount",
                    ),
                ),
                migrations.AddConstraint(
                    model_name="accountinfo",
                    constraint=models.UniqueConstraint(
                        deferrable=django.db.models.constraints.Deferrable["IMMEDIATE"],
                        fields=("entity", "active_xero_link"),
                        name="uq_account_active_xero_link",
                    ),
                ),
                migrations.AddConstraint(
                    model_name="accountinfo",
                    constraint=models.UniqueConstraint(fields=("id", "entity"), name="uq_account_id_entity"),
                ),
                migrations.AddField(
                    model_name="xerocontact",
                    name="entity",
                    field=models.ForeignKey(
                        db_constraint=False,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="minty_db.entity",
                    ),
                ),
                migrations.AddField(
                    model_name="xerocontactsync",
                    name="xero_contact_link",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="+",
                        to="minty_db.xerocontact",
                    ),
                ),
                migrations.AddConstraint(
                    model_name="xerocontactsync",
                    constraint=models.UniqueConstraint(fields=("id", "entity"), name="uq_contact_id_entity"),
                ),
                migrations.AddConstraint(
                    model_name="accountmodule",
                    constraint=models.UniqueConstraint(
                        condition=models.Q(("is_default", True)),
                        fields=("entity_id", "module_code"),
                        name="uq_account_module_default",
                    ),
                ),
                migrations.AddConstraint(
                    model_name="xeroaccount",
                    constraint=models.UniqueConstraint(
                        fields=("entity", "xero_org_id", "xero_guid"), name="uq_xero_account_guid"
                    ),
                ),
                migrations.AddConstraint(
                    model_name="xeroaccount",
                    constraint=models.UniqueConstraint(fields=("id", "entity"), name="uq_xero_account_id_entity"),
                ),
                migrations.AddConstraint(
                    model_name="xerocontact",
                    constraint=models.UniqueConstraint(
                        fields=("entity", "xero_org_id", "xero_guid"), name="uq_xero_contact_guid"
                    ),
                ),
                migrations.AddConstraint(
                    model_name="xerocontact",
                    constraint=models.UniqueConstraint(fields=("id", "entity"), name="uq_xero_contact_id_entity"),
                ),
                migrations.AddField(
                    model_name="accountinfo",
                    name="active_xero_link",
                    field=models.GeneratedField(
                        db_persist=True,
                        expression=models.Case(
                            models.When(record_status="active", then=models.F("xero_account_link_id")),
                            default=models.Value(None),
                        ),
                        output_field=models.UUIDField(blank=True, null=True),
                    ),
                ),
                migrations.AddField(
                    model_name="accountinfo",
                    name="account_class",
                    field=models.GeneratedField(
                        db_column="class",
                        db_persist=True,
                        expression=models.Case(
                            models.When(account_type__isnull=True, then=models.Value(None)),
                            models.When(
                                account_type__in=["bank", "current", "fixed", "inventory", "noncurrent", "prepayment"],
                                then=models.Value("asset"),
                            ),
                            models.When(
                                account_type__in=["current_liability", "liability", "term_liability"],
                                then=models.Value("liability"),
                            ),
                            models.When(account_type="equity", then=models.Value("equity")),
                            models.When(
                                account_type__in=["sales", "revenue", "other_income"], then=models.Value("revenue")
                            ),
                            default=models.Value("expense"),
                        ),
                        output_field=minty_db.fields.PgEnumField("account_class", blank=True, max_length=9, null=True),
                    ),
                ),
                migrations.AddField(
                    model_name="entity",
                    name="archived_at",
                    field=models.DateTimeField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="entity",
                    name="archived_by_user",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.user",
                    ),
                ),
                migrations.AddField(
                    model_name="entity",
                    name="subscriber_user",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.user",
                    ),
                ),
                migrations.AddField(
                    model_name="entity",
                    name="sells_electronic",
                    field=models.BooleanField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="entity",
                    name="sells_delivery",
                    field=models.BooleanField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="entitypettycashsettings",
                    name="electronic_sale_account",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.accountinfo",
                    ),
                ),
                migrations.AddField(
                    model_name="entitypettycashsettings",
                    name="delivery_sale_account",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.accountinfo",
                    ),
                ),
                migrations.AddConstraint(
                    model_name="entity",
                    constraint=models.UniqueConstraint(
                        condition=models.Q(("status", "disconnected"), _negated=True),
                        fields=("xero_org_id",),
                        name="uq_entities_connected_xero_org",
                    ),
                ),
                migrations.CreateModel(
                    name="AiPolicy",
                    fields=[
                        ("updated_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        ("id", models.IntegerField(primary_key=True, serialize=False)),
                        ("primary_model", models.CharField(max_length=100)),
                        ("backup_model", models.CharField(blank=True, max_length=100, null=True)),
                        ("default_grant", models.JSONField(blank=True, null=True)),
                        ("limit_rules", models.JSONField()),
                        ("updated_by", models.CharField(blank=True, max_length=255, null=True)),
                    ],
                    options={
                        "db_table": "ai_policy",
                    },
                ),
                migrations.CreateModel(
                    name="AiGrant",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("tokens_total", models.IntegerField(blank=True, null=True)),
                        ("reads_total", models.IntegerField(blank=True, null=True)),
                        ("expires_at", models.DateTimeField(blank=True, null=True)),
                        ("source", models.CharField(db_default="manual", max_length=10)),
                        ("granted_by", models.CharField(blank=True, max_length=255, null=True)),
                        ("note", models.CharField(blank=True, max_length=255, null=True)),
                        ("created_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "ai_grant",
                    },
                ),
                migrations.CreateModel(
                    name="AiRead",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("module", models.CharField(max_length=20)),
                        ("status", models.CharField(db_default="pending", max_length=10)),
                        ("reason", models.CharField(blank=True, max_length=40, null=True)),
                        ("model_answered", models.CharField(blank=True, max_length=100, null=True)),
                        ("attempts", models.CharField(blank=True, max_length=400, null=True)),
                        ("tokens_in", models.IntegerField(db_default=0)),
                        ("tokens_out", models.IntegerField(db_default=0)),
                        ("tokens_thought", models.IntegerField(db_default=0)),
                        ("tokens_cached", models.IntegerField(db_default=0)),
                        ("estimated_cost", models.DecimalField(blank=True, decimal_places=6, max_digits=12, null=True)),
                        ("latency_ms", models.IntegerField(blank=True, null=True)),
                        ("created_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        ("finished_at", models.DateTimeField(blank=True, null=True)),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "grant",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="+",
                                to="minty_db.aigrant",
                            ),
                        ),
                        (
                            "user",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="+",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "ai_read",
                    },
                ),
                migrations.AddConstraint(
                    model_name="aigrant",
                    constraint=models.UniqueConstraint(
                        condition=models.Q(("source", "default")), fields=("entity",), name="uq_ai_grant_one_default"
                    ),
                ),
                migrations.AddField(
                    model_name="report",
                    name="edit_version",
                    field=models.IntegerField(db_default=0),
                ),
                migrations.AddField(
                    model_name="report",
                    name="saved_by_user",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.user",
                    ),
                ),
                migrations.CreateModel(
                    name="MintyMerge",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("kind", models.CharField(max_length=10)),
                        ("merged_id", models.UUIDField()),
                        ("kept_id", models.UUIDField()),
                        ("reason", models.CharField(max_length=20)),
                        ("merged_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "merged_by_user",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="+",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "minty_merge",
                    },
                ),
                migrations.CreateModel(
                    name="MintyMergeRecord",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("table_name", models.CharField(max_length=63)),
                        ("column_name", models.CharField(max_length=63)),
                        ("record_id", models.UUIDField()),
                        (
                            "merge",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.mintymerge",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "minty_merge_record",
                    },
                ),
                migrations.AddField(
                    model_name="reportexpense",
                    name="original_currency",
                    field=minty_db.fields.CharNField(blank=True, max_length=3, null=True),
                ),
                migrations.AddField(
                    model_name="reportexpense",
                    name="original_amount",
                    field=models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                ),
                migrations.AddField(
                    model_name="reportexpense",
                    name="exchange_rate",
                    field=models.DecimalField(blank=True, decimal_places=10, max_digits=20, null=True),
                ),
                migrations.AddField(
                    model_name="reportexpense",
                    name="exchange_rate_date",
                    field=models.DateField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="reportexpense",
                    name="exchange_rate_basis",
                    field=models.CharField(blank=True, max_length=16, null=True),
                ),
                migrations.AddField(
                    model_name="reportexpense",
                    name="exchange_rate_source",
                    field=models.CharField(blank=True, max_length=32, null=True),
                ),
                migrations.AddField(
                    model_name="bill",
                    name="original_currency",
                    field=minty_db.fields.CharNField(blank=True, max_length=3, null=True),
                ),
                migrations.AddField(
                    model_name="bill",
                    name="original_amount",
                    field=models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                ),
                migrations.AddField(
                    model_name="bill",
                    name="exchange_rate",
                    field=models.DecimalField(blank=True, decimal_places=10, max_digits=20, null=True),
                ),
                migrations.AddField(
                    model_name="bill",
                    name="exchange_rate_date",
                    field=models.DateField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="bill",
                    name="exchange_rate_basis",
                    field=models.CharField(blank=True, max_length=16, null=True),
                ),
                migrations.AddField(
                    model_name="bill",
                    name="exchange_rate_source",
                    field=models.CharField(blank=True, max_length=32, null=True),
                ),
                migrations.AddField(
                    model_name="aipolicy",
                    name="receipt_reader_on",
                    field=models.BooleanField(db_default=False),
                ),
                migrations.AddField(
                    model_name="aipolicy",
                    name="invoice_reader_on",
                    field=models.BooleanField(db_default=False),
                ),
                migrations.AddField(
                    model_name="aipolicy",
                    name="timeout_s",
                    field=models.IntegerField(db_default=25),
                ),
                migrations.AddField(
                    model_name="aipolicy",
                    name="max_output_tokens",
                    field=models.IntegerField(db_default=4096),
                ),
                migrations.AddField(
                    model_name="aipolicy",
                    name="thinking_level",
                    field=models.CharField(db_default="low", max_length=10),
                ),
                migrations.AddField(
                    model_name="aipolicy",
                    name="max_file_mb",
                    field=models.IntegerField(db_default=10),
                ),
                migrations.AddField(
                    model_name="aigrant",
                    name="ended_at",
                    field=models.DateTimeField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="aigrant",
                    name="ended_by",
                    field=models.CharField(blank=True, max_length=255, null=True),
                ),
                migrations.AlterField(
                    model_name="accountmatchdraft",
                    name="xero_account",
                    field=models.OneToOneField(
                        db_constraint=False,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="minty_db.xeroaccount",
                    ),
                ),
                migrations.CreateModel(
                    name="ContactMatchDraft",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("slot", models.CharField(blank=True, max_length=20, null=True)),
                        ("add_to_xero", models.BooleanField(db_default=False)),
                        ("picked_by", models.UUIDField(blank=True, null=True)),
                        ("picked_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        (
                            "contact",
                            models.OneToOneField(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.xerocontactsync",
                            ),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "xero_contact",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.xerocontact",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "contact_match_draft",
                        "constraints": [
                            models.UniqueConstraint(fields=("entity", "slot"), name="uq_contact_match_slot")
                        ],
                    },
                ),
                migrations.AddField(
                    model_name="aipolicy",
                    name="model_prices",
                    field=models.JSONField(),
                ),
                migrations.AddField(
                    model_name="entitypettycashsettings",
                    name="opening_skipped_at",
                    field=models.DateTimeField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="entitysetupsummary",
                    name="opening_skipped_at",
                    field=models.DateTimeField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="accountinfo",
                    name="minty_changed_at",
                    field=models.DateTimeField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="xerocontactsync",
                    name="minty_changed_at",
                    field=models.DateTimeField(blank=True, null=True),
                ),
                migrations.AddConstraint(
                    model_name="aigrant",
                    constraint=models.UniqueConstraint(
                        condition=models.Q(("source", "trial")), fields=("entity",), name="uq_ai_grant_one_trial"
                    ),
                ),
                migrations.AddConstraint(
                    model_name="aigrant",
                    constraint=models.UniqueConstraint(
                        condition=models.Q(("source", "cycle")),
                        fields=("entity", "expires_at"),
                        name="uq_ai_grant_cycle",
                    ),
                ),
                migrations.AddField(
                    model_name="aipolicy",
                    name="cycle_tokens",
                    field=models.IntegerField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="aigrant",
                    name="hkd_total",
                    field=models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True),
                ),
                migrations.AddField(
                    model_name="aipolicy",
                    name="cycle_hkd",
                    field=models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True),
                ),
                migrations.AddField(
                    model_name="aipolicy",
                    name="hkd_per_usd",
                    field=models.DecimalField(db_default=Decimal("7.8455"), decimal_places=4, max_digits=10),
                ),
                migrations.AddField(
                    model_name="airead",
                    name="cost_hkd",
                    field=models.DecimalField(blank=True, decimal_places=6, max_digits=12, null=True),
                ),
                migrations.AddField(
                    model_name="termsconsent",
                    name="document",
                    field=models.CharField(db_default="terms", max_length=32),
                ),
                migrations.RemoveConstraint(
                    model_name="termsconsent",
                    name="uq_terms_consent_user_version",
                ),
                migrations.AddConstraint(
                    model_name="termsconsent",
                    constraint=models.UniqueConstraint(
                        fields=("user", "terms_version", "document"), name="uq_terms_consent_user_document_version"
                    ),
                ),
                migrations.AddField(
                    model_name="user",
                    name="beta_account",
                    field=models.BooleanField(db_default=False),
                ),
                migrations.CreateModel(
                    name="MarketingConsent",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("opted_in", models.BooleanField()),
                        ("wording_version", models.CharField(max_length=32)),
                        ("scope", models.CharField(max_length=64)),
                        ("source", models.CharField(max_length=32)),
                        ("changed_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        ("ip_address", models.CharField(blank=True, max_length=45, null=True)),
                        ("user_agent", models.CharField(blank=True, max_length=512, null=True)),
                        (
                            "user",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "marketing_consent",
                    },
                ),
                migrations.AddField(
                    model_name="aipolicy",
                    name="user_reads_per_minute",
                    field=models.IntegerField(blank=True, db_default=10, null=True),
                ),
                migrations.RemoveField(
                    model_name="aipolicy",
                    name="default_grant",
                ),
                migrations.RemoveField(
                    model_name="aipolicy",
                    name="cycle_tokens",
                ),
                migrations.RemoveField(
                    model_name="aipolicy",
                    name="limit_rules",
                ),
                migrations.AddField(
                    model_name="report",
                    name="deposit_correction",
                    field=models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True),
                ),
                migrations.CreateModel(
                    name="EntityView",
                    fields=[
                        (
                            "viewed_at",
                            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
                        ),
                        (
                            "pk",
                            models.CompositePrimaryKey(
                                "user",
                                "entity",
                                blank=True,
                                editable=False,
                                primary_key=True,
                                serialize=False,
                            ),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "user",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "entity_view",
                    },
                ),
                # v0.28: many Minty accounts to one Xero account
                migrations.RemoveConstraint(model_name="accountinfo", name="uq_account_entity_xero"),
                migrations.RemoveConstraint(model_name="accountinfo", name="uq_account_active_xero_link"),
                migrations.AlterField(
                    model_name="accountmatchdraft",
                    name="xero_account",
                    field=models.ForeignKey(
                        db_constraint=False,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="minty_db.xeroaccount",
                    ),
                ),
                migrations.AlterField(
                    model_name="entity",
                    name="xero_matching",
                    field=minty_db.fields.PgEnumField("xero_matching", blank=True, max_length=14, null=True),
                ),
                # v0.29: per-module trial activation and consent history
                migrations.AddField(
                    model_name="entitymodulesubscription",
                    name="confirmed_at",
                    field=models.DateTimeField(blank=True, null=True),
                ),
                migrations.RemoveConstraint(
                    model_name="entitybillingconsent", name="uq_entity_billing_consent_entity_user"
                ),
                migrations.AddField(
                    model_name="entitybillingconsent",
                    name="function_code",
                    field=minty_db.fields.PgEnumField("module_code", blank=True, max_length=15, null=True),
                ),
                migrations.AddField(
                    model_name="entitybillingconsent",
                    name="action",
                    field=models.CharField(blank=True, max_length=10, null=True),
                ),
                migrations.AddField(
                    model_name="entitybillingconsent",
                    name="actor_user",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.user",
                    ),
                ),
                migrations.AddField(
                    model_name="entitybillingconsent",
                    name="plan",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="+",
                        to="minty_db.billingplan",
                    ),
                ),
                migrations.AddField(
                    model_name="entitybillingconsent",
                    name="amount",
                    field=models.IntegerField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="entitybillingconsent",
                    name="currency",
                    field=minty_db.fields.CharNField(blank=True, max_length=3, null=True),
                ),
                migrations.AlterField(
                    model_name="subscriptionauditlog",
                    name="payer_user",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="+",
                        to="minty_db.user",
                    ),
                ),
                # v0.29 (2026-12-12): who changed the Petty Cash start date or opening balance
                migrations.CreateModel(
                    name="PettycashSettingsHistory",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("field", models.CharField(max_length=32)),
                        ("old_value", models.TextField(blank=True, null=True)),
                        ("new_value", models.TextField(blank=True, null=True)),
                        ("created_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "user",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="+",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "pettycash_settings_history",
                    },
                ),
                # v0.30 (2026-12-12): the unpaid days of a terminated paid module
                migrations.CreateModel(
                    name="SubscriptionArrears",
                    fields=[
                        ("updated_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("function_code", minty_db.fields.PgEnumField("module_code", max_length=15)),
                        ("period_start", models.DateTimeField()),
                        ("period_end", models.DateTimeField()),
                        ("ended_at", models.DateTimeField()),
                        ("amount", models.IntegerField()),
                        ("unit_amount", models.IntegerField()),
                        ("currency", minty_db.fields.CharNField(max_length=3)),
                        ("state", models.CharField(db_default="owed", max_length=10)),
                        ("settled_at", models.DateTimeField(blank=True, null=True)),
                        ("created_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "payer_user",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="+",
                                to="minty_db.user",
                            ),
                        ),
                        (
                            "billing_group",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="+",
                                to="minty_db.payerbillinggroup",
                            ),
                        ),
                        (
                            "source_invoice",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.DO_NOTHING,
                                related_name="+",
                                to="minty_db.subscriptioninvoice",
                            ),
                        ),
                        (
                            "settled_invoice",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="+",
                                to="minty_db.subscriptioninvoice",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "subscription_arrears",
                        "constraints": [
                            models.UniqueConstraint(
                                fields=("entity", "function_code", "source_invoice"),
                                name="uq_sa_invoice_entity_code",
                            )
                        ],
                    },
                ),
                # v0.32 (2026-12-12): invite + transfer in one step
                migrations.AlterField(
                    model_name="subscriptiontransfer",
                    name="to_user",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="transfers_received",
                        to="minty_db.user",
                    ),
                ),
                migrations.AddField(
                    model_name="subscriptiontransfer",
                    name="invitation",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.invitation",
                    ),
                ),
                # v0.34 (2026-12-21): a pop-up a person closed
                migrations.CreateModel(
                    name="NoticeDismissal",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("notice_key", models.CharField(max_length=200)),
                        ("dismissed_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        (
                            "user",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.user",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "notice_dismissal",
                        "constraints": [models.UniqueConstraint(fields=("user", "notice_key"), name="uq_nd_user_key")],
                    },
                ),
                # v0.35 (2026-12-21): the bank a company cash addition comes from
                migrations.AddField(
                    model_name="entitypettycashsettings",
                    name="cash_addition_bank_account",
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="minty_db.accountinfo",
                    ),
                ),
                # v0.39 (2026-12-22): page events and errors
                migrations.CreateModel(
                    name="UiEvent",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("client_event_id", models.UUIDField(unique=True)),
                        ("occurred_at", models.DateTimeField()),
                        ("received_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        ("app", models.CharField(max_length=16)),
                        ("service", models.CharField(blank=True, max_length=24, null=True)),
                        (
                            "module_code",
                            minty_db.fields.PgEnumField("module_code", blank=True, max_length=15, null=True),
                        ),
                        ("session_id", models.UUIDField(blank=True, null=True)),
                        ("anonymous_id", models.UUIDField(blank=True, null=True)),
                        ("request_id", models.UUIDField(blank=True, null=True)),
                        ("event_type", models.CharField(max_length=16)),
                        ("screen", models.CharField(blank=True, max_length=120, null=True)),
                        ("from_screen", models.CharField(blank=True, max_length=120, null=True)),
                        ("duration_ms", models.IntegerField(blank=True, null=True)),
                        ("error_code", models.CharField(blank=True, max_length=64, null=True)),
                        ("error_class", models.CharField(blank=True, max_length=80, null=True)),
                        ("error_location", models.CharField(blank=True, max_length=160, null=True)),
                        ("stack_hash", models.CharField(blank=True, max_length=16, null=True)),
                        ("error_message", models.CharField(blank=True, max_length=300, null=True)),
                        ("endpoint", models.CharField(blank=True, max_length=120, null=True)),
                        ("http_method", models.CharField(blank=True, max_length=8, null=True)),
                        ("http_status", models.SmallIntegerField(blank=True, null=True)),
                        ("job_name", models.CharField(blank=True, max_length=48, null=True)),
                        ("device", models.CharField(blank=True, max_length=8, null=True)),
                        ("app_version", models.CharField(blank=True, max_length=32, null=True)),
                        (
                            "entity_role",
                            minty_db.fields.PgEnumField("entity_role", blank=True, max_length=12, null=True),
                        ),
                        ("xero_connected", models.BooleanField(blank=True, null=True)),
                        (
                            "plan_phase",
                            minty_db.fields.PgEnumField("subscription_phase", blank=True, max_length=16, null=True),
                        ),
                        ("props", models.JSONField(blank=True, null=True)),
                        ("is_internal", models.BooleanField(db_default=False)),
                        (
                            "user",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="+",
                                to="minty_db.user",
                            ),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "ui_event",
                    },
                ),
                # v0.40 (2026-12-23): what the AI answered and what the person saved
                migrations.CreateModel(
                    name="AiReadAnswer",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("module", models.CharField(max_length=20)),
                        ("answer", models.JSONField()),
                        ("submitted", models.JSONField(blank=True, null=True)),
                        ("submitted_at", models.DateTimeField(blank=True, null=True)),
                        ("created_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        (
                            "ai_read",
                            models.OneToOneField(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.airead",
                            ),
                        ),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "user",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="+",
                                to="minty_db.user",
                            ),
                        ),
                        (
                            "report_expense",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="+",
                                to="minty_db.reportexpense",
                            ),
                        ),
                        (
                            "bill",
                            models.ForeignKey(
                                blank=True,
                                db_constraint=False,
                                null=True,
                                on_delete=django.db.models.deletion.SET_NULL,
                                related_name="+",
                                to="minty_db.bill",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "ai_read_answer",
                        "constraints": [
                            models.UniqueConstraint(
                                condition=models.Q(("bill__isnull", False)), fields=("bill",), name="uq_aira_bill"
                            ),
                            models.UniqueConstraint(
                                condition=models.Q(("report_expense__isnull", False)),
                                fields=("report_expense",),
                                name="uq_aira_expense",
                            ),
                        ],
                    },
                ),
                # v0.41 (2026-12-24): one shared Xero call budget per organisation
                migrations.CreateModel(
                    name="XeroRateBudget",
                    fields=[
                        ("xero_org_id", models.UUIDField(primary_key=True, serialize=False)),
                        ("tokens", models.DecimalField(decimal_places=3, max_digits=8)),
                        ("refilled_at", models.DateTimeField()),
                    ],
                    options={
                        "db_table": "xero_rate_budget",
                    },
                ),
                # v0.42 (2026-12-24): each contact's Xero link per organisation
                migrations.CreateModel(
                    name="XeroContactOrgLink",
                    fields=[
                        ("id", models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                        ("xero_org_id", models.CharField(max_length=36)),
                        ("xero_contact_id", models.CharField(max_length=36)),
                        ("linked_at", models.DateTimeField(db_default=django.db.models.functions.datetime.Now())),
                        (
                            "entity",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.entity",
                            ),
                        ),
                        (
                            "contact",
                            models.ForeignKey(
                                db_constraint=False,
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="+",
                                to="minty_db.xerocontactsync",
                            ),
                        ),
                    ],
                    options={
                        "db_table": "xero_contact_org_link",
                        "constraints": [
                            models.UniqueConstraint(fields=("contact", "xero_org_id"), name="uq_xcol_contact_org"),
                            models.UniqueConstraint(
                                fields=("entity", "xero_org_id", "xero_contact_id"), name="uq_xcol_org_xero_contact"
                            ),
                        ],
                    },
                ),
            ],
        ),
    ]
