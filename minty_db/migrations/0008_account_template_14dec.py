"""DATA: the starter chart becomes the 14 Dec 2026 chart (242 rows). Re-runnable: the same rows.

Runs minty_db/schema/patches/2026-12-23_account_template_14dec.sql (still runnable by hand with `python -m minty_db patch`)."""

from django.db import migrations

from minty_db.operations import RunPatch


class Migration(migrations.Migration):
    dependencies = [("minty_db", "0007_ui_event")]

    operations = [
        RunPatch("2026-12-23_account_template_14dec.sql"),
    ]
