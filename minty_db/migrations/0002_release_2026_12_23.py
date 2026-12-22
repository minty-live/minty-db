"""The 23 Dec 2026 release: every patch production does not have yet, in one migration (the user,
2026-12-22: squash the unapplied migrations into 0002). It replaces 0002-0009 as first written;
local `postgres` and prestaging had all eight recorded, so Django counts this one as applied there.

Not atomic: each patch runs as its own transaction (one execute of its file), so the enum value
business_type_other adds is committed before business_type_required uses it. A failure
stops there; the patches before it stay applied, and `migrate` again skips them (skip_if) or
re-runs them (re-runnable ones). After it, run subscription-api's
`python manage.py backfill_suspended` once per database.

Patches, in order (each still runnable alone with `python -m minty_db patch` for its dry run):
- 2026-12-21_cash_addition_bank.sql
- 2026-12-21_notice_dismissal.sql
- 2026-12-21_business_type_other.sql (re-runnable)
- 2026-12-21_business_type_required.sql
- 2026-12-21_subscription_phase_suspended.sql (re-runnable)
- 2026-12-22_ui_event.sql
- 2026-12-23_account_template_14dec.sql (re-runnable)
- 2026-12-21_coa_14dec_renumber.sql (re-runnable)
"""

from django.db import migrations

from minty_db.operations import RunPatch


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("minty_db", "0001_initial")]

    replaces = [
        ("minty_db", "0002_cash_addition_bank"),
        ("minty_db", "0003_notice_dismissal"),
        ("minty_db", "0004_business_type_other"),
        ("minty_db", "0005_business_type_required"),
        ("minty_db", "0006_subscription_phase_suspended"),
        ("minty_db", "0007_ui_event"),
        ("minty_db", "0008_account_template_14dec"),
        ("minty_db", "0009_coa_14dec_renumber"),
    ]

    operations = [
        RunPatch(
            "2026-12-21_cash_addition_bank.sql",
            skip_if="SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'entity_pettycash_settings' AND column_name = 'cash_addition_bank_account_id')",
        ),
        RunPatch(
            "2026-12-21_notice_dismissal.sql",
            skip_if="SELECT to_regclass('notice_dismissal') IS NOT NULL",
        ),
        RunPatch("2026-12-21_business_type_other.sql"),
        RunPatch(
            "2026-12-21_business_type_required.sql",
            skip_if="SELECT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_entities_business_type_live' AND connamespace = current_schema()::regnamespace)",
        ),
        RunPatch("2026-12-21_subscription_phase_suspended.sql"),
        RunPatch(
            "2026-12-22_ui_event.sql",
            skip_if="SELECT to_regclass('ui_event') IS NOT NULL",
        ),
        RunPatch("2026-12-23_account_template_14dec.sql"),
        RunPatch("2026-12-21_coa_14dec_renumber.sql"),
    ]
