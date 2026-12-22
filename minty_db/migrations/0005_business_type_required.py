"""A live company must have a business type (v0.37, part 2 of 2: its own transaction, after 0004).

Runs minty_db/schema/patches/2026-12-21_business_type_required.sql (still runnable by hand with `python -m minty_db patch`)."""

from django.db import migrations

from minty_db.operations import RunPatch


class Migration(migrations.Migration):
    dependencies = [("minty_db", "0004_business_type_other")]

    operations = [
        RunPatch(
            "2026-12-21_business_type_required.sql",
            skip_if=(
                "SELECT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_entities_business_type_live' AND "
                "connamespace = current_schema()::regnamespace)"
            ),
        ),
    ]
