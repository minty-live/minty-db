"""The seed data (the user, 2026-12-23): seed_catalogue.sql - currencies, countries, cash
denominations, roles, modules, Minty's sales methods, the starter chart, the plans, the billing
policy and the AI policy - so `migrate` alone turns an empty database into a usable one.

Every insert is ON CONFLICT DO NOTHING: on production, prestaging and local copies, which already
hold these rows, it changes nothing (production's reference rows equalled the file on 2026-12-23).
The file commits its own transaction, so the migration is not atomic. Pinned by
tests/test_cold_start.py.
"""

from django.db import migrations

from minty_db.operations import RunSeedFile


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("minty_db", "0002_release_2026_12_23")]

    operations = [RunSeedFile()]
