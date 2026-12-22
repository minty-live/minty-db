"""notice_dismissal: the hub pop-ups dismissed on the server, one row per checkpoint (v0.34).

Runs minty_db/schema/patches/2026-12-21_notice_dismissal.sql (still runnable by hand with `python -m minty_db patch`)."""

from django.db import migrations

from minty_db.operations import RunPatch


class Migration(migrations.Migration):
    dependencies = [("minty_db", "0002_cash_addition_bank")]

    operations = [
        RunPatch(
            "2026-12-21_notice_dismissal.sql",
            skip_if=("SELECT to_regclass('notice_dismissal') IS NOT NULL"),
        ),
    ]
