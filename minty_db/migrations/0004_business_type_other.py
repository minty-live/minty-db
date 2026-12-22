"""business_type gains 'other' (v0.37, part 1 of 2). Re-runnable: ADD VALUE IF NOT EXISTS.

Runs minty_db/schema/patches/2026-12-21_business_type_other.sql (still runnable by hand with `python -m minty_db patch`)."""

from django.db import migrations

from minty_db.operations import RunPatch


class Migration(migrations.Migration):
    dependencies = [("minty_db", "0003_notice_dismissal")]

    operations = [
        RunPatch("2026-12-21_business_type_other.sql"),
    ]
