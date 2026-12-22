"""ui_event: usage and error tracking (v0.39).

Runs minty_db/schema/patches/2026-12-22_ui_event.sql (still runnable by hand with `python -m minty_db patch`)."""

from django.db import migrations

from minty_db.operations import RunPatch


class Migration(migrations.Migration):
    dependencies = [("minty_db", "0006_subscription_phase_suspended")]

    operations = [
        RunPatch(
            "2026-12-22_ui_event.sql",
            skip_if=("SELECT to_regclass('ui_event') IS NOT NULL"),
        ),
    ]
