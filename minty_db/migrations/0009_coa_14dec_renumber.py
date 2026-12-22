"""DATA: companies' Auto Fill accounts move to the 14 Dec chart, by name; refused on a clash.
Re-runnable: a second run finds no old names. After 0008.

Runs minty_db/schema/patches/2026-12-21_coa_14dec_renumber.sql (still runnable by hand with `python -m minty_db patch`)."""

from django.db import migrations

from minty_db.operations import RunPatch


class Migration(migrations.Migration):
    dependencies = [("minty_db", "0008_account_template_14dec")]

    operations = [
        RunPatch("2026-12-21_coa_14dec_renumber.sql"),
    ]
