"""ai_read_answer (the user, 2026-12-23; v0.40): what the AI answered on a read and what the person
finally saved. Runs patches/2026-12-23_ai_read_answer.sql; skipped where the table already exists
(a fresh build from 01_schema_rebased.sql has it).
"""

from django.db import migrations

from minty_db.operations import RunPatch


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("minty_db", "0003_seed_catalogue")]

    operations = [
        RunPatch(
            "2026-12-23_ai_read_answer.sql",
            skip_if="SELECT to_regclass('ai_read_answer') IS NOT NULL",
        ),
    ]
