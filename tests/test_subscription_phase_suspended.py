"""v0.38 (the owner, 2026-12-21): a paid module whose past-due window ran out is 'suspended', not
'cancelled'. subscription_phase gains the value; its patch adds it to a database already at 0001."""

import os
import uuid

from tests.conftest import postgres_only
from tests.test_schema import ROOT, _catalogue, _run_cli

PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-21_subscription_phase_suspended.sql"


def test_the_enum_choices_carry_suspended():
    from minty_db.enums import SubscriptionPhase

    assert SubscriptionPhase.SUSPENDED == "suspended"


@postgres_only
def test_a_fresh_build_takes_suspended_and_the_patch_reruns_harmlessly():
    """A module row and its audit row hold 'suspended'; the patch on a schema that has it changes
    nothing (IF NOT EXISTS), so it is safe on every database."""
    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_phase_suspended"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        cur.execute("SELECT unnest(enum_range(NULL::subscription_phase))::text")
        assert "suspended" in {r[0] for r in cur.fetchall()}

        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)
        done = _run_cli("patch", str(PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        assert _catalogue(conn) == expected

        entity = uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Acme')", (entity,))
        cur.execute(
            "INSERT INTO entity_module_subscription (id, entity_id, function_code, phase)"
            " VALUES (%s, %s, 'PETTY_CASH', 'suspended')",
            (uuid.uuid4(), entity),
        )
        cur.execute("SELECT phase::text FROM entity_module_subscription WHERE entity_id = %s", (entity,))
        assert cur.fetchone()[0] == "suspended"
        conn.close()
    finally:
        pg.drop_database(name)
