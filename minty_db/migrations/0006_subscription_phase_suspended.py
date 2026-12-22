"""subscription_phase gains 'suspended' (v0.38). Re-runnable. After it, run subscription-api's
`python manage.py backfill_suspended` once per database.

Runs minty_db/schema/patches/2026-12-21_subscription_phase_suspended.sql (still runnable by hand with `python -m minty_db patch`)."""

from django.db import migrations

from minty_db.operations import RunPatch


class Migration(migrations.Migration):
    dependencies = [("minty_db", "0005_business_type_required")]

    operations = [
        RunPatch("2026-12-21_subscription_phase_suspended.sql"),
    ]
