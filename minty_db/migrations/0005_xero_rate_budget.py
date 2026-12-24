"""xero_rate_budget (the user, 2026-12-24; v0.41): one shared Xero call budget per organisation for
every service and worker. Runs patches/2026-12-24_xero_rate_budget.sql; skipped where the table
already exists (a fresh build from 01_schema_rebased.sql has it).
"""

from django.db import migrations

from minty_db.operations import RunPatch


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("minty_db", "0004_ai_read_answer")]

    operations = [
        RunPatch(
            "2026-12-24_xero_rate_budget.sql",
            skip_if="SELECT to_regclass('xero_rate_budget') IS NOT NULL",
        ),
    ]
