"""A company's cash additions can come from their own bank account (v0.35).

Runs minty_db/schema/patches/2026-12-21_cash_addition_bank.sql (still runnable by hand with `python -m minty_db patch`)."""

from django.db import migrations

from minty_db.operations import RunPatch


class Migration(migrations.Migration):
    dependencies = [("minty_db", "0001_initial")]

    operations = [
        RunPatch(
            "2026-12-21_cash_addition_bank.sql",
            skip_if=(
                "SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() AND "
                "table_name = 'entity_pettycash_settings' AND "
                "column_name = 'cash_addition_bank_account_id')"
            ),
        ),
    ]
