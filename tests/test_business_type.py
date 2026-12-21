"""v0.37 (the user, 2026-12-21): the business type is asked before the Xero question and required.
business_type gains 'other' ("None of these"); ck_entities_business_type_live keeps a live company
from having none; the two patches backfill every live company without one to 'other'."""

import os
import uuid

import pytest

from tests.conftest import postgres_only
from tests.test_schema import ROOT, _catalogue, _run_cli

PATCHES = ROOT / "minty_db" / "schema" / "patches"
OTHER_PATCH = PATCHES / "2026-12-21_business_type_other.sql"
REQUIRED_PATCH = PATCHES / "2026-12-21_business_type_required.sql"
REQUIRED_DOWN = PATCHES / "2026-12-21_business_type_required_down.sql"


@postgres_only
def test_a_live_company_needs_a_business_type_and_other_is_one():
    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_business_type_live"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")

        onboarding, other, fnb, live = uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Still onboarding')", (onboarding,))
        cur.execute(
            "INSERT INTO entities (id, name, status, business_type) VALUES (%s, 'Other', 'disconnected', 'other'),"
            " (%s, 'Cafe', 'connected', 'fnb')",
            (other, fnb),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute("INSERT INTO entities (id, name, status) VALUES (%s, 'No type', 'disconnected')", (live,))
        # going live without a type is refused too
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute("UPDATE entities SET status = 'disconnected' WHERE id = %s", (onboarding,))
        conn.close()
    finally:
        pg.drop_database(name)


@postgres_only
def test_the_business_type_patches_backfill_live_companies_and_match_a_fresh_build():
    """Down then up lands on a fresh build; every live company without a type becomes 'other', one
    still onboarding keeps none and a typed one keeps its type; part 1 runs again harmlessly; part 2
    a second time stops at its guard."""
    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_business_type_patch"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(REQUIRED_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr

        none_of_these, before_questions, cafe, onboarding = (uuid.uuid4() for _ in range(4))
        cur.execute(
            "INSERT INTO entities (id, name, status, business_type, uses_sales_cash) VALUES"
            " (%s, 'None of these', 'disconnected', NULL, TRUE),"
            " (%s, 'Before the questions', 'connected', NULL, NULL),"
            " (%s, 'Cafe', 'connected', 'fnb', TRUE),"
            " (%s, 'Onboarding', 'onboarding', NULL, NULL)",
            (none_of_these, before_questions, cafe, onboarding),
        )

        first = _run_cli("patch", str(OTHER_PATCH), "--apply", database_url=url)
        assert first.returncode == 0 and "APPLIED" in first.stdout, first.stdout + first.stderr
        done = _run_cli("patch", str(REQUIRED_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr

        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        cur.execute("SELECT id, business_type, uses_sales_cash FROM entities")
        assert {r[0]: (r[1], r[2]) for r in cur.fetchall()} == {
            none_of_these: ("other", True),
            before_questions: ("other", None),
            cafe: ("fnb", True),
            onboarding: (None, None),
        }

        again_other = _run_cli("patch", str(OTHER_PATCH), "--apply", database_url=url)
        assert again_other.returncode == 0, again_other.stdout + again_other.stderr
        again = _run_cli("patch", str(REQUIRED_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)
