"""The next production release: every migration production does not have yet, in one migration (the
user, 2026-12-22: one migration per live patch; squashed 2026-12-24 on the user's word). It replaces
0003_seed_catalogue, 0004_ai_read_answer and 0005_xero_rate_budget as first written. On 2026-12-24
none of the three was recorded on local `postgres`, prestaging or live (all at 0002), so every
database runs this one whole; one that ran the three counts it as applied.

Not atomic: the seed file commits its own transaction and each patch runs as its own.

In order:
- seed_catalogue.sql (`RunSeedFile`): every insert ON CONFLICT DO NOTHING, so it changes nothing
  where the reference rows are already there (production's equalled the file on 2026-12-23). Never
  dry-run the seed file with `patch` (it commits its own transaction).
- 2026-12-23_ai_read_answer.sql: skipped where the table exists (live, prestaging and local had the
  patch run by hand on 2026-12-23).
- 2026-12-24_xero_rate_budget.sql: skipped where the table exists (prestaging and local by hand on
  2026-12-24; NOT on live - this creates it there, BEFORE the three APIs that use the gate deploy).
- 2026-12-24_xero_contact_org_link.sql: skipped where the table exists (each contact's Xero link per
  organisation, backfilled; NOT on live - this creates it there, BEFORE accounts-api deploys).

A patch added before the release gets its own migration (0004) while developing, as before - a
database that recorded this one would never run a patch added to it. At the release, fold it in:
its RunPatch at the end here, ``("minty_db", "0004_...")`` added to ``replaces``, its file deleted.
That is safe because applying a squashed migration also records the names it replaces. The name
stays at the release: a database that recorded it would otherwise run it again.
"""

from django.db import migrations

from minty_db.operations import RunPatch, RunSeedFile


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("minty_db", "0002_release_2026_12_23")]

    replaces = [
        ("minty_db", "0003_seed_catalogue"),
        ("minty_db", "0004_ai_read_answer"),
        ("minty_db", "0005_xero_rate_budget"),
    ]

    operations = [
        RunSeedFile(),
        RunPatch(
            "2026-12-23_ai_read_answer.sql",
            skip_if="SELECT to_regclass('ai_read_answer') IS NOT NULL",
        ),
        RunPatch(
            "2026-12-24_xero_rate_budget.sql",
            skip_if="SELECT to_regclass('xero_rate_budget') IS NOT NULL",
        ),
        RunPatch(
            "2026-12-24_xero_contact_org_link.sql",
            skip_if="SELECT to_regclass('xero_contact_org_link') IS NOT NULL",
        ),
    ]
