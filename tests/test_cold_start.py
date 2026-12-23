"""A cold start (the user, 2026-12-23): an empty database becomes a usable one with minty-db alone.
``migrate`` builds the schema, runs every migration and, in 0003_seed_catalogue, seeds it from
seed_catalogue.sql, the one seed file: currencies, countries, cash denominations, roles, modules,
Minty's sales methods, the starter chart, the plans, the billing policy and the AI policy. The file
also runs by hand, and a second run changes nothing."""

import os

from tests.conftest import postgres_only
from tests.test_schema import ROOT, _run_cli

CHART_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-23_account_template_14dec.sql"

#: Rows (and active rows) a cold start holds: production's reference data on 2026-12-23.
EXPECTED = {
    "currency_info": (168, 4),
    "country_info": (249, 206),
    "cash_info": (37, 37),
    "role": (6, None),
    "entity_function": (2, 0),
    "sale_info": (14, 14),
    "billing_plan": (3, 3),
    "billing_policy": (1, None),
    "ai_policy": (1, None),
    "account_template": (242, None),
}
ACTIVE = {
    "currency_info": "is_active",
    "country_info": "is_active",
    "cash_info": "is_active",
    "entity_function": "is_active",
    "sale_info": "enabled",
    "billing_plan": "is_active",
}


def _counts(conn, schema="pettycashv3") -> dict[str, tuple]:
    cur = conn.cursor()
    out = {}
    for table in EXPECTED:
        cur.execute(f"SELECT count(*) FROM {schema}.{table}")
        total = cur.fetchone()[0]
        active = None
        if table in ACTIVE:
            cur.execute(f"SELECT count(*) FROM {schema}.{table} WHERE {ACTIVE[table]}")
            active = cur.fetchone()[0]
        out[table] = (total, active)
    return out


def _empty_database(name: str) -> str:
    """A new, empty database called ``name``; returns its URI (no schema)."""
    from minty_db.testing import pg

    server = pg.server_uri()
    pg.drop_database(name)
    admin = pg.connect(pg.with_database(server, "postgres"))
    admin.cursor().execute(f'CREATE DATABASE "{name}"')
    admin.close()
    return pg.with_database(server, name)


@postgres_only
def test_a_cold_start_needs_only_migrate():
    from minty_db import CATALOGUE_SQL
    from minty_db.testing import pg

    name = f"{os.environ.get('MINTY_TEST_PG_DBNAME', 'minty_test')}_cold_start"
    try:
        uri = _empty_database(name)
        url = uri + "?schema=pettycashv3"
        out = _run_cli("migrate", database_url=url)
        assert out.returncode == 0, out.stdout + out.stderr
        status = _run_cli("status", database_url=url).stdout
        for migration in ("0001_initial", "0002_release_2026_12_23", "0003_seed_catalogue"):
            assert f"[X] {migration}" in status, status

        conn = pg.connect(uri)
        cur = conn.cursor()
        assert _counts(conn) == EXPECTED

        # Minty's sales methods belong to no company; every active currency can be counted.
        cur.execute("SELECT count(*) FROM pettycashv3.sale_info WHERE entity_id IS NOT NULL")
        assert cur.fetchone()[0] == 0
        cur.execute(
            "SELECT c.currency_code FROM pettycashv3.currency_info c WHERE c.is_active AND NOT EXISTS "
            "(SELECT 1 FROM pettycashv3.cash_info d WHERE d.currency_id = c.id AND d.is_active)"
        )
        assert cur.fetchall() == []
        cur.execute("SELECT trial_days, past_due_window_days, retry_offsets_days FROM pettycashv3.billing_policy")
        assert cur.fetchone() == (30, 15, "1,4,7,10,13")

        # The file still runs by hand, and running it again changes nothing.
        cur.execute(CATALOGUE_SQL.read_text(encoding="utf-8"))
        assert _counts(conn) == EXPECTED
        conn.close()
    finally:
        pg.drop_database(name)


@postgres_only
def test_the_seed_migration_seeds_the_schema_migrate_was_given():
    """seed_catalogue.sql names pettycashv3; 0003 runs it into whichever schema DATABASE_URL names."""
    from minty_db.testing import pg

    name = f"{os.environ.get('MINTY_TEST_PG_DBNAME', 'minty_test')}_cold_start_alt"
    try:
        uri = _empty_database(name)
        out = _run_cli("migrate", database_url=uri + "?schema=pettycash_alt")
        assert out.returncode == 0, out.stdout + out.stderr
        conn = pg.connect(uri)
        assert _counts(conn, "pettycash_alt") == EXPECTED
        cur = conn.cursor()
        cur.execute("SELECT count(*) FROM pg_namespace WHERE nspname = 'pettycashv3'")
        assert cur.fetchone()[0] == 0
        conn.close()
    finally:
        pg.drop_database(name)


@postgres_only
def test_the_seed_files_chart_is_the_chart_patchs_chart():
    """The starter chart lives in two files: the patch that changed it on live databases (run by
    0002) and the seed file. A chart change must change both."""
    from minty_db import CATALOGUE_SQL
    from minty_db.testing import pg

    columns = (
        "id, country_code, business_type, uses_sales_cash, code, name, type, description, "
        "ticked_by_default, pettycash_default, payment_request_default, pettycash_role, sort_order"
    )
    with pg.built_database(f"{os.environ.get('MINTY_TEST_PG_DBNAME', 'minty_test')}_chart_twins") as conn:
        cur = conn.cursor()
        cur.execute(CATALOGUE_SQL.read_text(encoding="utf-8"))
        cur.execute(f"SELECT {columns} FROM account_template ORDER BY id")
        from_seed = cur.fetchall()
        cur.execute(CHART_PATCH.read_text(encoding="utf-8"))
        cur.execute(f"SELECT {columns} FROM account_template ORDER BY id")
        from_patch = cur.fetchall()
    assert len(from_seed) == 242
    assert from_seed == from_patch
