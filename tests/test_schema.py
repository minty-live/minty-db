"""The models, the migration state and the schema file agree - the proof minty-db is a mirror."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.apps import apps
from django.core.management import call_command
from django.db import connection
from django.test import override_settings

from tests.conftest import postgres_only

ROOT = Path(__file__).resolve().parents[1]

# information_schema data_type for each model field's Postgres db_type.
_TYPES = {
    "uuid": "uuid",
    "text": "text",
    "timestamp with time zone": "timestamp with time zone",
    "date": "date",
    "boolean": "boolean",
    "integer": "integer",
    "bigint": "bigint",
    "smallint": "smallint",
    "jsonb": "jsonb",
}


def test_the_models_pass_djangos_system_checks():
    """``runserver`` and ``manage.py check`` run these in every API; pytest does not. A field
    named ``class_`` (a keyword plus "_") passed every test and failed every check (fields.E001)."""
    call_command("check", "minty_db", fail_level="ERROR")


@pytest.mark.django_db
def test_migration_state_matches_the_models():
    """makemigrations has nothing to write: 0001's state is exactly models.py."""
    with override_settings(MIGRATION_MODULES={}):
        call_command("makemigrations", "minty_db", check=True, dry_run=True, verbosity=0)


@postgres_only
def test_generated_models_match_the_schema_file():
    env = dict(os.environ, MINTY_TEST_PG_DBNAME=os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test") + "_gen")
    proc = subprocess.run(
        [sys.executable, "scripts/generate_models.py", "--check"], cwd=ROOT, env=env, capture_output=True, text=True
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


@postgres_only
@pytest.mark.django_db
def test_every_column_has_the_models_type():
    """The audit's rule, for minty_db: same columns, same types, table by table."""
    findings = []
    with connection.cursor() as cur:
        for model in apps.get_app_config("minty_db").get_models():
            table = model._meta.db_table
            cur.execute(
                "SELECT column_name, data_type, udt_name, character_maximum_length, numeric_precision, numeric_scale "
                "FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = %s",
                [table],
            )
            db = {r[0]: r[1:] for r in cur.fetchall()}
            fields = {f.column: f for f in model._meta.concrete_fields}
            for col in sorted(set(db) ^ set(fields)):
                findings.append(f"{table}.{col}: {'missing from the model' if col in db else 'not in the schema'}")
            for col, f in fields.items():
                if col not in db:
                    continue
                data_type, udt, char_len, num_p, num_s = db[col]
                if f.is_relation:
                    want = f.target_field.db_type(connection)
                elif f.generated:  # GeneratedField's own db_type is its output field's internal type
                    want = f.db_parameters(connection)["type"]
                else:
                    want = f.db_type(connection)
                got = {
                    "character varying": f"varchar({char_len})",
                    "character": f"char({char_len})",
                    "USER-DEFINED": udt,
                    "numeric": f"numeric({num_p}, {num_s})" if num_p is not None else "numeric(14, 2)",
                }.get(data_type, _TYPES.get(data_type, data_type))
                if want != got:
                    findings.append(f"{table}.{col}: model {want}, schema {got}")
    assert findings == []


def _run_cli(*args, database_url):
    env = dict(os.environ, DATABASE_URL=database_url)
    env.pop("MINTY_DB_SCHEMA", None)
    return subprocess.run([sys.executable, "-m", "minty_db", *args], cwd=ROOT, env=env, capture_output=True, text=True)


@postgres_only
def test_migrate_builds_a_fresh_database_and_baselines_an_existing_one():
    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    fresh, existing = f"{base}_fresh", f"{base}_existing"
    server = pg.server_uri()
    try:
        # A fresh database: the schema is built from the file and 0001 recorded.
        pg.drop_database(fresh)
        admin = pg.connect(pg.with_database(server, "postgres"))
        admin.cursor().execute(f'CREATE DATABASE "{fresh}"')
        admin.close()
        url = pg.with_database(server, fresh) + "?schema=pettycashv3"
        out = _run_cli("migrate", database_url=url)
        assert out.returncode == 0, out.stdout + out.stderr
        assert "built schema pettycashv3" in out.stdout
        status = _run_cli("status", database_url=url)
        assert "[X] 0001_initial" in status.stdout

        # An existing schema with no record (every live database today): refused, then baselined.
        built = pg.build(existing)
        url = built.uri + "?schema=pettycashv3"
        refused = _run_cli("migrate", database_url=url)
        assert refused.returncode != 0 and "--baseline" in (refused.stdout + refused.stderr)
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        again = _run_cli("migrate", database_url=url)
        assert again.returncode == 0, again.stdout + again.stderr
        assert "[X] 0001_initial" in _run_cli("status", database_url=url).stdout
    finally:
        pg.drop_database(fresh)
        pg.drop_database(existing)


XERO_KEYS = ("uq_eax_account", "uq_ebax_entity_xero_account", "uq_xcs_entity_contact")
XERO_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-03_xero_unique_keys.sql"


def _keys(conn) -> dict[str, str]:
    """The three Xero keys as Postgres defines them: two constraints and one partial index."""
    cur = conn.cursor()
    cur.execute(
        "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE connamespace = 'pettycashv3'::regnamespace AND conname = ANY(%s) "
        "UNION ALL SELECT indexname, indexdef FROM pg_indexes "
        "WHERE schemaname = 'pettycashv3' AND indexname = ANY(%s)",
        (list(XERO_KEYS), list(XERO_KEYS)),
    )
    return dict(cur.fetchall())


@postgres_only
def test_the_xero_keys_patch_merges_duplicates_and_matches_a_fresh_build():
    """2026-11-03: 0001 stays the only migration, so a database already at 0001 gets the three
    Xero unique keys from a hand-run patch. Built at the OLD shape with duplicates, the patch
    keeps one row per key, moves every reference to the row it keeps, adds the keys exactly as
    a fresh build has them, and is a no-op the second time. A dry run changes nothing."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    old, fresh = f"{base}_patch_old", f"{base}_patch_fresh"
    try:
        built_fresh = pg.build(fresh)
        conn = pg.connect(built_fresh.uri)
        expected = _keys(conn)
        conn.close()
        assert set(expected) == set(XERO_KEYS)

        built = pg.build(old)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        cur.execute("ALTER TABLE entity_account_xero DROP CONSTRAINT uq_eax_account")
        cur.execute("DROP INDEX uq_ebax_entity_xero_account")
        cur.execute("ALTER TABLE xero_contact_sync DROP CONSTRAINT uq_xcs_entity_contact")
        entity, account = uuid.uuid4(), uuid.uuid4()
        keep_c, dup_c = uuid.uuid4(), uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Dup Co')", (entity,))
        cur.execute(
            "INSERT INTO account_info (id, entity_id, type, name, xero_account_id, xero_code) "
            "VALUES (%s, %s, 'EXPENSE', 'Advertising', 'a-1', '400')",
            (account, entity),
        )
        cur.execute(
            "INSERT INTO entity_account_xero (account_id, is_active) VALUES (%s, false), (%s, true)", (account, account)
        )
        cur.execute(
            "INSERT INTO entity_bill_account_xero (entity_id, account_code, xero_account_id, is_active) "
            "VALUES (%s, '400', 'a-1', false), (%s, '400', 'a-1', true), "
            "(%s, '999', '', true), (%s, '998', '', true)",
            (entity, entity, entity, entity),
        )
        cur.execute(
            "INSERT INTO xero_contact_sync (id, entity_id, xero_contact_id, name, created_at) "
            "VALUES (%s, %s, 'c-1', 'Kept', now() - interval '1 day'), (%s, %s, 'c-1', 'Dup', now())",
            (keep_c, entity, dup_c, entity),
        )
        cur.execute(
            "INSERT INTO entity_pettycash_settings (entity_id, director_contact_id) VALUES (%s, %s)", (entity, dup_c)
        )
        cur.execute("INSERT INTO bill (entity_id, contact_id) VALUES (%s, %s)", (entity, dup_c))
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0

        def counts():
            cur.execute("SELECT count(*) FROM entity_account_xero WHERE account_id = %s", (account,))
            eax = cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM entity_bill_account_xero WHERE entity_id = %s", (entity,))
            bills = cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM xero_contact_sync WHERE entity_id = %s", (entity,))
            return eax, bills, cur.fetchone()[0]

        dry = _run_cli("patch", str(XERO_PATCH), database_url=url)
        assert dry.returncode == 0, dry.stdout + dry.stderr
        assert "DRY RUN" in dry.stdout and "xero_contact_sync duplicates  1" in dry.stdout, dry.stdout
        assert counts() == (2, 4, 2)
        assert _keys(conn) == {}

        done = _run_cli("patch", str(XERO_PATCH), "--apply", database_url=url)
        assert done.returncode == 0, done.stdout + done.stderr
        assert "APPLIED" in done.stdout
        assert counts() == (1, 3, 1), "hand-added codes (no Xero id, '') are left alone"
        cur.execute("SELECT is_active FROM entity_account_xero WHERE account_id = %s", (account,))
        assert cur.fetchone()[0] is True, "the ticked row is the one kept"
        cur.execute("SELECT is_active FROM entity_bill_account_xero WHERE xero_account_id = 'a-1'")
        assert cur.fetchone()[0] is True
        cur.execute("SELECT director_contact_id FROM entity_pettycash_settings WHERE entity_id = %s", (entity,))
        assert cur.fetchone()[0] == keep_c
        cur.execute("SELECT contact_id FROM bill WHERE entity_id = %s", (entity,))
        assert cur.fetchone()[0] == keep_c
        assert _keys(conn) == expected

        again = _run_cli("patch", str(XERO_PATCH), "--apply", database_url=url)
        assert again.returncode == 0, again.stdout + again.stderr
        assert counts() == (1, 3, 1) and _keys(conn) == expected
        assert "[X] 0001_initial" in _run_cli("status", database_url=url).stdout
        conn.close()
    finally:
        pg.drop_database(old)
        pg.drop_database(fresh)


def test_the_database_url_is_decoded_and_keeps_its_sslmode():
    """A Supabase URI percent-encodes its password and sets sslmode; the command must pass both on."""
    from minty_db.__main__ import _settings_for

    name, db = _settings_for(
        "postgresql://postgres:p%40ss%2Fw0rd@db.example.co:5432/postgres?schema=development&sslmode=require"
    )
    assert name == "development"
    assert (db["USER"], db["PASSWORD"], db["HOST"], db["PORT"], db["NAME"]) == (
        "postgres",
        "p@ss/w0rd",
        "db.example.co",
        5432,
        "postgres",
    )
    assert db["OPTIONS"] == {"options": "-c search_path=development", "sslmode": "require"}


SLIP_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-03_slip_placeholders.sql"


@postgres_only
def test_the_slip_placeholder_patch_folds_each_holder_into_the_one_real_payment():
    """2026-11-03 (owner): minty-payment-request-web's bank slip upload made a 0.00 payment with no
    date to hold a slip when the bill had no payment yet. On a bill (not voided) with exactly one
    real payment the slips move onto it and the holder goes; with several, onto the next one recorded
    after the holder (owner, 2026-11-03); all before it, none, or a voided bill: left. A dry run
    changes nothing; a second run has nothing to do. Minty's load does the same
    (docs/schema/generators/gen.py SLIP_PLACEHOLDERS)."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_patch_slips"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        entity = uuid.uuid4()

        def bill(status="paid"):
            b = uuid.uuid4()
            cur.execute(
                "INSERT INTO bill (id, entity_id, status, amount) VALUES (%s, %s, %s, 500)", (b, entity, status)
            )
            return b

        def payment(b, amount, date="2026-09-01", at="2026-09-01 10:00"):
            p = uuid.uuid4()
            cur.execute(
                "INSERT INTO payment (id, bill_id, amount, payment_date, created_at) VALUES (%s, %s, %s, %s, %s)",
                (p, b, amount, date, at),
            )
            return p

        def slip(p):
            a = uuid.uuid4()
            cur.execute(
                "INSERT INTO attachment (id, original_name, stored_name, file_path, mime_type) "
                "VALUES (%s, 'slip.pdf', 'slip.pdf', %s, 'application/pdf')",
                (a, f"payments/{a}"),
            )
            cur.execute(
                "INSERT INTO payment_attachment (payment_id, attachment_id, attachment_role) "
                "VALUES (%s, %s, 'bank_slip')",
                (p, a),
            )
            return a

        clear = bill()
        real = payment(clear, 500)
        holder = payment(clear, 0, None)
        moved = slip(holder)
        several = bill()
        payment(several, 100, at="2026-09-01 09:00")
        next_slip = slip(payment(several, 0, None, at="2026-09-01 10:00"))
        next_one = payment(several, 200, at="2026-09-01 10:01")
        payment(several, 200, at="2026-09-01 10:02")
        late = bill()
        payment(late, 200, at="2026-09-01 09:00")
        payment(late, 300, at="2026-09-01 09:30")
        slip(payment(late, 0, None, at="2026-09-01 10:00"))
        alone = bill("submitted")
        slip(payment(alone, 0, None))
        void = bill("void")
        payment(void, 500)
        slip(payment(void, 0, None))
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0

        def state():
            cur.execute("SELECT count(*) FROM payment WHERE amount = 0")
            holders = cur.fetchone()[0]
            cur.execute("SELECT payment_id FROM payment_attachment WHERE attachment_id = %s", (moved,))
            return holders, cur.fetchone()[0]

        dry = _run_cli("patch", str(SLIP_PATCH), database_url=url)
        assert dry.returncode == 0, dry.stdout + dry.stderr
        assert "DRY RUN" in dry.stdout and "slip holders to fold  2" in dry.stdout, dry.stdout
        assert state() == (5, holder)

        done = _run_cli("patch", str(SLIP_PATCH), "--apply", database_url=url)
        assert done.returncode == 0, done.stdout + done.stderr
        assert "APPLIED" in done.stdout
        assert state() == (3, real)
        cur.execute("SELECT payment_id FROM payment_attachment WHERE attachment_id = %s", (next_slip,))
        assert cur.fetchone()[0] == next_one, "with several real payments, the next one after the holder"
        cur.execute("SELECT count(*) FROM attachment WHERE id = %s", (moved,))
        assert cur.fetchone()[0] == 1, "the file's row stays; only its link moved"

        again = _run_cli("patch", str(SLIP_PATCH), "--apply", database_url=url)
        assert again.returncode == 0, again.stdout + again.stderr
        assert "slip holders to fold  0" in again.stdout and state() == (3, real)
        conn.close()
    finally:
        pg.drop_database(name)


EXPAND_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-10_xero_optional_expand.sql"
EXPAND_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-10_xero_optional_expand_down.sql"


def _catalogue(conn) -> dict[str, set]:
    """Everything a schema change can touch: columns (with defaults and generation rules),
    constraints, indexes, triggers, functions and enum types."""
    cur = conn.cursor()

    def rows(sql):
        cur.execute(sql)
        return set(cur.fetchall())

    return {
        "columns": rows(
            "SELECT table_name, column_name, data_type, udt_name, is_nullable, column_default, generation_expression "
            "FROM information_schema.columns WHERE table_schema = 'pettycashv3'"
        ),
        "constraints": rows(
            "SELECT c.relname, k.conname, pg_get_constraintdef(k.oid), k.condeferrable FROM pg_constraint k "
            "LEFT JOIN pg_class c ON c.oid = k.conrelid WHERE k.connamespace = 'pettycashv3'::regnamespace"
        ),
        "indexes": rows("SELECT tablename, indexname, indexdef FROM pg_indexes WHERE schemaname = 'pettycashv3'"),
        "triggers": rows(
            "SELECT c.relname, t.tgname, pg_get_triggerdef(t.oid) FROM pg_trigger t "
            "JOIN pg_class c ON c.oid = t.tgrelid "
            "WHERE NOT t.tgisinternal AND c.relnamespace = 'pettycashv3'::regnamespace"
        ),
        "functions": rows(
            "SELECT proname, pg_get_function_identity_arguments(oid), md5(pg_get_functiondef(oid)) FROM pg_proc "
            "WHERE pronamespace = 'pettycashv3'::regnamespace"
        ),
        "types": rows(
            "SELECT t.typname, string_agg(e.enumlabel, ',' ORDER BY e.enumsortorder) FROM pg_type t "
            "JOIN pg_enum e ON e.enumtypid = t.oid WHERE t.typnamespace = 'pettycashv3'::regnamespace GROUP BY 1"
        ),
    }


BUSINESS_TYPE_OTHER = ROOT / "minty_db" / "schema" / "patches" / "2026-12-21_business_type_other.sql"
BUSINESS_TYPE_REQUIRED = ROOT / "minty_db" / "schema" / "patches" / "2026-12-21_business_type_required.sql"


@postgres_only
def test_the_xero_optional_patch_matches_a_fresh_build_and_its_down_patch_reverses_it():
    """2026-11-10: the Xero-optional EXPAND is in the baseline (01's last section) and in a patch
    for databases already at 0001. Down then up again lands exactly on a fresh build; the patch
    fills the new columns from today's Xero-shaped rows; a second run stops at its guard; a dry
    run changes nothing."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_expand"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")  # the catalogue prints names relative to it
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)
        # 2026-12-09 (v0.28) came after this patch: back before it first, forward again at the end
        many = _run_cli("patch", str(MANY_DOWN), "--apply", database_url=url)
        assert many.returncode == 0, many.stdout + many.stderr
        # 2026-12-24's xero_contact_org_link hangs on EXPAND's uq_contact_id_entity: back before it too
        links = _run_cli("patch", str(XCOL_DOWN), "--apply", database_url=url)
        assert links.returncode == 0, links.stdout + links.stderr

        # 2026-11-24's contact_match_draft hangs on EXPAND's xero_contact: it goes first, as a database
        # this old never had it
        strict = _run_cli("patch", str(STRICT_DOWN), "--apply", database_url=url)
        assert strict.returncode == 0, strict.stdout + strict.stderr
        down = _run_cli("patch", str(EXPAND_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        cur.execute("SELECT to_regclass('xero_account'), to_regtype('account_type')")
        assert cur.fetchone() == (None, None)

        entity, account, contact = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        cur.execute(
            "INSERT INTO entities (id, name, status, xero_org_id) VALUES (%s, 'Co', 'connected', 'ORG')", (entity,)
        )
        cur.execute(
            "INSERT INTO account_info (id, entity_id, type, name, xero_account_id, xero_code, status) "
            "VALUES (%s, %s, 'EXPENSE', 'Rent', 'g-1', '469', 'ACTIVE')",
            (account, entity),
        )
        cur.execute(
            "INSERT INTO xero_contact_sync (id, entity_id, xero_contact_id, xero_org_id, name) "
            "VALUES (%s, %s, 'c-1', 'ORG', 'Acme')",
            (contact, entity),
        )

        dry = _run_cli("patch", str(EXPAND_PATCH), database_url=url)
        assert dry.returncode == 0 and "DRY RUN" in dry.stdout, dry.stdout + dry.stderr
        cur.execute("SELECT to_regclass('xero_account')")
        assert cur.fetchone()[0] is None

        done = _run_cli("patch", str(EXPAND_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        # a database this old gets every later patch in order; 2026-11-23 replaces a function EXPAND made
        later = _run_cli("patch", str(LONG_CODES_PATCH), "--apply", database_url=url)
        assert later.returncode == 0, later.stdout + later.stderr
        strict = _run_cli("patch", str(STRICT_PATCH), "--apply", database_url=url)  # 2026-11-24
        assert strict.returncode == 0, strict.stdout + strict.stderr
        many = _run_cli("patch", str(MANY_PATCH), "--apply", database_url=url)  # 2026-12-09
        assert many.returncode == 0, many.stdout + many.stderr
        for patch in (BUSINESS_TYPE_OTHER, BUSINESS_TYPE_REQUIRED):  # 2026-12-21 (v0.37)
            typed = _run_cli("patch", str(patch), "--apply", database_url=url)
            assert typed.returncode == 0, typed.stdout + typed.stderr
        links = _run_cli("patch", str(XCOL_PATCH), "--apply", database_url=url)  # 2026-12-24 (v0.42)
        assert links.returncode == 0, links.stdout + links.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff  # (only in a fresh build, only after the patch)
        cur.execute(
            "SELECT code, account_type::text, class::text, record_status::text, xero_account_link_id IS NOT NULL "
            "FROM account_info WHERE id = %s",
            (account,),
        )
        assert cur.fetchone() == ("469", "expense", "expense", "active", True)
        cur.execute("SELECT xero_contact_link_id IS NOT NULL FROM xero_contact_sync WHERE id = %s", (contact,))
        assert cur.fetchone()[0] is True
        cur.execute("SELECT xero_status::text, setup_mode::text FROM entities WHERE id = %s", (entity,))
        assert cur.fetchone() == ("connected", "xero")

        # A Minty-only company that goes live is written status 'disconnected' until CONTRACT
        # (the only live value there is); it was never connected, and xero_status says so.
        minty = uuid.uuid4()
        cur.execute(
            "INSERT INTO entities (id, name, setup_mode, business_type) VALUES (%s, 'Own books', 'minty', 'other')",
            (minty,),
        )
        cur.execute("UPDATE entities SET status = 'disconnected' WHERE id = %s", (minty,))
        cur.execute("SELECT xero_status::text FROM entities WHERE id = %s", (minty,))
        assert cur.fetchone()[0] == "not_connected"
        cur.execute("UPDATE entities SET status = 'disconnected', xero_org_id = NULL WHERE id = %s", (entity,))
        cur.execute("SELECT xero_status::text FROM entities WHERE id = %s", (entity,))
        assert cur.fetchone()[0] == "disconnected", "a Xero company that disconnects stays disconnected"

        again = _run_cli("patch", str(EXPAND_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


ARCHIVED_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-10_entity_archived.sql"
ARCHIVED_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-10_entity_archived_down.sql"


@postgres_only
def test_the_archived_patch_matches_a_fresh_build_and_its_down_patch_reverses_it():
    """2026-11-10: entities.archived_at / archived_by_user_id are in the baseline (entities' CREATE
    TABLE) and in a patch for databases at 0001. Down then up lands on a fresh build; the user FK
    sets NULL when the archiver is deleted; a second run stops at its guard."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_archived"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(ARCHIVED_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        cur.execute(
            "SELECT count(*) FROM information_schema.columns WHERE table_name = 'entities' "
            "AND column_name LIKE 'archived%%'"
        )
        assert cur.fetchone()[0] == 0
        done = _run_cli("patch", str(ARCHIVED_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        # the release order: the tracker view (which reads archived_at) comes back after it
        tracker = _run_cli("patch", str(TRACKER_PATCH), "--apply", database_url=url)
        assert tracker.returncode == 0, tracker.stdout + tracker.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        user, entity = uuid.uuid4(), uuid.uuid4()
        cur.execute(
            "INSERT INTO \"user\" (id, username, email, password) VALUES (%s, 'arch', 'arch@x.test', '!')", (user,)
        )
        cur.execute(
            "INSERT INTO entities (id, name, archived_at, archived_by_user_id) VALUES (%s, 'Gone', now(), %s)",
            (entity, user),
        )
        cur.execute('DELETE FROM "user" WHERE id = %s', (user,))
        cur.execute("SELECT archived_at IS NOT NULL, archived_by_user_id FROM entities WHERE id = %s", (entity,))
        assert cur.fetchone() == (True, None)

        again = _run_cli("patch", str(ARCHIVED_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


MATCHING_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-12_xero_matching.sql"
MATCHING_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-12_xero_matching_down.sql"


@postgres_only
def test_the_xero_matching_patch_matches_a_fresh_build_backfills_and_its_down_patch_reverses_it():
    """2026-11-12 (Phase 3, owner-approved): entities.xero_matching is in the baseline and in a patch
    for databases at 0001. Down then up lands on a fresh build; the patch marks a company Phase 2 has
    mid-matching 'first' and leaves the rest NULL; the type refuses any other value; a second run
    stops at its guard."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_matching"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)
        # 2026-12-09 (v0.28) came after this patch: back before it first, forward again at the end
        many = _run_cli("patch", str(MANY_DOWN), "--apply", database_url=url)
        assert many.returncode == 0, many.stdout + many.stderr

        down = _run_cli("patch", str(MATCHING_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        mid, plain = uuid.uuid4(), uuid.uuid4()
        cur.execute(
            "INSERT INTO entities (id, name, setup_mode, xero_org_id) VALUES (%s, 'Mid', 'minty', 'org-1'), "
            "(%s, 'Plain', 'minty', NULL)",
            (mid, plain),
        )
        for entity in (mid, plain):
            cur.execute(
                "INSERT INTO account_info (id, entity_id, name, code, type, account_type, source) "
                "VALUES (%s, %s, 'Rent', '469', 'EXPENSE', 'expense', 'user')",
                (uuid.uuid4(), entity),
            )
        done = _run_cli("patch", str(MATCHING_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        many = _run_cli("patch", str(MANY_PATCH), "--apply", database_url=url)  # 2026-12-09
        assert many.returncode == 0, many.stdout + many.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        cur.execute("SELECT id, xero_matching FROM entities WHERE id IN (%s, %s)", (mid, plain))
        assert dict(cur.fetchall()) == {mid: "first", plain: None}
        with pytest.raises(Exception, match="invalid input value"):
            cur.execute("UPDATE entities SET xero_matching = 'later' WHERE id = %s", (mid,))

        again = _run_cli("patch", str(MATCHING_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


DESCRIPTION_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-13_expense_description.sql"
DESCRIPTION_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-13_expense_description_down.sql"


@postgres_only
def test_the_expense_description_patch_keeps_every_remark_and_matches_a_fresh_build():
    """2026-11-13 (owner): report_expense.remarks becomes report_expense.description, the empty
    `description` beside it dropped. Down then up lands on a fresh build and keeps each line's text;
    a line holding a `description` stops the patch with nothing changed; a second run stops at its
    guard."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_expdesc"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)
        cur.execute(
            "SELECT character_maximum_length FROM information_schema.columns "
            "WHERE table_schema = 'pettycashv3' AND table_name = 'report_expense' AND column_name = 'description'"
        )
        assert cur.fetchone() == (300,)

        down = _run_cli("patch", str(DESCRIPTION_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        entity, report, line, blank = uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Shop')", (entity,))
        cur.execute(
            "INSERT INTO report (id, entity_id, transaction_date) VALUES (%s, %s, '2026-11-13')", (report, entity)
        )
        cur.execute(
            "INSERT INTO report_expense (id, report_id, item, remarks) VALUES (%s, %s, 'COGS', 'Lemon bottle'), "
            "(%s, %s, 'COGS', NULL)",
            (line, report, blank, report),
        )

        cur.execute("UPDATE report_expense SET description = 'x' WHERE id = %s", (blank,))
        held = _run_cli("patch", str(DESCRIPTION_PATCH), "--apply", database_url=url)
        assert held.returncode != 0 and "holds values" in held.stdout + held.stderr
        cur.execute("SELECT remarks, description FROM report_expense WHERE id = %s", (blank,))
        assert cur.fetchone() == (None, "x")
        cur.execute("UPDATE report_expense SET description = NULL WHERE id = %s", (blank,))

        done = _run_cli("patch", str(DESCRIPTION_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff
        cur.execute("SELECT id, description FROM report_expense WHERE report_id = %s", (report,))
        assert dict(cur.fetchall()) == {line: "Lemon bottle", blank: None}

        again = _run_cli("patch", str(DESCRIPTION_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already renamed" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


OWNER_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-12_sale_info_owner.sql"
OWNER_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-12_sale_info_owner_down.sql"


@postgres_only
def test_the_sale_info_owner_patch_matches_a_fresh_build_backfills_and_its_down_patch_reverses_it():
    """2026-11-12 (owner-approved): sale_info.entity_id is in the baseline and in a patch for
    databases at 0001. Down then up lands on a fresh build, and the backfill does what the owner
    chose: Minty's names stay Minty's, a case twin merges into Minty's row (a company holding both
    keeps one link; a report holding both keeps one row, summed), an unused row goes, a typed name
    becomes its company's own and a shared one is split per company. The name rules hold; a second
    run stops at its guard; the down-patch folds the copies back and restores UNIQUE (sale_name)."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_sale_owner"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(OWNER_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        cur.execute("DELETE FROM sale_info")
        a, b = uuid.uuid4(), uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'A'), (%s, 'B')", (a, b))
        ids = {}
        for sale_name, kind in [
            ("Mastercard", "electronic"),
            ("MasterCard", "electronic"),
            ("Payme", "electronic"),
            ("PayMe", "electronic"),
            ("Kpay", "electronic"),
            ("Lone", "delivery"),
            ("Gcash", "delivery"),
            ("1", "electronic"),
            ("Cash", "other"),
        ]:
            ids[sale_name] = uuid.uuid4()
            cur.execute(
                "INSERT INTO sale_info (id, sale_name, type) VALUES (%s, %s, %s)", (ids[sale_name], sale_name, kind)
            )
        links = [
            (a, "Mastercard", True, 1),
            (a, "MasterCard", False, 2),
            (b, "MasterCard", True, 3),
            (a, "Payme", False, 4),
            (a, "PayMe", True, 5),
            (a, "Kpay", True, 6),
            (b, "Kpay", True, 7),
            (b, "Lone", True, 8),
            (b, "Gcash", True, 9),
            (a, "Cash", True, 0),
        ]
        for entity, sale_name, on, order in links:
            cur.execute(
                "INSERT INTO entity_sale_setting (entity_id, sale_id, is_active, display_order) "
                "VALUES (%s, %s, %s, %s)",
                (entity, ids[sale_name], on, order),
            )
        ra, ra2, rb = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        cur.execute(
            "INSERT INTO report (id, entity_id, transaction_date) VALUES "
            "(%s, %s, '2026-11-01'), (%s, %s, '2026-11-02'), (%s, %s, '2026-11-01')",
            (ra, a, ra2, a, rb, b),
        )
        for report, sale_name, amount in [
            (ra, "Mastercard", 10),
            (ra, "MasterCard", 5),
            (rb, "MasterCard", 7),
            (ra, "Kpay", 1),
            (ra2, "Kpay", 2),
            (rb, "Kpay", 3),
        ]:
            cur.execute(
                "INSERT INTO report_sale (report_id, sale_id, amount) VALUES (%s, %s, %s)",
                (report, ids[sale_name], amount),
            )

        done = _run_cli("patch", str(OWNER_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        cur.execute("SELECT type FROM sale_info WHERE sale_name = 'Gcash'")
        assert cur.fetchone()[0] == "electronic"  # GCash is a card and wallet payment (owner, 2026-11-12)
        cur.execute("DELETE FROM entity_sale_setting WHERE sale_id = %s", (ids["Gcash"],))
        cur.execute("DELETE FROM sale_info WHERE sale_name = 'Gcash'")
        cur.execute("SELECT sale_name, entity_id FROM sale_info ORDER BY sale_name, entity_id")
        assert sorted(cur.fetchall(), key=str) == sorted(
            [("Cash", None), ("Mastercard", None), ("Payme", None), ("Kpay", a), ("Kpay", b), ("Lone", b)], key=str
        )
        cur.execute(
            "SELECT e.entity_id, s.sale_name, s.entity_id, e.is_active, e.display_order "
            "FROM entity_sale_setting e JOIN sale_info s ON s.id = e.sale_id"
        )
        got_links = {(row[0], row[1]): row[2:] for row in cur.fetchall()}
        assert got_links[(a, "Mastercard")] == (None, True, 1)  # both twins: one link, on, first place
        assert got_links[(b, "Mastercard")] == (None, True, 3)
        assert got_links[(a, "Payme")] == (None, True, 4)
        assert got_links[(a, "Kpay")][0] == a and got_links[(b, "Kpay")][0] == b  # split per company
        assert got_links[(b, "Lone")][0] == b
        cur.execute(
            "SELECT report_id, s.sale_name, s.entity_id, amount FROM report_sale r JOIN sale_info s ON s.id = r.sale_id"
        )
        got_sales = {(row[0], row[1]): (row[2], row[3]) for row in cur.fetchall()}
        assert got_sales == {
            (ra, "Mastercard"): (None, 15),
            (rb, "Mastercard"): (None, 7),  # summed on the report holding both
            (ra, "Kpay"): (a, 1),
            (ra2, "Kpay"): (a, 2),
            (rb, "Kpay"): (b, 3),
        }

        with pytest.raises(Exception, match="uq_sale_info_minty_name"):
            cur.execute("INSERT INTO sale_info (sale_name, type) VALUES ('VISA', 'electronic'), ('visa', 'electronic')")
        with pytest.raises(Exception, match="uq_sale_info_entity_name"):
            cur.execute("INSERT INTO sale_info (sale_name, type, entity_id) VALUES ('KPAY', 'electronic', %s)", (a,))
        cur.execute("INSERT INTO sale_info (sale_name, type, entity_id) VALUES ('Lone', 'delivery', %s)", (a,))

        again = _run_cli("patch", str(OWNER_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr

        back = _run_cli("patch", str(OWNER_DOWN), "--apply", database_url=url)
        assert back.returncode == 0, back.stdout + back.stderr
        cur.execute("SELECT sale_name, count(*) FROM sale_info GROUP BY sale_name ORDER BY sale_name")
        assert all(n == 1 for _name, n in cur.fetchall())
        cur.execute(
            "SELECT count(*) FROM report_sale r JOIN sale_info s ON s.id = r.sale_id WHERE s.sale_name = 'Kpay'"
        )
        assert cur.fetchone()[0] == 3
        conn.close()
    finally:
        pg.drop_database(name)


TRACKER_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-10_tracker_view.sql"
TRACKER_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-10_tracker_view_down.sql"
TRACKER_COLUMNS = [
    "entities.name",
    "entity_id",
    "pettycash",
    "billing",
    "pc_latest_submitted",
    "pc_latest_submitted_date",
    "pc_latest_published",
    "num_paid",
    "num_partialpaid",
    "num_unpaid",
    "num_published",
    "latest_bill_published",
    "latest_bill_update",
    "country_code",
    "timezone",
]


@postgres_only
def test_the_tracker_view_patch_matches_a_fresh_build_and_leaves_archived_companies_out():
    """2026-11-10 (owner): the client tracker's fifteen-column view, folded in from tracker-backend,
    with no archived company. Down (twelve columns) then up lands on a fresh build; the counts and
    module flags are never NULL; the patch refuses to run before the archived columns exist."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_tracker"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        def columns():
            cur.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_name = 'tracker' "
                "AND table_schema = 'pettycashv3' ORDER BY ordinal_position"
            )
            return [r[0] for r in cur.fetchall()]

        assert columns() == TRACKER_COLUMNS
        assert _run_cli("patch", str(TRACKER_DOWN), "--apply", database_url=url).returncode == 0
        assert len(columns()) == 12
        done = _run_cli("patch", str(TRACKER_PATCH), "--apply", database_url=url)
        assert done.returncode == 0, done.stdout + done.stderr
        assert columns() == TRACKER_COLUMNS
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        live, gone = uuid.uuid4(), uuid.uuid4()
        cur.execute(
            "INSERT INTO entities (id, name, timezone) VALUES (%s, 'Live', 'Asia/Hong_Kong'), (%s, 'Gone', NULL)",
            (live, gone),
        )
        cur.execute("UPDATE entities SET archived_at = now() WHERE id = %s", (gone,))
        cur.execute("SELECT entity_id, pettycash, billing, num_paid, num_unpaid, timezone FROM tracker")
        assert cur.fetchall() == [(live, False, False, 0, 0, "Asia/Hong_Kong")]

        again = _run_cli("patch", str(TRACKER_PATCH), "--apply", database_url=url)
        assert again.returncode == 0, "re-runnable"
        conn.close()
    finally:
        pg.drop_database(name)


BILL_CONTACTS_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-10_bill_contact_ids.sql"


@postgres_only
def test_the_bill_contact_repair_links_each_bill_to_a_supplier_row():
    """2026-11-10 (owner): the load put Xero's ContactID in bill.contact_id. The repair links each such
    bill by the Xero id, else by the supplier's name, else to a restored supplier row; a bill already
    right is untouched; a dry run changes nothing; a second run finds nothing."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_billcontacts"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0

        entity = uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name, xero_org_id) VALUES (%s, 'Co', 'ORG')", (entity,))
        by_id_guid, by_name_guid, lost_guid = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        cur.execute(
            "INSERT INTO xero_contact_sync (entity_id, xero_contact_id, name) VALUES (%s, %s, 'Acme') RETURNING id",
            (entity, str(by_id_guid)),
        )
        acme = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO xero_contact_sync (entity_id, xero_contact_id, name) VALUES (%s, 'other', "
            "'Named Co') RETURNING id",
            (entity,),
        )
        named = cur.fetchone()[0]

        def bill(contact_id, contact_name):
            cur.execute(
                "INSERT INTO bill (entity_id, contact_id, contact_name) VALUES (%s, %s, %s) RETURNING id",
                (entity, contact_id, contact_name),
            )
            return cur.fetchone()[0]

        b_id, b_name, b_lost, b_ok = (
            bill(by_id_guid, "Acme"),
            bill(by_name_guid, " named co "),
            bill(lost_guid, "Lost Ltd"),
            bill(acme, "Acme"),
        )

        def contact(b):
            cur.execute("SELECT contact_id FROM bill WHERE id = %s", (b,))
            return cur.fetchone()[0]

        dry = _run_cli("patch", str(BILL_CONTACTS_PATCH), database_url=url)
        assert dry.returncode == 0 and "DRY RUN" in dry.stdout, dry.stdout + dry.stderr
        assert contact(b_id) == by_id_guid

        done = _run_cli("patch", str(BILL_CONTACTS_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        assert (contact(b_id), contact(b_name), contact(b_ok)) == (acme, named, acme)
        cur.execute("SELECT name, xero_contact_id FROM xero_contact_sync WHERE id = %s", (contact(b_lost),))
        assert cur.fetchone() == ("Lost Ltd", str(lost_guid)), "a supplier row restored for it"
        cur.execute(
            "SELECT count(*) FROM bill b WHERE NOT EXISTS (SELECT 1 FROM xero_contact_sync c WHERE c.id = b.contact_id)"
        )
        assert cur.fetchone()[0] == 0

        cur.execute("SELECT count(*) FROM xero_contact_sync")
        before = cur.fetchone()[0]
        again = _run_cli("patch", str(BILL_CONTACTS_PATCH), "--apply", database_url=url)
        assert again.returncode == 0
        cur.execute("SELECT count(*) FROM xero_contact_sync")
        assert cur.fetchone()[0] == before, "a second run finds nothing"
        conn.close()
    finally:
        pg.drop_database(name)


SUBSCRIBER_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-13_entity_subscriber.sql"
SUBSCRIBER_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-13_entity_subscriber_down.sql"


@postgres_only
def test_the_subscriber_patch_matches_a_fresh_build_copies_the_payers_and_its_down_patch_reverses_it():
    """2026-11-13 (owner-approved): entities.subscriber_user_id - who holds a company's
    subscription - is in the baseline and in a patch for databases at 0001. Down then up lands on a
    fresh build; the patch copies an existing payer and leaves every other company unassigned; the
    user FK sets NULL; a second run stops at its guard."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_subscriber"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(SUBSCRIBER_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        cur.execute(
            "SELECT count(*) FROM information_schema.columns WHERE table_name = 'entities' "
            "AND column_name = 'subscriber_user_id'"
        )
        assert cur.fetchone()[0] == 0

        payer, paid, unpaid = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        cur.execute(
            "INSERT INTO \"user\" (id, username, email, password) VALUES (%s, 'payer', 'payer@x.test', '!')",
            (payer,),
        )
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Paid'), (%s, 'Trial')", (paid, unpaid))
        cur.execute(
            "INSERT INTO entity_module_subscription (entity_id, function_code, phase, payer_user_id) "
            "VALUES (%s, 'PETTY_CASH', 'active', %s), (%s, 'PETTY_CASH', 'trial', NULL)",
            (paid, payer, unpaid),
        )

        done = _run_cli("patch", str(SUBSCRIBER_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        cur.execute("SELECT id, subscriber_user_id FROM entities WHERE id IN (%s, %s)", (paid, unpaid))
        assert dict(cur.fetchall()) == {paid: payer, unpaid: None}

        cur.execute("DELETE FROM entity_module_subscription WHERE entity_id = %s", (paid,))
        cur.execute('DELETE FROM "user" WHERE id = %s', (payer,))
        cur.execute("SELECT subscriber_user_id FROM entities WHERE id = %s", (paid,))
        assert cur.fetchone()[0] is None

        again = _run_cli("patch", str(SUBSCRIBER_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


ONE_ORG_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-16_entity_one_connected_org.sql"
ONE_ORG_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-16_entity_one_connected_org_down.sql"


@postgres_only
def test_the_one_connected_org_patch_matches_a_fresh_build_and_holds_the_rule():
    """2026-11-16 (owner-approved): one Xero organisation, at most one company that is not
    disconnected (uq_entities_connected_xero_org) - the database half of accounts-api's
    live_org_claimant. Disconnected companies keep their organisation (2026-11-10) and are never
    counted. Down then up lands on a fresh build; a second run stops at its guard; a database that
    already breaks the rule is refused with the clashing organisation named."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_one_org"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(ONE_ORG_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr

        org = str(uuid.uuid4())
        live, kept, clash = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        cur.execute(
            "INSERT INTO entities (id, name, status, xero_org_id, business_type) VALUES "
            "(%s, 'Live', 'connected', %s, 'other'), (%s, 'Kept', 'disconnected', %s, 'other'), "
            "(%s, 'Clash', 'connected', %s, 'other')",
            (live, org, kept, org, clash, org),
        )
        refused = _run_cli("patch", str(ONE_ORG_PATCH), "--apply", database_url=url)
        assert refused.returncode != 0 and org in refused.stdout + refused.stderr

        cur.execute("UPDATE entities SET status = 'disconnected' WHERE id = %s", (clash,))
        done = _run_cli("patch", str(ONE_ORG_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        # Any number disconnected beside one connected; a second one not disconnected is refused,
        # an onboarding company holding it included (it reads as connected).
        for status in ("connected", "onboarding"):
            with pytest.raises(Exception, match="uq_entities_connected_xero_org"):
                cur.execute("UPDATE entities SET status = %s WHERE id = %s", (status, clash))
        cur.execute("UPDATE entities SET status = 'disconnected' WHERE id = %s", (live,))
        cur.execute("UPDATE entities SET status = 'connected' WHERE id = %s", (clash,))  # moved: allowed

        again = _run_cli("patch", str(ONE_ORG_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


SALES_TICKS_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-17_entity_sales_ticks.sql"
SALES_TICKS_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-17_entity_sales_ticks_down.sql"


@postgres_only
def test_the_sales_ticks_patch_matches_a_fresh_build_and_its_down_patch_reverses_it():
    """2026-11-17 (owner-approved): entities.sells_electronic and sells_delivery - Accounting
    Setup's Electronic Payment and Delivery sales accounts ticked or not (NULL = not chosen, the
    business type decides). Down then up lands on a fresh build; existing companies stay NULL; a
    second run stops at its guard."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_sales_ticks"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(SALES_TICKS_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        cur.execute(
            "SELECT count(*) FROM information_schema.columns WHERE table_name = 'entities' "
            "AND column_name IN ('sells_electronic', 'sells_delivery')"
        )
        assert cur.fetchone()[0] == 0

        company = uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Shop')", (company,))

        done = _run_cli("patch", str(SALES_TICKS_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        cur.execute("SELECT sells_electronic, sells_delivery FROM entities WHERE id = %s", (company,))
        assert cur.fetchone() == (None, None)

        again = _run_cli("patch", str(SALES_TICKS_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


CODES_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-17_sales_account_codes.sql"
CODES_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-17_sales_account_codes_down.sql"


@postgres_only
def test_the_sales_account_codes_patch_matches_a_fresh_build_and_its_down_patch_reverses_it():
    """2026-11-17 (owner): entity_pettycash_settings.electronic_sale_account_id and
    delivery_sale_account_id - the other two sales accounts' codes, beside cash_sale_account_id. Down
    then up lands on a fresh build; deleting the account sets the link NULL; a second run stops at
    its guard."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_sale_codes"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(CODES_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(CODES_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        company, account = uuid.uuid4(), uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Shop')", (company,))
        cur.execute(
            "INSERT INTO account_info (id, entity_id, type, name, account_type) "
            "VALUES (%s, %s, 'REVENUE', 'Credit Card Sales', 'sales')",
            (account, company),
        )
        cur.execute(
            "INSERT INTO entity_pettycash_settings (entity_id, electronic_sale_account_id) VALUES (%s, %s)",
            (company, account),
        )
        cur.execute("DELETE FROM account_info WHERE id = %s", (account,))
        cur.execute("SELECT electronic_sale_account_id FROM entity_pettycash_settings WHERE entity_id = %s", (company,))
        assert cur.fetchone()[0] is None

        again = _run_cli("patch", str(CODES_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


AI_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-18_ai_policy_and_reads.sql"
AI_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-18_ai_policy_and_reads_down.sql"


@postgres_only
def test_the_ai_patch_matches_a_fresh_build_seeds_the_policy_and_its_down_patch_reverses_it():
    """2026-11-18 (owner): ai_policy (one row: models, the one-time default grant, extra caps),
    ai_grant (a company's allowances) and ai_read (one row per read, charged to a grant). Down then
    up lands on a fresh build; the patch writes the policy row; one row only; one default grant per
    company; a company's grants and reads go with it; a second run stops at its guard."""
    import uuid

    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_ai_policy"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        # ai_read_answer (2026-12-23) hangs off ai_read: off first, back last
        answers_down = _run_cli("patch", str(AI_READ_ANSWER_DOWN), "--apply", database_url=url)
        assert answers_down.returncode == 0, answers_down.stdout + answers_down.stderr
        down = _run_cli("patch", str(AI_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(AI_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        # the down patch drops ai_policy and ai_grant whole; their 2026-11-20 columns come back with
        # their own patches
        settings = _run_cli("patch", str(AI_SETTINGS_PATCH), "--apply", database_url=url)
        assert settings.returncode == 0, settings.stdout + settings.stderr
        ended = _run_cli("patch", str(ENDED_PATCH), "--apply", database_url=url)
        assert ended.returncode == 0, ended.stdout + ended.stderr
        no_location = _run_cli("patch", str(NO_LOCATION_PATCH), "--apply", database_url=url)  # 2026-11-23
        assert no_location.returncode == 0, no_location.stdout + no_location.stderr
        prices = _run_cli("patch", str(PRICES_PATCH), "--apply", database_url=url)  # 2026-11-24
        assert prices.returncode == 0, prices.stdout + prices.stderr
        cycles = _run_cli("patch", str(CYCLES_PATCH), "--apply", database_url=url)  # 2026-11-27
        assert cycles.returncode == 0, cycles.stdout + cycles.stderr
        hkd = _run_cli("patch", str(HKD_PATCH), "--apply", database_url=url)  # 2026-12-02
        assert hkd.returncode == 0, hkd.stdout + hkd.stderr
        rate = _run_cli("patch", str(RATE_PATCH), "--apply", database_url=url)  # 2026-12-02
        assert rate.returncode == 0, rate.stdout + rate.stderr
        cur.execute("UPDATE ai_policy SET default_grant = NULL")  # what 2026-12-02_ai_hkd_policy.sql did
        retired = _run_cli("patch", str(RETIRED_PATCH), "--apply", database_url=url)  # 2026-12-03
        assert retired.returncode == 0, retired.stdout + retired.stderr
        answers = _run_cli("patch", str(AI_READ_ANSWER_PATCH), "--apply", database_url=url)  # 2026-12-23
        assert answers.returncode == 0, answers.stdout + answers.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        cur.execute("SELECT primary_model, backup_model FROM ai_policy")
        assert cur.fetchall() == [("gemini-3.5-flash-lite", None)]
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute(  # one row only (priced, so the singleton check is what refuses it)
                "INSERT INTO ai_policy (id, primary_model, model_prices) "
                "VALUES (2, 'gemini-3.8-flash', '{\"gemini-3.8-flash\": {}}')"
            )

        company, grant = uuid.uuid4(), uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Shop')", (company,))
        cur.execute(
            "INSERT INTO ai_grant (id, entity_id, tokens_total, source) VALUES (%s, %s, 10000, 'default')",
            (grant, company),
        )
        with pytest.raises(psycopg.errors.UniqueViolation):  # one default grant, ever
            cur.execute("INSERT INTO ai_grant (entity_id, reads_total, source) VALUES (%s, 5, 'default')", (company,))
        with pytest.raises(psycopg.errors.CheckViolation):  # a grant limits something
            cur.execute("INSERT INTO ai_grant (entity_id) VALUES (%s)", (company,))
        cur.execute("INSERT INTO ai_grant (entity_id, reads_total) VALUES (%s, 5)", (company,))  # a top-up
        cur.execute("INSERT INTO ai_read (entity_id, grant_id, module) VALUES (%s, %s, 'petty_cash')", (company, grant))
        cur.execute("SELECT status, tokens_in FROM ai_read WHERE entity_id = %s", (company,))
        assert cur.fetchall() == [("pending", 0)]
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute("INSERT INTO ai_read (entity_id, module) VALUES (%s, 'sales')", (company,))
        cur.execute("DELETE FROM entities WHERE id = %s", (company,))
        cur.execute("SELECT (SELECT count(*) FROM ai_read) + (SELECT count(*) FROM ai_grant)")
        assert cur.fetchone()[0] == 0

        again = _run_cli("patch", str(AI_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


AI_SETTINGS_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-20_ai_reader_settings.sql"
AI_SETTINGS_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-20_ai_reader_settings_down.sql"
MERGE_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-19_merges_and_report_version.sql"
MERGE_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-19_merges_and_report_version_down.sql"


@postgres_only
def test_the_merge_patch_matches_a_fresh_build_and_its_down_patch_reverses_it():
    """2026-11-19 (owner's decisions doc M2, R2): minty_merge + minty_merge_record (each merge and
    every record it moved) and report.edit_version / saved_by_user_id. Down then up lands on a fresh
    build; a merge names a kind and a reason and never itself; its records go with it, and a
    company's merges with the company; a report starts at version 0 and never goes below; a second
    run stops at its guard."""
    import uuid

    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_merges"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(MERGE_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(MERGE_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        company, report, a, b = uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Shop')", (company,))
        cur.execute(
            "INSERT INTO report (id, entity_id, transaction_date) VALUES (%s, %s, '2026-11-19')", (report, company)
        )
        cur.execute("SELECT edit_version, saved_by_user_id FROM report WHERE id = %s", (report,))
        assert cur.fetchone() == (0, None)
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute("UPDATE report SET edit_version = -1 WHERE id = %s", (report,))

        merge = uuid.uuid4()
        cur.execute(
            "INSERT INTO minty_merge (id, entity_id, kind, merged_id, kept_id, reason) "
            "VALUES (%s, %s, 'account', %s, %s, 'user')",
            (merge, company, a, b),
        )
        cur.execute(
            "INSERT INTO minty_merge_record (merge_id, table_name, column_name, record_id) "
            "VALUES (%s, 'report_expense', 'account_id', %s)",
            (merge, uuid.uuid4()),
        )
        for bad in (("supplier", "user", a, b), ("contact", "manual", a, b), ("contact", "user", a, a)):
            with pytest.raises(psycopg.errors.CheckViolation):
                cur.execute(
                    "INSERT INTO minty_merge (entity_id, kind, reason, merged_id, kept_id) VALUES (%s, %s, %s, %s, %s)",
                    (company, *bad),
                )
        cur.execute("DELETE FROM minty_merge WHERE id = %s", (merge,))
        cur.execute("SELECT count(*) FROM minty_merge_record")
        assert cur.fetchone()[0] == 0  # a merge's records go with it
        cur.execute(
            "INSERT INTO minty_merge (entity_id, kind, merged_id, kept_id, reason) "
            "VALUES (%s, 'contact', %s, %s, 'merged_in_xero')",
            (company, a, b),
        )
        cur.execute("DELETE FROM report WHERE entity_id = %s", (company,))
        cur.execute("DELETE FROM entities WHERE id = %s", (company,))
        cur.execute("SELECT count(*) FROM minty_merge")
        assert cur.fetchone()[0] == 0  # a company's merges go with the company

        again = _run_cli("patch", str(MERGE_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


FX_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-19_exchange_rate.sql"
FX_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-19_exchange_rate_down.sql"


@postgres_only
def test_the_exchange_rate_patch_matches_a_fresh_build_and_holds_all_six_or_none():
    """2026-11-19 (owner): report_expense and bill keep how an AI-read amount in another currency was
    converted - six columns, all set or all empty, a rate above 0 and a basis of 'receipt' or
    'report_date'. Down then up lands on a fresh build; a second run stops at its guard."""
    import uuid

    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_fx"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(FX_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(FX_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        company, report, bill = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Shop')", (company,))
        cur.execute(
            "INSERT INTO report (id, entity_id, transaction_date) VALUES (%s, %s, '2026-11-19')", (report, company)
        )
        six = (
            "original_currency, original_amount, exchange_rate, exchange_rate_date, exchange_rate_basis, "
            "exchange_rate_source"
        )
        good = ("USD", "12.34", "7.8467", "2026-11-13", "receipt", "Frankfurter")
        cur.execute(
            f"INSERT INTO report_expense (report_id, amount, {six}) VALUES (%s, 96.83, %s, %s, %s, %s, %s, %s)",
            (report, *good),
        )
        cur.execute("INSERT INTO report_expense (report_id, amount) VALUES (%s, 10)", (report,))  # none
        cur.execute(
            f"INSERT INTO bill (id, entity_id, amount, {six}) VALUES (%s, %s, 96.83, %s, %s, %s, %s, %s, %s)",
            (bill, company, *good[:4], "report_date", good[5]),
        )
        for bad in (
            ("USD", "12.34", None, "2026-11-13", "receipt", "Frankfurter"),  # not all six
            ("USD", "12.34", "0", "2026-11-13", "receipt", "Frankfurter"),  # no rate
            ("USD", "12.34", "7.8", "2026-11-13", "invoice", "Frankfurter"),  # unknown basis
            ("USD", "12.34", "7.8", "2026-11-13", None, "Frankfurter"),  # no basis
        ):
            for table, extra in (("report_expense", ("report_id", report)), ("bill", ("entity_id", company))):
                with pytest.raises(psycopg.errors.CheckViolation):
                    cur.execute(
                        f"INSERT INTO {table} ({extra[0]}, amount, {six}) VALUES (%s, 1, %s, %s, %s, %s, %s, %s)",
                        (extra[1], *bad),
                    )

        again = _run_cli("patch", str(FX_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


@postgres_only
def test_the_ai_settings_patch_matches_a_fresh_build_keeps_the_readers_on_and_holds_its_ranges():
    """2026-11-20 (owner): ai_policy holds the readers' settings that were each service's environment -
    the two readers' switches, the timeout, the token budget, the thinking level and the largest
    document. Down then up lands on a fresh build; the patch keeps both readers on with the values the
    services ran with; out-of-range values are refused; a second run stops at its guard. (Its location
    column is dropped again by 2026-11-23, so the database is taken back to v0.16 first and the drop
    patch follows the way up, as a database of that age would get them.)"""
    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_ai_settings"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)
        cur.execute(
            "INSERT INTO ai_policy (id, primary_model, model_prices) "
            "VALUES (1, 'gemini-3.5-flash', "
            '\'{"gemini-3.5-flash": {"input": 1.5, "output": 9, "cached_input": 0.15}}\')'
        )

        unpriced = _run_cli("patch", str(PRICES_DOWN), "--apply", database_url=url)
        assert unpriced.returncode == 0, unpriced.stdout + unpriced.stderr
        back = _run_cli("patch", str(NO_LOCATION_DOWN), "--apply", database_url=url)
        assert back.returncode == 0, back.stdout + back.stderr
        down = _run_cli("patch", str(AI_SETTINGS_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(AI_SETTINGS_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        later = _run_cli("patch", str(NO_LOCATION_PATCH), "--apply", database_url=url)
        assert later.returncode == 0, later.stdout + later.stderr
        priced = _run_cli("patch", str(PRICES_PATCH), "--apply", database_url=url)
        assert priced.returncode == 0, priced.stdout + priced.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        cur.execute(
            "SELECT receipt_reader_on, invoice_reader_on, timeout_s, max_output_tokens, thinking_level, "
            "max_file_mb FROM ai_policy"
        )
        assert cur.fetchall() == [(True, True, 25, 4096, "low", 10)]
        for bad in (
            "timeout_s = 4",
            "timeout_s = 121",
            "max_output_tokens = 255",
            "max_output_tokens = 65537",
            "thinking_level = 'extreme'",
            "max_file_mb = 0",
            "max_file_mb = 21",
        ):
            with pytest.raises(psycopg.errors.CheckViolation):
                cur.execute(f"UPDATE ai_policy SET {bad}")
        cur.execute("UPDATE ai_policy SET timeout_s = 120, max_output_tokens = 256, thinking_level = 'minimal'")

        again = _run_cli("patch", str(AI_SETTINGS_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


ENDED_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-20_ai_grant_ended.sql"
ENDED_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-20_ai_grant_ended_down.sql"


@postgres_only
def test_the_grant_ended_patch_matches_a_fresh_build_and_holds_both_or_neither():
    """2026-11-20 (owner): a superuser can end a company's AI grant, and ai_grant keeps who and when -
    ended_at and ended_by, both set or both empty. Down then up lands on a fresh build; a second run
    stops at its guard."""
    import uuid

    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_grant_ended"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(ENDED_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(ENDED_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        company = uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Shop')", (company,))
        cur.execute("INSERT INTO ai_grant (entity_id, tokens_total) VALUES (%s, 20000)", (company,))  # neither
        cur.execute(
            "INSERT INTO ai_grant (entity_id, tokens_total, ended_at, ended_by) "
            "VALUES (%s, 5000, now(), 'boss@test.com')",
            (company,),
        )  # both
        for bad in ("ended_at, ended_by) VALUES (%s, 1, now(), NULL)", "ended_at, ended_by) VALUES (%s, 1, NULL, 'x')"):
            with pytest.raises(psycopg.errors.CheckViolation):
                cur.execute("INSERT INTO ai_grant (entity_id, tokens_total, " + bad, (company,))

        again = _run_cli("patch", str(ENDED_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


LONG_CODES_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-23_long_xero_codes.sql"
LONG_CODES_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-23_long_xero_codes_down.sql"


@postgres_only
def test_a_xero_code_longer_than_ten_is_no_code_for_every_account_type():
    """2026-11-23: a Xero organisation sent CURRENT accounts whose "code" was the account's name
    ("Amount due from LEE Min Ho"); account_code_from_xero blanked a long code for BANK only, so
    account_info.code (10 characters) refused the row and the whole connect failed. Any code over 10
    is a name, not a code: code stays empty, xero_code keeps Xero's value. Down then up lands on a
    fresh build, and the patch can run again."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_long_codes"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        company = uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Noodles')", (company,))

        def stored(kind, xero_code):
            row = uuid.uuid4()
            cur.execute(
                "INSERT INTO account_info (id, entity_id, type, name, xero_account_id, xero_code, status) "
                "VALUES (%s, %s, %s, 'An account', %s, %s, 'ACTIVE')",
                (row, company, kind, str(row), xero_code),
            )
            cur.execute("SELECT code, xero_code FROM account_info WHERE id = %s", (row,))
            return row, cur.fetchone()

        assert stored("CURRENT", "Amount due from LEE Min Ho")[1] == (None, "Amount due from LEE Min Ho")
        assert stored("BANK", "Business Integrated HKD Savings")[1] == (None, "Business Integrated HKD Savings")
        assert stored("EXPENSE", "40990002")[1] == ("40990002", "40990002")
        assert stored("EXPENSE", "ABCDEFGHIJ")[1] == ("ABCDEFGHIJ", "ABCDEFGHIJ")  # exactly 10 is a code
        row, _ = stored("EXPENSE", "400")
        cur.execute(
            "UPDATE account_info SET code = NULL, xero_code = 'KPAY (Noodle Town)', type = 'CURRENT' WHERE id = %s",
            (row,),
        )  # an empty code is filled from Xero's (v0.18 keeps one already there)
        cur.execute("SELECT code FROM account_info WHERE id = %s", (row,))
        assert cur.fetchone()[0] is None

        down = _run_cli("patch", str(LONG_CODES_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        dry = _run_cli("patch", str(LONG_CODES_PATCH), database_url=url)
        assert dry.returncode == 0 and "DRY RUN" in dry.stdout, dry.stdout + dry.stderr
        for _ in range(2):  # CREATE OR REPLACE: a second run changes nothing
            done = _run_cli("patch", str(LONG_CODES_PATCH), "--apply", database_url=url)
            assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
            got = _catalogue(conn)
            diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
            assert not diff, diff
        conn.close()
    finally:
        pg.drop_database(name)


NO_LOCATION_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-23_drop_ai_policy_location.sql"
NO_LOCATION_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-23_drop_ai_policy_location_down.sql"


@postgres_only
def test_ai_policy_has_no_location_and_the_drop_patch_matches_a_fresh_build():
    """2026-11-23 (owner: "no need for setting region"): every AI read runs on Vertex AI's global
    endpoint (minty-shared v0.12), so ai_policy.location and ck_ai_policy_location go. A fresh build
    has neither; down puts the column back (global, the CHECK) and up lands on a fresh build again,
    keeping the policy row; a second run stops at its guard."""
    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_no_location"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)
        assert not any(t == "ai_policy" and c == "location" for t, c, *_ in expected["columns"])
        assert not any(k == "ck_ai_policy_location" for _, k, *_ in expected["constraints"])
        cur.execute(
            "INSERT INTO ai_policy (id, primary_model, model_prices) "
            "VALUES (1, 'gemini-3.5-flash-lite', "
            '\'{"gemini-3.5-flash-lite": {"input": 0.3, "output": 2.5, "cached_input": 0.03}}\')'
        )

        down = _run_cli("patch", str(NO_LOCATION_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        cur.execute("SELECT location FROM ai_policy")
        assert cur.fetchall() == [("global",)]
        done = _run_cli("patch", str(NO_LOCATION_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff
        cur.execute("SELECT primary_model FROM ai_policy")
        assert cur.fetchall() == [("gemini-3.5-flash-lite",)]

        again = _run_cli("patch", str(NO_LOCATION_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already gone from this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


STRICT_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-24_strict_matching.sql"
STRICT_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-24_strict_matching_down.sql"


@postgres_only
def test_matching_is_one_to_one_contacts_are_drafted_and_minty_keeps_its_code():
    """2026-11-24 (the user): accounts are never merged, so one Minty account per Xero account in the
    matching's picks; the contacts step's picks are saved like the accounts'; Xero's code fills
    account_info.code only while it is empty (Minty Code + Xero Code). Down then up lands on a fresh
    build, clearing duplicate picks an open page still had; a second run stops at the guard."""
    import uuid

    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_strict"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)
        # 2026-12-09 (v0.28) came after this patch: back before it first, forward again at the end
        many = _run_cli("patch", str(MANY_DOWN), "--apply", database_url=url)
        assert many.returncode == 0, many.stdout + many.stderr

        company = uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Olive')", (company,))

        def account(code, xero_code, kind="EXPENSE"):
            row = uuid.uuid4()
            cur.execute(
                "INSERT INTO account_info (id, entity_id, type, name, code, xero_code, status, source) "
                "VALUES (%s, %s, %s, %s, %s, %s, 'ACTIVE', 'user')",
                (row, company, kind, f"Account {row}"[:40], code, xero_code),
            )
            return row

        def code_of(row):
            cur.execute("SELECT code, xero_code FROM account_info WHERE id = %s", (row,))
            return cur.fetchone()

        # Minty Code + Xero Code: Xero's code never replaces Minty's
        kept = account("6001", "6001")
        cur.execute("UPDATE account_info SET xero_code = '477', xero_account_id = 'x-w' WHERE id = %s", (kept,))
        assert code_of(kept) == ("6001", "477")
        cur.execute("UPDATE account_info SET type = 'OVERHEADS' WHERE id = %s", (kept,))
        assert code_of(kept) == ("6001", "477")
        blank = account(None, None, "BANK")  # a bank with no code: Xero's fills it
        cur.execute("UPDATE account_info SET xero_code = '090' WHERE id = %s", (blank,))
        assert code_of(blank) == ("090", "090")
        assert code_of(account(None, "469")) == ("469", "469"), "an insert still takes Xero's"

        copies = []
        for guid in ("x-1", "x-2"):
            copy = uuid.uuid4()
            cur.execute(
                "INSERT INTO xero_account (id, entity_id, xero_org_id, xero_guid, code, name, xero_type) "
                "VALUES (%s, %s, 'ORG', %s, '400', 'Advertising', 'EXPENSE')",
                (copy, company, guid),
            )
            copies.append(copy)
        first, second = account("6100", None), account("6101", None)
        cur.execute(
            "INSERT INTO account_match_draft (account_id, entity_id, xero_account_id) VALUES (%s, %s, %s)",
            (first, company, copies[0]),
        )
        with pytest.raises(psycopg.errors.UniqueViolation):
            cur.execute(
                "INSERT INTO account_match_draft (account_id, entity_id, xero_account_id) VALUES (%s, %s, %s)",
                (second, company, copies[0]),
            )

        supplier, other = uuid.uuid4(), uuid.uuid4()
        for row, label in ((supplier, "ABC Supplies"), (other, "Wing Lee")):
            cur.execute(
                "INSERT INTO xero_contact_sync (id, entity_id, name, source) VALUES (%s, %s, %s, 'user')",
                (row, company, label),
            )
        xero_contact = uuid.uuid4()
        cur.execute(
            "INSERT INTO xero_contact (id, entity_id, xero_org_id, xero_guid, name) "
            "VALUES (%s, %s, 'ORG', 'c-1', 'ABC')",
            (xero_contact, company),
        )
        cur.execute(
            "INSERT INTO contact_match_draft (entity_id, contact_id, xero_contact_id) VALUES (%s, %s, %s)",
            (company, supplier, xero_contact),
        )
        cur.execute(
            "INSERT INTO contact_match_draft (entity_id, contact_id, add_to_xero) VALUES (%s, %s, TRUE)",
            (company, other),
        )
        cur.execute(
            "INSERT INTO contact_match_draft (entity_id, slot, xero_contact_id) VALUES (%s, 'director', %s)",
            (company, xero_contact),
        )
        for columns, values in (
            ("(entity_id, slot, add_to_xero) VALUES (%s, 'cash_sale', TRUE)", (company,)),  # a slot needs a contact
            ("(entity_id, slot, xero_contact_id) VALUES (%s, 'tips', %s)", (company, xero_contact)),
            ("(entity_id, xero_contact_id) VALUES (%s, %s)", (company, xero_contact)),  # neither supplier nor slot
            (
                "(entity_id, contact_id, slot, xero_contact_id) VALUES (%s, %s, 'cash_sale', %s)",
                (company, uuid.uuid4(), xero_contact),
            ),
            ("(entity_id, slot) VALUES (%s, 'cash_sale')", (company,)),  # no answer
            (
                "(entity_id, slot, xero_contact_id, add_to_xero) VALUES (%s, 'cash_sale', %s, TRUE)",
                (company, xero_contact),
            ),
        ):
            with pytest.raises(psycopg.errors.CheckViolation):
                cur.execute("INSERT INTO contact_match_draft " + columns, values)
        with pytest.raises(psycopg.errors.UniqueViolation):
            cur.execute(
                "INSERT INTO contact_match_draft (entity_id, slot, xero_contact_id) VALUES (%s, 'director', %s)",
                (company, xero_contact),
            )

        down = _run_cli("patch", str(STRICT_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        cur.execute("UPDATE account_info SET xero_code = '478' WHERE id = %s", (kept,))
        assert code_of(kept) == ("478", "478"), "before v0.18 Xero's code overwrote Minty's"
        cur.execute(
            "INSERT INTO account_match_draft (account_id, entity_id, xero_account_id, picked_at) "
            "VALUES (%s, %s, %s, now() + interval '1 minute')",
            (second, company, copies[0]),
        )
        dry = _run_cli("patch", str(STRICT_PATCH), database_url=url)
        assert dry.returncode == 0 and "DRY RUN" in dry.stdout, dry.stdout + dry.stderr
        done = _run_cli("patch", str(STRICT_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        many = _run_cli("patch", str(MANY_PATCH), "--apply", database_url=url)  # 2026-12-09
        assert many.returncode == 0, many.stdout + many.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff
        cur.execute("SELECT account_id FROM account_match_draft WHERE entity_id = %s", (company,))
        assert cur.fetchall() == [(first,)], "the earliest pick stays; the duplicate is cleared"

        again = _run_cli("patch", str(STRICT_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


PRICES_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-24_ai_model_prices.sql"
PRICES_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-24_ai_model_prices_down.sql"


@postgres_only
def test_the_model_prices_patch_matches_a_fresh_build_prices_the_policy_and_refuses_an_unpriced_model():
    """2026-11-24 (the user): ai_policy.model_prices - each model's Vertex AI price, USD per 1M tokens.
    Down then up lands on a fresh build; the patch prices both Gemini 3.5 models; a policy may not name
    a model without a price; a policy naming a model the patch has no price for stops it; a second run
    stops at its guard."""
    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_ai_prices"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)
        cur.execute(
            "INSERT INTO ai_policy (id, primary_model, model_prices) "
            "VALUES (1, 'gemini-3.5-flash-lite', '{\"gemini-3.5-flash-lite\": {}}')"
        )

        down = _run_cli("patch", str(PRICES_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        cur.execute("UPDATE ai_policy SET primary_model = 'gemini-9-unknown'")
        refused = _run_cli("patch", str(PRICES_PATCH), "--apply", database_url=url)
        assert refused.returncode != 0 and "no price for" in refused.stdout + refused.stderr
        cur.execute("UPDATE ai_policy SET primary_model = 'gemini-3.5-flash-lite', backup_model = 'gemini-3.5-flash'")
        done = _run_cli("patch", str(PRICES_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        cur.execute("SELECT model_prices FROM ai_policy")
        assert cur.fetchone()[0] == {
            "gemini-3.5-flash-lite": {"input": 0.30, "output": 2.50, "cached_input": 0.03},
            "gemini-3.5-flash": {"input": 1.50, "output": 9.00, "cached_input": 0.15},
        }
        for bad in (
            "primary_model = 'gemini-3.8-flash'",  # no price for it
            "backup_model = 'gemini-3.8-flash'",
            "model_prices = '[]'",
        ):
            with pytest.raises(psycopg.errors.CheckViolation):
                cur.execute(f"UPDATE ai_policy SET {bad}")
        with pytest.raises(psycopg.errors.NotNullViolation):
            cur.execute("UPDATE ai_policy SET model_prices = NULL")

        again = _run_cli("patch", str(PRICES_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


SKIPPED_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-26_opening_skipped_at.sql"
SKIPPED_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-26_opening_skipped_at_down.sql"


@postgres_only
def test_the_opening_skipped_patch_matches_a_fresh_build_and_keeps_not_set_apart_from_zero():
    """2026-11-26 (the user): entity_pettycash_settings.opening_skipped_at - onboarding's "Skip for now"
    on the Opening Balance step. Down then up lands on a fresh build (entity_setup_summary ends with
    the column); a company's saved settings survive both ways; "not set" stays NULL, apart from a saved
    0; a second run stops at its guard."""
    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_opening_skipped"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)
        cur.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = 'pettycashv3' "
            "AND table_name = 'entity_setup_summary' ORDER BY ordinal_position DESC LIMIT 1"
        )
        assert cur.fetchone()[0] == "opening_skipped_at"

        cur.execute(
            "INSERT INTO entities (id, name) VALUES (gen_random_uuid(), 'Not set'), (gen_random_uuid(), 'Zero')"
        )
        cur.execute(
            "INSERT INTO entity_pettycash_settings (entity_id, opening_balance, start_date) "
            "SELECT id, CASE WHEN name = 'Zero' THEN 0 END, CASE WHEN name = 'Zero' THEN DATE '2026-11-01' END "
            "FROM entities WHERE name IN ('Not set', 'Zero')"
        )

        down = _run_cli("patch", str(SKIPPED_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(SKIPPED_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        cur.execute(
            "SELECT entity_name, opening_balance, start_date, opening_skipped_at FROM entity_setup_summary "
            "WHERE entity_name IN ('Not set', 'Zero') ORDER BY entity_name"
        )
        rows = cur.fetchall()
        assert [(r[0], r[1] is None, r[2] is None, r[3]) for r in rows] == [
            ("Not set", True, True, None),
            ("Zero", False, False, None),
        ]
        assert rows[1][1] == 0

        again = _run_cli("patch", str(SKIPPED_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


CHANGED_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-27_minty_changed_at.sql"
CHANGED_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-27_minty_changed_at_down.sql"


@postgres_only
def test_the_minty_changed_at_patch_matches_a_fresh_build_and_keeps_the_rows():
    """2026-11-27 (the user): account_info.minty_changed_at and xero_contact_sync.minty_changed_at -
    changed in Minty while Xero was off. Down then up lands on a fresh build; the rows survive both
    ways, unmarked; a second run stops at its guard."""
    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_minty_changed"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        cur.execute("INSERT INTO entities (id, name) VALUES (gen_random_uuid(), 'Offline') RETURNING id")
        entity = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO account_info (entity_id, type, name, xero_account_id) "
            "VALUES (%s, 'EXPENSE', 'Rent', 'x-rent')",
            (entity,),
        )
        cur.execute(
            "INSERT INTO xero_contact_sync (entity_id, xero_contact_id, name) VALUES (%s, 'x-kee', 'Kee Wah')",
            (entity,),
        )

        down = _run_cli("patch", str(CHANGED_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(CHANGED_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        cur.execute("SELECT name, minty_changed_at FROM account_info WHERE entity_id = %s", (entity,))
        assert cur.fetchall() == [("Rent", None)]
        cur.execute("SELECT name, minty_changed_at FROM xero_contact_sync WHERE entity_id = %s", (entity,))
        assert cur.fetchall() == [("Kee Wah", None)]

        again = _run_cli("patch", str(CHANGED_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


CYCLES_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-11-27_ai_grant_cycles.sql"
CYCLES_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-11-27_ai_grant_cycles_down.sql"


@postgres_only
def test_the_ai_cycles_patch_matches_a_fresh_build_and_holds_one_trial_and_one_grant_a_period():
    """2026-11-27 (the user): the AI allowance follows the subscription - ai_grant's source gains 'trial'
    (once per company) and 'cycle' (one per billing period, by its end), ai_policy gains cycle_tokens.
    Down then up lands on a fresh build; the down stops while a trial or cycle grant exists; a second
    run stops at its guard."""
    import uuid

    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_ai_cycles"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        # the 2026-12-02 HKD patch rewrites ck_ai_grant_source on top of this one: off first, back after
        back = _run_cli("patch", str(RETIRED_DOWN), "--apply", database_url=url)  # 2026-12-03
        assert back.returncode == 0, back.stdout + back.stderr
        rate_off = _run_cli("patch", str(RATE_DOWN), "--apply", database_url=url)
        assert rate_off.returncode == 0, rate_off.stdout + rate_off.stderr
        later = _run_cli("patch", str(HKD_DOWN), "--apply", database_url=url)
        assert later.returncode == 0, later.stdout + later.stderr
        down = _run_cli("patch", str(CYCLES_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(CYCLES_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        hkd = _run_cli("patch", str(HKD_PATCH), "--apply", database_url=url)
        assert hkd.returncode == 0, hkd.stdout + hkd.stderr
        rate_on = _run_cli("patch", str(RATE_PATCH), "--apply", database_url=url)
        assert rate_on.returncode == 0, rate_on.stdout + rate_on.stderr
        retired = _run_cli("patch", str(RETIRED_PATCH), "--apply", database_url=url)
        assert retired.returncode == 0, retired.stdout + retired.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        company = uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Shop')", (company,))
        grant = "INSERT INTO ai_grant (entity_id, tokens_total, expires_at, source) VALUES (%s, %s, %s, %s)"
        cur.execute(grant, (company, 280000, "2026-12-27T00:00:00Z", "trial"))
        with pytest.raises(psycopg.errors.UniqueViolation):  # one AI trial per company, ever
            cur.execute(grant, (company, 280000, "2027-01-27T00:00:00Z", "trial"))
        cur.execute(grant, (company, 168000, "2027-01-15T00:00:00Z", "cycle"))
        cur.execute(grant, (company, 280000, "2027-02-15T00:00:00Z", "cycle"))
        with pytest.raises(psycopg.errors.UniqueViolation):  # one grant per billing period
            cur.execute(grant, (company, 280000, "2027-02-15T00:00:00Z", "cycle"))
        cur.execute(grant, (company, 50000, None, "manual"))
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute(grant, (company, 1, None, "monthly"))
        # cycle_tokens itself was dropped on 2026-12-03 (its own test), and with it this patch's guard

        held = _run_cli("patch", str(CYCLES_DOWN), "--apply", database_url=url)
        assert held.returncode != 0 and "still holds trial or cycle grants" in held.stdout + held.stderr
        conn.close()
    finally:
        pg.drop_database(name)


TRIAL_RESET = ROOT / "minty_db" / "schema" / "patches" / "2026-11-27_ai_trial_reset.sql"


@postgres_only
def test_the_trial_reset_gives_every_open_company_one_fresh_trial_and_ends_the_old_grants():
    """2026-11-27 (the user): every company starts again on a fresh 30-day AI trial of 280,000
    tokens; its open one-time default grant ends (kept); an archived company and one with a trial
    already get none; the policy holds the trial and the period size; a second run changes
    nothing."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_trial_reset"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        # the reset sets default_grant and cycle_tokens, dropped on 2026-12-03: back for this test
        back = _run_cli("patch", str(RETIRED_DOWN), "--apply", database_url=url)
        assert back.returncode == 0, back.stdout + back.stderr
        cur.execute(
            "INSERT INTO ai_policy (id, primary_model, default_grant, limit_rules, model_prices) "
            "VALUES (1, 'gemini-3.5-flash-lite', '{\"reads\": 10}', '[{\"reads\": 5}]', "
            '\'{"gemini-3.5-flash-lite": {"input": 0.3, "output": 2.5, "cached_input": 0.03}}\')'
        )
        shop, archived, tried = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Shop'), (%s, 'Tried')", (shop, tried))
        cur.execute("INSERT INTO entities (id, name, archived_at) VALUES (%s, 'Gone', now())", (archived,))
        cur.execute(
            "INSERT INTO ai_grant (entity_id, reads_total, source) VALUES (%s, 10, 'default') RETURNING id",
            (shop,),
        )
        old = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO ai_grant (entity_id, tokens_total, source) VALUES (%s, 50000, 'manual') RETURNING id",
            (shop,),
        )
        top_up = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO ai_grant (entity_id, tokens_total, expires_at, source) "
            "VALUES (%s, 280000, now() + interval '3 days', 'trial')",
            (tried,),
        )

        dry = _run_cli("patch", str(TRIAL_RESET), database_url=url)
        assert dry.returncode == 0, dry.stdout + dry.stderr
        cur.execute("SELECT count(*) FROM ai_grant WHERE source = 'trial'")
        assert cur.fetchone()[0] == 1  # a dry run changes nothing

        done = _run_cli("patch", str(TRIAL_RESET), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        cur.execute(
            "SELECT entity_id, tokens_total, expires_at > now() + interval '29 days', granted_by "
            "FROM ai_grant WHERE source = 'trial' AND entity_id <> %s",
            (tried,),
        )
        assert cur.fetchall() == [(shop, 280000, True, "ai_policy")]
        cur.execute("SELECT ended_by, expires_at <= now() FROM ai_grant WHERE id = %s", (old,))
        assert cur.fetchone() == ("AI trial reset 2026-11-27", True)
        cur.execute("SELECT ended_at FROM ai_grant WHERE id = %s", (top_up,))
        assert cur.fetchone()[0] is None  # a top-up by hand stays
        cur.execute("SELECT default_grant, cycle_tokens, limit_rules FROM ai_policy")
        assert cur.fetchone() == ({"tokens": 280000, "days": 30}, 280000, [])

        again = _run_cli("patch", str(TRIAL_RESET), "--apply", database_url=url)
        assert again.returncode == 0, again.stdout + again.stderr
        cur.execute("SELECT count(*) FROM ai_grant WHERE source = 'trial'")
        assert cur.fetchone()[0] == 2
        conn.close()
    finally:
        pg.drop_database(name)


HKD_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-02_ai_hkd_allowance.sql"
HKD_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-02_ai_hkd_allowance_down.sql"
HKD_POLICY = ROOT / "minty_db" / "schema" / "patches" / "2026-12-02_ai_hkd_policy.sql"
RATE_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-02_ai_user_rate.sql"
RATE_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-02_ai_user_rate_down.sql"
RETIRED_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-03_ai_policy_retired_columns.sql"
RETIRED_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-03_ai_policy_retired_columns_down.sql"


@postgres_only
def test_the_ai_hkd_patch_matches_a_fresh_build_and_the_policy_patch_sets_hkd_20():
    """2026-12-02 (the user): the AI allowance in HKD - ai_grant.hkd_total and 'credit', ai_read.cost_hkd,
    ai_policy.cycle_hkd and hkd_per_usd. Down then up lands on a fresh build; the down stops while an
    HKD grant exists; a second run stops at its guard. The policy patch sets HKD 20, no AI trial and no
    token-sized period grant, and leaves every grant as it was."""
    import uuid
    from decimal import Decimal

    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_ai_hkd"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        back = _run_cli("patch", str(RETIRED_DOWN), "--apply", database_url=url)  # on top of this one
        assert back.returncode == 0, back.stdout + back.stderr
        rate_off = _run_cli("patch", str(RATE_DOWN), "--apply", database_url=url)  # on top of this one
        assert rate_off.returncode == 0, rate_off.stdout + rate_off.stderr
        down = _run_cli("patch", str(HKD_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(HKD_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        rate_on = _run_cli("patch", str(RATE_PATCH), "--apply", database_url=url)
        assert rate_on.returncode == 0, rate_on.stdout + rate_on.stderr
        retired = _run_cli("patch", str(RETIRED_PATCH), "--apply", database_url=url)
        assert retired.returncode == 0, retired.stdout + retired.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff
        # the policy patch below sets the two columns 2026-12-03 dropped: back for the rest
        again_back = _run_cli("patch", str(RETIRED_DOWN), "--apply", database_url=url)
        assert again_back.returncode == 0, again_back.stdout + again_back.stderr

        company = uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Shop')", (company,))
        grant = (
            "INSERT INTO ai_grant (entity_id, tokens_total, hkd_total, expires_at, source) VALUES (%s, %s, %s, %s, %s)"
        )
        cur.execute(grant, (company, 280000, None, "2026-12-27T00:00:00Z", "trial"))
        cur.execute(grant, (company, None, "20.00", "2027-01-01T00:00:00Z", "cycle"))
        cur.execute(grant, (company, None, "5.50", None, "credit"))
        with pytest.raises(psycopg.errors.CheckViolation):  # a grant must cap something
            cur.execute(grant, (company, None, None, None, "credit"))
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute(grant, (company, None, "0", None, "credit"))
        cur.execute(
            "INSERT INTO ai_read (entity_id, module, status, cost_hkd) VALUES (%s, 'petty_cash', 'ok', 0.012)",
            (company,),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute("INSERT INTO ai_read (entity_id, module, cost_hkd) VALUES (%s, 'petty_cash', -1)", (company,))
        cur.execute(
            "INSERT INTO ai_policy (id, primary_model, default_grant, limit_rules, model_prices, cycle_tokens) "
            "VALUES (1, 'gemini-3.5-flash-lite', '{\"tokens\": 280000, \"days\": 30}', '[]', "
            "'{\"gemini-3.5-flash-lite\": {}}', 280000)"
        )
        cur.execute("SELECT cycle_hkd, hkd_per_usd FROM ai_policy")
        assert cur.fetchone() == (None, Decimal("7.8455"))
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute("UPDATE ai_policy SET hkd_per_usd = 0")
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute("UPDATE ai_policy SET cycle_hkd = 0")

        policy = _run_cli("patch", str(HKD_POLICY), "--apply", database_url=url)
        assert policy.returncode == 0 and "APPLIED" in policy.stdout, policy.stdout + policy.stderr
        cur.execute("SELECT default_grant, cycle_tokens, cycle_hkd FROM ai_policy")
        assert cur.fetchone() == (None, None, Decimal("20.00"))
        cur.execute("SELECT count(*) FROM ai_grant WHERE entity_id = %s", (company,))
        assert cur.fetchone()[0] == 3  # grants given before stay

        held = _run_cli("patch", str(HKD_DOWN), "--apply", database_url=url)
        assert held.returncode != 0 and "still holds grants in HKD" in held.stdout + held.stderr
        again = _run_cli("patch", str(HKD_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


LEGAL_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-02_legal_documents_marketing.sql"
LEGAL_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-02_legal_documents_marketing_down.sql"


@postgres_only
def test_the_legal_documents_patch_matches_a_fresh_build_and_records_each_document_once():
    """2026-12-02 (the T&C rework, slice 2): terms_consent records WHICH document was accepted
    (terms, privacy, beta_transition; one row per person, document and version), user.beta_account
    marks the accounts the cutover load brings from the live backup, and marketing_consent keeps
    every marketing choice. Down then up lands on a fresh build; the down stops while a row it would
    lose exists; a second run stops at its guard."""
    import uuid

    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_legal_docs"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(LEGAL_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(LEGAL_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        person = uuid.uuid4()
        cur.execute('INSERT INTO "user" (id, username, password) VALUES (%s, %s, %s)', (person, "beta@x.test", "x"))
        cur.execute('SELECT beta_account FROM "user" WHERE id = %s', (person,))
        assert cur.fetchone() == (False,)  # only the cutover load marks an account

        consent = (
            "INSERT INTO terms_consent (user_id, document, terms_version, document_hash, source) "
            "VALUES (%s, %s, '2026-11-28', 'h', 'beta_transition')"
        )
        for document in ("terms", "privacy", "beta_transition"):
            cur.execute(consent, (person, document))  # the three documents, one version
        with pytest.raises(psycopg.errors.UniqueViolation):  # a retry never writes a second record
            cur.execute(consent, (person, "privacy"))
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute(consent, (person, "cookies"))
        cur.execute(
            "INSERT INTO terms_consent (user_id, terms_version, document_hash, source) "
            "VALUES (%s, 'beta-1', 'h', 'signup_otp') RETURNING document",
            (person,),
        )
        assert cur.fetchone() == ("terms",)  # today's code names no document: the Terms

        choice = (
            "INSERT INTO marketing_consent (user_id, opted_in, wording_version, scope, source) "
            "VALUES (%s, %s, '2026-11-28', 'email', %s)"
        )
        cur.execute(choice, (person, False, "beta_transition"))  # a "no" is on record too
        cur.execute(choice, (person, True, "profile"))
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute(choice, (person, True, "import"))
        cur.execute(
            "SELECT opted_in FROM marketing_consent WHERE user_id = %s ORDER BY changed_at DESC, id LIMIT 1",
            (person,),
        )
        assert cur.fetchone() is not None

        cur.execute('UPDATE "user" SET beta_account = TRUE WHERE id = %s', (person,))
        held = _run_cli("patch", str(LEGAL_DOWN), "--apply", database_url=url)
        assert held.returncode != 0 and "would lose" in held.stdout + held.stderr
        again = _run_cli("patch", str(LEGAL_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr

        cur.execute('DELETE FROM "user" WHERE id = %s', (person,))  # a person's records go with them
        cur.execute("SELECT count(*) FROM marketing_consent WHERE user_id = %s", (person,))
        assert cur.fetchone()[0] == 0
        conn.close()
    finally:
        pg.drop_database(name)


@postgres_only
def test_the_ai_user_rate_patch_matches_a_fresh_build_and_defaults_the_policy_to_ten():
    """2026-12-02 (the user): one person's AI reads a minute - ai_policy.user_reads_per_minute
    (default 10, NULL = no cap, never 0) and ai_read's (user_id, created_at) index. Down then up lands
    on a fresh build and the existing policy row takes 10; a second run stops at its guard."""
    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_ai_rate"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(RATE_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        cur.execute(
            "INSERT INTO ai_policy (id, primary_model, model_prices) "
            "VALUES (1, 'gemini-3.5-flash-lite', '{\"gemini-3.5-flash-lite\": {}}')"
        )
        done = _run_cli("patch", str(RATE_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        cur.execute("SELECT user_reads_per_minute FROM ai_policy")
        assert cur.fetchone() == (10,)
        cur.execute("UPDATE ai_policy SET user_reads_per_minute = NULL")  # no cap
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute("UPDATE ai_policy SET user_reads_per_minute = 0")

        again = _run_cli("patch", str(RATE_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


@postgres_only
def test_the_retired_ai_policy_columns_patch_matches_a_fresh_build_and_refuses_a_value():
    """2026-12-03 (the user): ai_policy loses default_grant, cycle_tokens and limit_rules. Down then up
    lands on a fresh build; the patch stops while any holds a value (limit_rules: anything but '[]'),
    and a second run stops at its guard."""
    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_ai_retired"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)
        retired = ("default_grant", "cycle_tokens", "limit_rules")
        assert not any(t == "ai_policy" and c in retired for t, c, *_ in expected["columns"])

        down = _run_cli("patch", str(RETIRED_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        cur.execute(
            "INSERT INTO ai_policy (id, primary_model, limit_rules, model_prices, cycle_tokens) "
            "VALUES (1, 'gemini-3.5-flash-lite', '[]', '{\"gemini-3.5-flash-lite\": {}}', 280000)"
        )
        held = _run_cli("patch", str(RETIRED_PATCH), "--apply", database_url=url)
        assert held.returncode != 0 and "still holds a value" in held.stdout + held.stderr
        cur.execute("UPDATE ai_policy SET cycle_tokens = NULL, limit_rules = '[{\"reads\": 5}]'")
        rules = _run_cli("patch", str(RETIRED_PATCH), "--apply", database_url=url)  # a cap still set
        assert rules.returncode != 0 and "still holds a value" in rules.stdout + rules.stderr
        cur.execute("UPDATE ai_policy SET limit_rules = '[]'")
        done = _run_cli("patch", str(RETIRED_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        again = _run_cli("patch", str(RETIRED_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already dropped" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


ADJUSTMENT_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-07_report_deposit_correction.sql"
ADJUSTMENT_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-07_report_deposit_correction_down.sql"


@postgres_only
def test_the_deposit_correction_patch_matches_a_fresh_build():
    """2026-12-07 (the owner: the Cash Count's Adjustment): report.deposit_correction, NUMERIC(14,2)
    NULL. Down then up lands on a fresh build; a second run stops at its guard."""
    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_deposit_correction"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)
        assert any(t == "report" and c == "deposit_correction" for t, c, *_ in expected["columns"])

        down = _run_cli("patch", str(ADJUSTMENT_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(ADJUSTMENT_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        again = _run_cli("patch", str(ADJUSTMENT_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


ENTITY_VIEW_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-08_entity_view.sql"
ENTITY_VIEW_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-08_entity_view_down.sql"


@postgres_only
def test_the_entity_view_patch_matches_a_fresh_build_and_keeps_one_row_per_person_and_company():
    """2026-12-08 (the owner: Select Company sorts by "Last viewed", the viewer's own): entity_view,
    one row per person and company - a later visit moves viewed_at, never adds a row - gone with
    either side. Down then up lands on a fresh build; a second run stops at its guard."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_entity_view"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)
        assert any(t == "entity_view" and c == "viewed_at" for t, c, *_ in expected["columns"])

        cur = conn.cursor()
        cur.execute("SET search_path TO pettycashv3")
        person, company = uuid.uuid4(), uuid.uuid4()
        cur.execute(
            "INSERT INTO \"user\" (id, username, email, password) VALUES (%s, 'viewer', 'viewer@x.test', '!')",
            (person,),
        )
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Viewed Co')", (company,))
        upsert = (
            "INSERT INTO entity_view (user_id, entity_id, viewed_at) VALUES (%s, %s, %s) "
            "ON CONFLICT (user_id, entity_id) DO UPDATE SET viewed_at = EXCLUDED.viewed_at"
        )
        cur.execute(upsert, (person, company, "2026-12-01T00:00:00Z"))
        cur.execute(upsert, (person, company, "2026-12-08T00:00:00Z"))
        cur.execute("SELECT count(*), max(viewed_at)::date::text FROM entity_view")
        assert cur.fetchone() == (1, "2026-12-08")
        cur.execute("DELETE FROM entities WHERE id = %s", (company,))
        cur.execute("SELECT count(*) FROM entity_view")
        assert cur.fetchone() == (0,)
        cur.execute('DELETE FROM "user" WHERE id = %s', (person,))
        cur.execute("RESET search_path")  # the catalogue below is compared as first read

        down = _run_cli("patch", str(ENTITY_VIEW_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(ENTITY_VIEW_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        again = _run_cli("patch", str(ENTITY_VIEW_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


COUNTRY_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-09_country_availability.sql"


@postgres_only
def test_the_country_availability_patch_switches_the_gdpr_countries_off_and_lists_five_first():
    """2026-12-09 (the user): Minty is not offered where GDPR or a GDPR-like law applies. A DATA patch:
    those countries go inactive (never deleted), the rest stay active, the lists open on HK, SG, KR, AU,
    US, a company in a country now off keeps it, the schema is untouched, and a second run changes nothing."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_country_availability"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        cur = conn.cursor()
        cur.execute("SET search_path TO pettycashv3")
        cur.execute("DELETE FROM country_info")
        rows = [
            ("AF", "Afghanistan", True, 1),
            ("AU", "Australia", True, 999),
            ("CH", "Switzerland", True, 999),
            ("FR", "France", True, 999),
            ("GB", "United Kingdom", True, 999),
            ("HK", "Hong Kong", True, 999),
            ("KR", "Korea", True, 999),
            ("NO", "Norway", True, 999),
            ("SG", "Singapore", False, 999),
            ("US", "United States", True, 999),
        ]
        cur.executemany(
            "INSERT INTO country_info (country_code, country_name_en, is_active, display_order) "
            "VALUES (%s, %s, %s, %s)",
            rows,
        )
        company = uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name, country_code) VALUES (%s, 'Paris Co', 'FR')", (company,))
        cur.execute("RESET search_path")  # the catalogue below is compared as first read

        done = _run_cli("patch", str(COUNTRY_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        cur.execute("SELECT country_code, is_active, display_order FROM pettycashv3.country_info ORDER BY country_code")
        after = {code: (active, order) for code, active, order in cur.fetchall()}
        assert after == {
            "AF": (True, 999),
            "AU": (True, 4),
            "CH": (False, 999),
            "FR": (False, 999),
            "GB": (False, 999),
            "HK": (True, 1),
            "KR": (True, 3),
            "NO": (False, 999),
            "SG": (True, 2),
            "US": (True, 5),
        }
        cur.execute("SELECT country_code FROM pettycashv3.entities WHERE id = %s", (company,))
        assert cur.fetchone() == ("FR",)  # a company in a country now off keeps it
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff  # data only

        again = _run_cli("patch", str(COUNTRY_PATCH), "--apply", database_url=url)
        assert again.returncode == 0, again.stdout + again.stderr
        cur.execute("SELECT country_code, is_active, display_order FROM pettycashv3.country_info ORDER BY country_code")
        assert {code: (active, order) for code, active, order in cur.fetchall()} == after
        conn.close()
    finally:
        pg.drop_database(name)


MANY_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-09_many_accounts_one_xero_account.sql"
MANY_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-09_many_accounts_one_xero_account_down.sql"


@postgres_only
def test_several_accounts_share_one_xero_account_and_the_patch_matches_a_fresh_build():
    """2026-12-09 (the owner): several Minty accounts may be matched to one Xero account - two active
    accounts on one Xero id and one mirror row, two picks of one Xero account - and a matching may be
    open as 'chart_replaced'. The down stops while any of that is in use; down then up lands on a fresh
    build; a second run stops at the guard."""
    import uuid

    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_many_to_one"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        cur = conn.cursor()
        cur.execute("SET search_path TO pettycashv3")
        company = uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Olive')", (company,))
        copy = uuid.uuid4()
        cur.execute(
            "INSERT INTO xero_account (id, entity_id, xero_org_id, xero_guid, code, name, xero_type) "
            "VALUES (%s, %s, 'ORG', 'x-600', '600', 'Office Expenses', 'EXPENSE')",
            (copy, company),
        )
        accounts = []
        for code in ("6100", "6110"):
            row = uuid.uuid4()
            cur.execute(
                "INSERT INTO account_info (id, entity_id, type, name, code, xero_code, xero_account_id, "
                "xero_account_link_id, status, source) "
                "VALUES (%s, %s, 'EXPENSE', 'Office Expenses', %s, '600', 'x-600', %s, 'ACTIVE', 'user')",
                (row, company, code, copy),
            )
            accounts.append(row)
        cur.execute("SELECT count(*) FROM account_info WHERE entity_id = %s AND active_xero_link = %s", (company, copy))
        assert cur.fetchone() == (2,)
        for row in accounts:
            cur.execute(
                "INSERT INTO account_match_draft (account_id, entity_id, xero_account_id) VALUES (%s, %s, %s)",
                (row, company, copy),
            )
        cur.execute("UPDATE entities SET xero_matching = 'chart_replaced' WHERE id = %s", (company,))
        with pytest.raises(psycopg.errors.InvalidTextRepresentation):
            cur.execute("UPDATE entities SET xero_matching = 'replaced' WHERE id = %s", (company,))
        cur.execute("RESET search_path")  # the catalogue below is compared as first read

        def refused(blocker):
            held = _run_cli("patch", str(MANY_DOWN), "--apply", database_url=url)
            assert held.returncode != 0 and blocker in held.stdout + held.stderr, held.stdout + held.stderr

        refused("still share one Xero account")
        cur.execute("DELETE FROM pettycashv3.account_info WHERE id = %s", (accounts[1],))  # its pick goes too
        other = uuid.uuid4()  # an account not yet linked, picking the same Xero account
        cur.execute(
            "INSERT INTO pettycashv3.account_info (id, entity_id, type, name, code, status, source) "
            "VALUES (%s, %s, 'EXPENSE', 'Stationery', '6120', 'ACTIVE', 'user')",
            (other, company),
        )
        cur.execute(
            "INSERT INTO pettycashv3.account_match_draft (account_id, entity_id, xero_account_id) VALUES (%s, %s, %s)",
            (other, company, copy),
        )
        refused("picks still share one Xero account")
        cur.execute("DELETE FROM pettycashv3.account_match_draft WHERE account_id = %s", (other,))
        refused("chart_replaced matching open")
        cur.execute("UPDATE pettycashv3.entities SET xero_matching = NULL WHERE id = %s", (company,))

        down = _run_cli("patch", str(MANY_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        cur.execute("SET search_path TO pettycashv3")
        with pytest.raises(psycopg.errors.UniqueViolation):
            cur.execute(
                "INSERT INTO account_info (entity_id, type, name, code, xero_account_id, status, source) "
                "VALUES (%s, 'EXPENSE', 'Postage', '6130', 'x-600', 'ACTIVE', 'user')",
                (company,),
            )
        cur.execute("RESET search_path")

        done = _run_cli("patch", str(MANY_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        again = _run_cli("patch", str(MANY_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


PER_MODULE_CONSENT_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-11_per_module_consent.sql"
PER_MODULE_CONSENT_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-11_per_module_consent_down.sql"
PER_MODULE_CONSENT_BACKFILL = ROOT / "minty_db" / "schema" / "patches" / "2026-12-11_per_module_consent_backfill.sql"


@postgres_only
def test_the_per_module_consent_patch_matches_a_fresh_build_and_the_backfill_keeps_todays_outcome():
    """2026-12-11 (the owner): entity_module_subscription.confirmed_at and entity_billing_consent as an
    append-only per-module history. Down then up lands on a fresh build; a second run stops at its
    guard. The backfill confirms the consented trial (keeping the old consent's time), writes one
    'activate' row for it and for the paid module, nothing for the cancelled trial, keeps the
    company row, and refuses a second run."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_per_module_consent"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)
        assert any(t == "entity_module_subscription" and c == "confirmed_at" for t, c, *_ in expected["columns"])

        down = _run_cli("patch", str(PER_MODULE_CONSENT_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr

        # Today's shape: one company row per (entity, payer), three module rows.
        cur = conn.cursor()
        cur.execute("SET search_path TO pettycashv3")
        payer, company = uuid.uuid4(), uuid.uuid4()
        cur.execute(
            "INSERT INTO \"user\" (id, username, email, password) VALUES (%s, 'payer', 'payer@x.test', '!')",
            (payer,),
        )
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Consent Co')", (company,))
        cur.execute(
            "INSERT INTO entity_billing_consent (entity_id, user_id, source, created_at) "
            "VALUES (%s, %s, 'confirmed', '2026-12-01T10:00:00Z')",
            (company, payer),
        )
        rows = {
            "PETTY_CASH": ("trial", None),
            "PAYMENT_REQUEST": ("scheduled_cancel", None),
            "CRM": ("active", "2026-11-01T00:00:00Z"),
        }
        cur.execute("SELECT unnest(enum_range(NULL::module_code))::text")
        codes = {r[0] for r in cur.fetchall()}
        rows = {k: v for k, v in rows.items() if k in codes}
        assert {"PETTY_CASH", "PAYMENT_REQUEST"} <= set(rows)
        paid = next((k for k, v in rows.items() if v[0] == "active"), None)
        # The catalogue the backfill prices from (a fresh build carries none).
        cur.execute("INSERT INTO currency_info (currency_code, currency_name) VALUES ('HKD', 'Hong Kong Dollar')")
        cur.execute(
            "INSERT INTO billing_plan (code, display_name, amount, currency) VALUES "
            "('PETTY_CASH', 'Petty Cash', 28000, 'HKD'), "
            "('PAYMENT_REQUEST', 'Payment Request', 28000, 'HKD'), "
            "('PAYMENT_REQUEST+PETTY_CASH', 'Super Minty', 40000, 'HKD')"
        )
        for code, (phase, billed) in rows.items():
            cur.execute(
                "INSERT INTO entity_module_subscription (entity_id, function_code, payer_user_id, phase, "
                "trial_end, first_billed_at) VALUES (%s, %s, %s, %s, '2027-01-10T00:00:00Z', %s)",
                (company, code, payer, phase, billed),
            )
        cur.execute("RESET search_path")

        done = _run_cli("patch", str(PER_MODULE_CONSENT_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff
        again = _run_cli("patch", str(PER_MODULE_CONSENT_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr

        filled = _run_cli("patch", str(PER_MODULE_CONSENT_BACKFILL), "--apply", database_url=url)
        assert filled.returncode == 0 and "APPLIED" in filled.stdout, filled.stdout + filled.stderr
        cur.execute("SET search_path TO pettycashv3")
        cur.execute("SELECT function_code::text, confirmed_at::text FROM entity_module_subscription ORDER BY 1")
        confirmed = dict(cur.fetchall())
        assert confirmed["PETTY_CASH"] is not None and confirmed["PETTY_CASH"].startswith("2026-12-01")
        assert confirmed["PAYMENT_REQUEST"] is None
        if paid:
            assert confirmed[paid] is None
        # The plan shown: the set continuing after the backfill - Petty Cash alone here (the paid
        # module, when the enum has one, joins it only if its plan exists; priced from the catalogue).
        cur.execute(
            "SELECT DISTINCT c.amount, c.currency::text, p.code FROM entity_billing_consent c "
            "LEFT JOIN billing_plan p ON p.id = c.plan_id WHERE c.function_code IS NOT NULL"
        )
        shown = cur.fetchall()
        if not paid:
            assert shown == [(28000, "HKD", "PETTY_CASH")], shown
        cur.execute(
            "SELECT function_code::text, action, source, actor_user_id = user_id, created_at::date::text "
            "FROM entity_billing_consent WHERE function_code IS NOT NULL ORDER BY 1"
        )
        want = sorted(
            [("PETTY_CASH", "activate", "confirmed", True, "2026-12-01")]
            + ([(paid, "activate", "confirmed", True, "2026-12-01")] if paid else [])
        )
        assert sorted(cur.fetchall()) == want
        cur.execute("SELECT count(*) FROM entity_billing_consent WHERE function_code IS NULL")
        assert cur.fetchone() == (1,)
        cur.execute("RESET search_path")
        twice = _run_cli("patch", str(PER_MODULE_CONSENT_BACKFILL), "--apply", database_url=url)
        assert twice.returncode != 0 and "backfill has run" in twice.stdout + twice.stderr

        cur.execute("SET search_path TO pettycashv3")
        with pytest.raises(Exception, match="ck_ebcon_module_action"):
            cur.execute(
                "INSERT INTO entity_billing_consent (entity_id, user_id, source, function_code) "
                "VALUES (%s, %s, 'confirmed', 'PETTY_CASH')",
                (company, payer),
            )
        conn.close()
    finally:
        pg.drop_database(name)


@postgres_only
def test_consent_is_append_only_in_the_database_and_an_audit_row_may_name_no_payer():
    """2026-12-12 (the owner): entity_billing_consent refuses an UPDATE or DELETE - except a cascade
    from deleting the company or the person, and a dev reset that sets minty.consent_reset for its
    own transaction. subscription_audit_log.payer_user_id may be NULL (a trial nobody activated)."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_consent_append_only"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path TO pettycashv3")
        payer, other, company = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        for uid, mail in ((payer, "p"), (other, "o")):
            cur.execute(
                "INSERT INTO \"user\" (id, username, email, password) VALUES (%s, %s, %s, '!')",
                (uid, mail, f"{mail}@x.test"),
            )
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Append Co')", (company,))
        insert = (
            "INSERT INTO entity_billing_consent (entity_id, user_id, source, function_code, action, "
            "actor_user_id) VALUES (%s, %s, 'confirmed', 'PETTY_CASH', 'activate', %s)"
        )
        cur.execute(insert, (company, payer, other))

        with pytest.raises(Exception, match="append-only"):
            cur.execute("UPDATE entity_billing_consent SET action = 'cancel'")
        with pytest.raises(Exception, match="append-only"):
            cur.execute("DELETE FROM entity_billing_consent")

        # A cascade is not refused: deleting the actor nulls it, deleting the company removes the rows.
        cur.execute('DELETE FROM "user" WHERE id = %s', (other,))
        cur.execute("SELECT actor_user_id FROM entity_billing_consent")
        assert cur.fetchall() == [(None,)]
        cur.execute("DELETE FROM entities WHERE id = %s", (company,))
        cur.execute("SELECT count(*) FROM entity_billing_consent")
        assert cur.fetchone() == (0,)

        # A dev reset may clear rows, for its own transaction only.
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Append Co')", (company,))
        cur.execute(insert, (company, payer, payer))
        conn.autocommit = False
        cur.execute("SET LOCAL minty.consent_reset = 'on'")
        cur.execute("DELETE FROM entity_billing_consent")
        conn.commit()
        conn.autocommit = True
        cur.execute(
            "INSERT INTO entity_billing_consent (entity_id, user_id, source) VALUES (%s, %s, 'confirmed')",
            (company, payer),
        )
        with pytest.raises(Exception, match="append-only"):
            cur.execute("DELETE FROM entity_billing_consent")

        # An audit row with no payer.
        cur.execute(
            "INSERT INTO subscription_audit_log (entity_id, function_code, payer_user_id, action, outcome) "
            "VALUES (%s, 'PETTY_CASH', NULL, 'trial_expired', 'succeeded')",
            (company,),
        )
        cur.execute("SELECT count(*) FROM subscription_audit_log WHERE payer_user_id IS NULL")
        assert cur.fetchone() == (1,)
        conn.close()
    finally:
        pg.drop_database(name)


SETTINGS_HISTORY_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-12_pettycash_settings_history.sql"
SETTINGS_HISTORY_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-12_pettycash_settings_history_down.sql"


@postgres_only
def test_the_pettycash_settings_history_patch_matches_a_fresh_build():
    """2026-12-12 (the user): who changed the Petty Cash start date or opening balance, when, old ->
    new. Down then up lands on a fresh build; only the two fields; the down stops while a row exists;
    a second run stops at its guard; the rows go with the company."""
    import uuid

    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_pc_settings_history"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(SETTINGS_HISTORY_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(SETTINGS_HISTORY_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        entity = uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'History Shop')", (entity,))
        row = "INSERT INTO pettycash_settings_history (entity_id, field, old_value, new_value) VALUES (%s, %s, %s, %s)"
        cur.execute(row, (entity, "start_date", "2026-12-01", "2026-12-03"))
        cur.execute(row, (entity, "opening_balance", None, "1000.00"))
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute(row, (entity, "currency", "HKD", "USD"))

        refused = _run_cli("patch", str(SETTINGS_HISTORY_DOWN), "--apply", database_url=url)
        assert refused.returncode != 0  # a row would be lost
        again = _run_cli("patch", str(SETTINGS_HISTORY_PATCH), "--apply", database_url=url)
        assert again.returncode != 0  # the guard

        cur.execute("DELETE FROM entities WHERE id = %s", (entity,))
        cur.execute("SELECT count(*) FROM pettycash_settings_history")
        assert cur.fetchone() == (0,)
        conn.close()
    finally:
        pg.drop_database(name)


ARREARS_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-12_subscription_arrears.sql"
ARREARS_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-12_subscription_arrears_down.sql"


@postgres_only
def test_the_subscription_arrears_patch_matches_a_fresh_build():
    """2026-12-12 (the owner): the unpaid days of a terminated paid module. Down then up lands on a
    fresh build; one row per failed invoice, company and module; 'settled' needs its time; the span
    stays inside the failed period; the down stops while a row exists; a second run stops at its
    guard; updated_at moves on an update."""
    import uuid

    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_arrears"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(ARREARS_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(ARREARS_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        entity, payer, invoice = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        cur.execute(
            "INSERT INTO currency_info (currency_code, currency_name)"
            " VALUES ('HKD', 'Hong Kong Dollar') ON CONFLICT DO NOTHING"
        )
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Arrears Shop')", (entity,))
        cur.execute(
            "INSERT INTO \"user\" (id, username, email, password) VALUES (%s, 'arrears', 'arrears@x.test', '!')",
            (payer,),
        )
        cur.execute(
            "INSERT INTO subscription_invoice (id, payer_user_id, period_start, period_end, currency,"
            " total, status) VALUES (%s, %s, '2027-01-15', '2027-02-15', 'HKD', 28000, 'void')",
            (invoice, payer),
        )
        row = (
            "INSERT INTO subscription_arrears (entity_id, function_code, payer_user_id,"
            " source_invoice_id, period_start, period_end, ended_at, amount, unit_amount, currency)"
            " VALUES (%s, %s, %s, %s, '2027-01-15', '2027-02-15', %s, 13548, 28000, 'HKD')"
        )
        cur.execute(row, (entity, "PETTY_CASH", payer, invoice, "2027-01-30"))
        with pytest.raises(psycopg.errors.UniqueViolation):
            cur.execute(row, (entity, "PETTY_CASH", payer, invoice, "2027-01-30"))
        with pytest.raises(psycopg.errors.CheckViolation):  # ends after the failed period
            cur.execute(row, (entity, "PAYMENT_REQUEST", payer, invoice, "2027-03-01"))
        with pytest.raises(psycopg.errors.CheckViolation):  # settled with no time
            cur.execute("UPDATE subscription_arrears SET state = 'settled'")
        cur.execute("UPDATE subscription_arrears SET state = 'settled', settled_at = now()")

        refused = _run_cli("patch", str(ARREARS_DOWN), "--apply", database_url=url)
        assert refused.returncode != 0  # what a company owes would be lost
        again = _run_cli("patch", str(ARREARS_PATCH), "--apply", database_url=url)
        assert again.returncode != 0  # the guard
        conn.close()
    finally:
        pg.drop_database(name)


SEVEN_DAYS_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-12_billing_policy_seven_days.sql"
SEVEN_DAYS_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-12_billing_policy_seven_days_down.sql"
FIFTEEN_DAYS_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-15_billing_policy_fifteen_days.sql"
FIFTEEN_DAYS_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-15_billing_policy_fifteen_days_down.sql"


@postgres_only
def test_the_billing_policy_fifteen_days_patch_matches_a_fresh_build():
    """2026-12-15 (the owner): the past-due window is 15 days with retries on days 1, 4, 7, 10 and
    13 (it was 7 / 1,3,5 from 2026-12-12). A fresh build has it. The 2026-12-12 patch, and the
    new patch's down, give the seven-day DEFAULTs; the 2026-12-12 down the old 15 / 1..13; the new
    patch lands on a fresh build again, and a second run changes nothing."""
    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_fifteen_days"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        def defaults():
            cur.execute(
                "SELECT column_name, column_default FROM information_schema.columns"
                " WHERE table_schema = 'pettycashv3' AND table_name = 'billing_policy'"
                " AND column_name IN ('past_due_window_days', 'retry_offsets_days') ORDER BY 1"
            )
            return cur.fetchall()

        fresh = [("past_due_window_days", "15"), ("retry_offsets_days", "'1,4,7,10,13'::character varying")]
        seven = [("past_due_window_days", "7"), ("retry_offsets_days", "'1,3,5'::character varying")]
        assert defaults() == fresh
        for back in (SEVEN_DAYS_PATCH, FIFTEEN_DAYS_DOWN):
            down = _run_cli("patch", str(back), "--apply", database_url=url)
            assert down.returncode == 0, down.stdout + down.stderr
            assert defaults() == seven
        old = _run_cli("patch", str(SEVEN_DAYS_DOWN), "--apply", database_url=url)
        assert old.returncode == 0, old.stdout + old.stderr
        assert defaults()[0] == ("past_due_window_days", "15") and defaults() != fresh
        for _ in range(2):
            done = _run_cli("patch", str(FIFTEEN_DAYS_PATCH), "--apply", database_url=url)
            assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff
    finally:
        pg.drop_database(name)


TRANSFER_INVITATION_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-12_transfer_invitation.sql"
TRANSFER_INVITATION_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-12_transfer_invitation_down.sql"


@postgres_only
def test_the_transfer_invitation_patch_matches_a_fresh_build():
    """2026-12-12 (the owner): invite + transfer in one step. Down then up lands on a fresh build;
    an offer may wait on an invitation with no recipient account, but never on neither; deleting
    the invitation leaves the offer's recipient required again; the down stops while an
    invitation-only offer exists; a second run stops at its guard."""
    import uuid

    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_xferinv"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(TRANSFER_INVITATION_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(TRANSFER_INVITATION_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        entity, payer, invitation = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Handover Shop')", (entity,))
        cur.execute(
            "INSERT INTO \"user\" (id, username, email, password) VALUES (%s, 'payer', 'payer@x.test', '!')",
            (payer,),
        )
        cur.execute(
            "INSERT INTO invitation (id, entity_id, email, role, token) VALUES (%s, %s, 'new@x.test', 'admin', 'tok')",
            (invitation, entity),
        )
        offer = (
            "INSERT INTO subscription_transfer (entity_id, from_user_id, to_user_id, invitation_id, status,"
            " expires_at) VALUES (%s, %s, NULL, %s, 'pending', now() + interval '7 days')"
        )
        with pytest.raises(psycopg.errors.CheckViolation):  # for nobody
            cur.execute(offer, (entity, payer, None))
        cur.execute(offer, (entity, payer, invitation))

        refused = _run_cli("patch", str(TRANSFER_INVITATION_DOWN), "--apply", database_url=url)
        assert refused.returncode != 0  # an offer still waits on its invitation
        again = _run_cli("patch", str(TRANSFER_INVITATION_PATCH), "--apply", database_url=url)
        assert again.returncode != 0  # the guard
        with pytest.raises(psycopg.errors.CheckViolation):  # SET NULL would leave it for nobody
            cur.execute("DELETE FROM invitation WHERE id = %s", (invitation,))
        conn.close()
    finally:
        pg.drop_database(name)


NOTICE_DISMISSAL_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-21_notice_dismissal.sql"
NOTICE_DISMISSAL_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-21_notice_dismissal_down.sql"


@postgres_only
def test_the_notice_dismissal_patch_matches_a_fresh_build():
    """2026-12-21 (the owner): a pop-up a person closed. Down then up lands on a fresh build; one row
    per person and key; a second run stops at its guard; the rows go with the person."""
    import uuid

    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_notice_dismissal"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(NOTICE_DISMISSAL_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(NOTICE_DISMISSAL_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        person = uuid.uuid4()
        cur.execute(
            "INSERT INTO \"user\" (id, username, email, password) VALUES (%s, 'closer', 'closer@x.test', '!')",
            (person,),
        )
        row = "INSERT INTO notice_dismissal (user_id, notice_key) VALUES (%s, %s)"
        cur.execute(row, (person, "trial_ending:e:2027-01-04:d7"))
        cur.execute(row, (person, "trial_ending:e:2027-01-04:d3"))
        with pytest.raises(psycopg.errors.UniqueViolation):
            cur.execute(row, (person, "trial_ending:e:2027-01-04:d7"))

        again = _run_cli("patch", str(NOTICE_DISMISSAL_PATCH), "--apply", database_url=url)
        assert again.returncode != 0  # the guard

        cur.execute('DELETE FROM "user" WHERE id = %s', (person,))
        cur.execute("SELECT count(*) FROM notice_dismissal")
        assert cur.fetchone() == (0,)
        conn.close()
    finally:
        pg.drop_database(name)


CASH_ADDITION_BANK_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-21_cash_addition_bank.sql"
CASH_ADDITION_BANK_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-21_cash_addition_bank_down.sql"


@postgres_only
def test_the_cash_addition_bank_patch_matches_a_fresh_build_and_copies_the_deposit_bank():
    """2026-12-21 (the user): entity_pettycash_settings.cash_addition_bank_account_id - the bank a
    company cash addition comes from. Down then up lands on a fresh build; the patch copies each
    company's deposit bank in (none stays NULL); deleting the account sets it NULL; a second run
    stops at its guard."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_cash_add_bank"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(CASH_ADDITION_BANK_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr

        banked, unbanked, bank = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Shop'), (%s, 'Kiosk')", (banked, unbanked))
        cur.execute(
            "INSERT INTO account_info (id, entity_id, type, name, account_type) "
            "VALUES (%s, %s, 'BANK', 'HSBC', 'bank')",
            (bank, banked),
        )
        cur.execute(
            "INSERT INTO entity_pettycash_settings (entity_id, bank_account_id) VALUES (%s, %s), (%s, NULL)",
            (banked, bank, unbanked),
        )

        done = _run_cli("patch", str(CASH_ADDITION_BANK_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        cur.execute("SELECT entity_id, cash_addition_bank_account_id FROM entity_pettycash_settings ORDER BY entity_id")
        assert dict(cur.fetchall()) == {banked: bank, unbanked: None}

        cur.execute("DELETE FROM account_info WHERE id = %s", (bank,))
        cur.execute(
            "SELECT cash_addition_bank_account_id FROM entity_pettycash_settings WHERE entity_id = %s", (banked,)
        )
        assert cur.fetchone()[0] is None

        again = _run_cli("patch", str(CASH_ADDITION_BANK_PATCH), "--apply", database_url=url)
        assert again.returncode != 0 and "already in this schema" in again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(name)


COA_RENUMBER_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-21_coa_14dec_renumber.sql"


@postgres_only
def test_the_coa_renumber_patch_moves_template_rows_by_name_and_refuses_a_clash():
    """2026-12-21 (the owner): the accounting team's final chart (14 Dec 2026). A DATA patch: a
    company's active Auto Fill rows move to the new code and name by type and name (not by code),
    lose their description, and take the Bill module's copy with them; a row with no match keeps its
    code; a person's own row on a code the chart takes moves to the next free code (Olive & Vine's
    6901 and 6902 became 6913 and 6914), any other is untouched, and so is a row linked to Xero; a
    clash left refuses the whole patch; the schema is untouched and a second run changes nothing."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_coa_renumber"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)
        cur = conn.cursor()
        cur.execute("SET search_path TO pettycashv3")

        shop, clash = uuid.uuid4(), uuid.uuid4()
        cur.execute(
            "INSERT INTO entities (id, name, setup_mode) VALUES (%s, 'Shop', 'minty'), (%s, 'Clash', 'minty')",
            (shop, clash),
        )
        ids = {}

        def account(entity, key, code, label, xero_type, kind, source="template", xero=None, desc="old words"):
            ids[key] = uuid.uuid4()
            cur.execute(
                "INSERT INTO account_info (id, entity_id, code, name, type, account_type, source, description, "
                "xero_account_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (ids[key], entity, code, label, xero_type, kind, source, desc, xero),
            )

        account(shop, "rent", "6003", "Rent", "EXPENSE", "expense")
        account(shop, "short", "6901", "Cash Over / Short", "EXPENSE", "expense")
        account(shop, "office", "6020", "Office Supplies", "EXPENSE", "expense")
        account(shop, "freight", "5001", "Delivery and Transportation Expense", "DIRECTCOSTS", "direct_costs")
        account(shop, "income", "4003", "Other Income", "SALES", "sales")
        account(shop, "hall", "6004", "Hall Expense", "EXPENSE", "expense")
        account(shop, "phone", "6002", "Telephone and Internet", "EXPENSE", "expense")
        account(shop, "own", "6500", "Flowers", "EXPENSE", "expense", source="user")
        account(shop, "meal", "6901", "Meal expense", "EXPENSE", "expense", source="user")
        account(shop, "part", "6903", "Salaries - Part time", "EXPENSE", "expense", source="user")
        account(shop, "linked", "6011", "Marketing & Advertising", "EXPENSE", "expense", xero="xero-1")
        cur.execute(
            "INSERT INTO entity_bill_account_xero (entity_id, account_code, account_name, account_type, "
            "xero_account_id) VALUES (%s, '5001', 'Delivery and Transportation Expense', 'DIRECTCOSTS', ''), "
            "(%s, '6003', 'Rent', 'EXPENSE', ''), (%s, '6901', 'Meal expense', 'EXPENSE', '')",
            (shop, shop, shop),
        )
        # Clash: an old-chart row with no match already sits on 6101, so Rent cannot move there.
        account(clash, "clash_rent", "6003", "Rent", "EXPENSE", "expense")
        account(clash, "clash_hall", "6101", "Hall Expense", "EXPENSE", "expense")

        def row(key):
            cur.execute(
                "SELECT code, name, account_type::text, type, description FROM account_info WHERE id = %s",
                (ids[key],),
            )
            return cur.fetchone()

        refused = _run_cli("patch", str(COA_RENUMBER_PATCH), "--apply", database_url=url)
        out = refused.stdout + refused.stderr
        assert refused.returncode != 0 and "two active accounts" in out and "Clash: code 6101" in out
        assert row("rent") == ("6003", "Rent", "expense", "EXPENSE", "old words")
        cur.execute("UPDATE account_info SET code = '6004' WHERE id = %s", (ids["clash_hall"],))

        done = _run_cli("patch", str(COA_RENUMBER_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        assert row("rent") == ("6101", "Rent", "expense", "EXPENSE", None)
        assert row("short") == ("6998", "Cash over/shortage", "expense", "EXPENSE", None)
        assert row("office") == ("6901", "Supplies and Consumables", "expense", "EXPENSE", None)
        assert row("freight") == ("6903", "Freight & Courier", "expense", "EXPENSE", None)
        assert row("income") == ("4022", "Other income", "sales", "SALES", None)
        assert row("hall") == ("6004", "Hall Expense", "expense", "EXPENSE", None)
        assert row("own") == ("6500", "Flowers", "expense", "EXPENSE", "old words")
        assert row("meal") == ("6913", "Meal expense", "expense", "EXPENSE", "old words")
        assert row("part") == ("6914", "Salaries - Part time", "expense", "EXPENSE", "old words")
        assert row("linked") == ("6011", "Marketing & Advertising", "expense", "EXPENSE", "old words")
        assert row("clash_rent")[:2] == ("6101", "Rent")
        cur.execute(
            "SELECT account_code, account_name, account_type FROM entity_bill_account_xero "
            "WHERE entity_id = %s ORDER BY account_code",
            (shop,),
        )
        assert cur.fetchall() == [
            ("6101", "Rent", "EXPENSE"),
            ("6903", "Freight & Courier", "EXPENSE"),
            ("6913", "Meal expense", "EXPENSE"),
        ]

        again = _run_cli("patch", str(COA_RENUMBER_PATCH), "--apply", database_url=url)
        assert again.returncode == 0 and "rows to move  0  0" in again.stdout, again.stdout + again.stderr
        cur.execute("RESET search_path")
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff
        conn.close()
    finally:
        pg.drop_database(name)


CHART_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-23_account_template_14dec.sql"


@postgres_only
def test_the_chart_patch_replaces_the_starter_chart_with_the_14_dec_chart():
    """2026-12-22 (the user): the starter chart (account_template) is the accounting team's final
    chart - the Aggregate sheet drafted 14 Dec 2026 - and comes from minty-db, not the retired
    Minty repo's load_catalogue.py. A DATA patch: every old row goes, the 242 rows of the new chart
    come in (no descriptions; 6905 Packaging expense for F&B and retail; 6998 and 6999 the
    catch-alls), a dry run changes nothing, a second run gives the same rows, and the schema is
    untouched."""
    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_chart_14dec"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)
        cur = conn.cursor()
        cur.execute("SET search_path TO pettycashv3")
        cur.execute("DELETE FROM account_template")
        cur.execute(
            "INSERT INTO account_template (country_code, business_type, uses_sales_cash, code, name, type, "
            "description) VALUES (NULL, 'fnb', false, '6000', 'Cleaning Expense', 'expense', 'old words')"
        )

        def chart():
            cur.execute(
                "SELECT count(*), count(description), count(*) FILTER (WHERE code = '6000'), min(code), max(code), "
                "md5(string_agg(concat_ws('|', country_code, business_type, uses_sales_cash, code, name, type, "
                "ticked_by_default, pettycash_default, payment_request_default, pettycash_role, is_system, "
                "sort_order), '~' ORDER BY business_type, uses_sales_cash, sort_order, code, name)) "
                "FROM account_template"
            )
            return cur.fetchone()

        before = chart()
        dry = _run_cli("patch", str(CHART_PATCH), database_url=url)
        assert dry.returncode == 0 and "DRY RUN" in dry.stdout, dry.stdout + dry.stderr
        assert chart() == before

        done = _run_cli("patch", str(CHART_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        first = chart()
        assert first[:5] == (242, 0, 0, "1011", "6999")
        cur.execute(
            "SELECT business_type::text, type::text FROM account_template "
            "WHERE code = '6905' AND name = 'Packaging expense' GROUP BY 1, 2 ORDER BY 1"
        )
        assert cur.fetchall() == [("fnb", "expense"), ("retail", "expense")]
        cur.execute("SELECT DISTINCT code, name FROM account_template WHERE code IN ('6998', '6999') ORDER BY 1")
        assert cur.fetchall() == [("6998", "Cash over/shortage"), ("6999", "Other Expense")]

        again = _run_cli("patch", str(CHART_PATCH), "--apply", database_url=url)
        assert again.returncode == 0 and "APPLIED" in again.stdout, again.stdout + again.stderr
        assert chart() == first
        cur.execute("RESET search_path")
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff
        conn.close()
    finally:
        pg.drop_database(name)


#: The first patch day that has a migration (the user, 2026-12-22: "migration and sql"). Every
#: patch from this day on is run by a numbered migration as well as kept as its .sql file.
MIGRATIONS_FROM = "2026-12-21"
AI_READ_ANSWER_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-23_ai_read_answer.sql"
AI_READ_ANSWER_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-23_ai_read_answer_down.sql"


@postgres_only
def test_the_ai_read_answer_patch_matches_a_fresh_build_and_links_one_reading_per_record():
    """2026-12-23 (the user): what the AI answered and what the person saved. Down then up lands on
    a fresh build; one answer per read and one reading per expense line; an expense line only on a
    petty_cash answer; submitted and submitted_at together; a second run stops at its guard; the
    rows go with the read and the company, and a deleted line only unlinks."""
    import json
    import uuid

    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_ai_read_answer"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(AI_READ_ANSWER_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(AI_READ_ANSWER_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        company, report, line, read, read2 = (uuid.uuid4() for _ in range(5))
        cur.execute(
            "INSERT INTO entities (id, name) VALUES (%s, 'Reader Co')",
            (company,),
        )
        cur.execute(
            "INSERT INTO report (id, entity_id, transaction_date) VALUES (%s, %s, '2026-12-23')",
            (report, company),
        )
        cur.execute("INSERT INTO report_expense (id, report_id, amount) VALUES (%s, %s, 10)", (line, report))
        for r in (read, read2):
            cur.execute("INSERT INTO ai_read (id, entity_id, module) VALUES (%s, %s, 'petty_cash')", (r, company))
        answer = json.dumps({"amount": {"value": "12.00"}})
        row = "INSERT INTO ai_read_answer (ai_read_id, entity_id, module, answer) VALUES (%s, %s, %s, %s)"
        cur.execute(row, (read, company, "petty_cash", answer))
        with pytest.raises(psycopg.errors.UniqueViolation):
            cur.execute(row, (read, company, "petty_cash", answer))
        cur.execute(row, (read2, company, "petty_cash", answer))

        with pytest.raises(psycopg.errors.CheckViolation):  # submitted without submitted_at
            cur.execute("UPDATE ai_read_answer SET submitted = '{}' WHERE ai_read_id = %s", (read,))
        cur.execute(
            "UPDATE ai_read_answer SET report_expense_id = %s, submitted = %s, submitted_at = now() "
            "WHERE ai_read_id = %s",
            (line, json.dumps({"amount": {"value": "10.00"}}), read),
        )
        with pytest.raises(psycopg.errors.UniqueViolation):  # one reading per line
            cur.execute("UPDATE ai_read_answer SET report_expense_id = %s WHERE ai_read_id = %s", (line, read2))
        with pytest.raises(psycopg.errors.CheckViolation):  # a line is a petty_cash record
            cur.execute("UPDATE ai_read_answer SET module = 'payment_request' WHERE ai_read_id = %s", (read,))

        again = _run_cli("patch", str(AI_READ_ANSWER_PATCH), "--apply", database_url=url)
        assert again.returncode != 0  # the guard

        cur.execute("DELETE FROM report_expense WHERE id = %s", (line,))
        cur.execute(
            "SELECT report_expense_id, submitted IS NOT NULL FROM ai_read_answer WHERE ai_read_id = %s", (read,)
        )
        assert cur.fetchone() == (None, True)
        cur.execute("DELETE FROM ai_read WHERE id = %s", (read2,))
        cur.execute("SELECT count(*) FROM ai_read_answer")
        assert cur.fetchone() == (1,)
        cur.execute("DELETE FROM report WHERE id = %s", (report,))
        cur.execute("DELETE FROM entities WHERE id = %s", (company,))
        cur.execute("SELECT count(*) FROM ai_read_answer")
        assert cur.fetchone() == (0,)
        conn.close()
    finally:
        pg.drop_database(name)


XERO_RATE_BUDGET_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-24_xero_rate_budget.sql"
XERO_RATE_BUDGET_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-24_xero_rate_budget_down.sql"


@postgres_only
def test_the_xero_rate_budget_patch_matches_a_fresh_build_and_keeps_one_row_per_organisation():
    """2026-12-24 (the user): one shared Xero call budget per organisation. Down then up lands on a
    fresh build; one row per organisation; tokens never below zero; a second run stops at its
    guard."""
    import uuid

    import psycopg

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_xero_rate_budget"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(XERO_RATE_BUDGET_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        done = _run_cli("patch", str(XERO_RATE_BUDGET_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        org = uuid.uuid4()
        row = "INSERT INTO xero_rate_budget (xero_org_id, tokens, refilled_at) VALUES (%s, %s, now())"
        cur.execute(row, (org, 9.5))
        with pytest.raises(psycopg.errors.UniqueViolation):
            cur.execute(row, (org, 1))
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute("UPDATE xero_rate_budget SET tokens = -0.001 WHERE xero_org_id = %s", (org,))

        again = _run_cli("patch", str(XERO_RATE_BUDGET_PATCH), "--apply", database_url=url)
        assert again.returncode != 0  # the guard
        conn.close()
    finally:
        pg.drop_database(name)


XCOL_PATCH = ROOT / "minty_db" / "schema" / "patches" / "2026-12-24_xero_contact_org_link.sql"
XCOL_DOWN = ROOT / "minty_db" / "schema" / "patches" / "2026-12-24_xero_contact_org_link_down.sql"


@postgres_only
def test_the_xero_contact_org_link_patch_backfills_and_the_trigger_keeps_each_organisations_link():
    """2026-12-24 (the user; Lazy Sunday's copies): each contact's Xero link per organisation. Down
    then up lands on a fresh build and backfills the links contacts hold now and the latest one each
    organisation change let go of (never for a merged contact); then the trigger records each new
    link, keeps it when the contact clears its id, moves it when another contact takes that Xero
    contact, and a second run stops at its guard."""
    import uuid

    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_xcol"
    try:
        built = pg.build(name)
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path = pettycashv3")
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        expected = _catalogue(conn)

        down = _run_cli("patch", str(XCOL_DOWN), "--apply", database_url=url)
        assert down.returncode == 0, down.stdout + down.stderr
        entity, org_a, org_b = uuid.uuid4(), str(uuid.uuid4()), str(uuid.uuid4())
        cur.execute("INSERT INTO entities (id, name) VALUES (%s, 'Lazy Sunday')", (entity,))
        linked, let_go, merged, survivor = (uuid.uuid4() for _ in range(4))
        guid = {k: str(uuid.uuid4()) for k in ("linked", "let_go", "merged", "survivor")}
        contact = (
            "INSERT INTO xero_contact_sync (id, entity_id, xero_contact_id, xero_org_id, name) "
            "VALUES (%s, %s, %s, %s, %s)"
        )
        cur.execute(contact, (linked, entity, guid["linked"], org_b, "Tung Ngar"))
        cur.execute(contact, (let_go, entity, None, None, "Telus"))
        cur.execute(contact, (survivor, entity, guid["survivor"], org_b, "Shop"))
        cur.execute(contact, (merged, entity, None, None, "Shop "))
        cur.execute(
            "UPDATE xero_contact_sync SET record_status = 'archived', merged_into_id = %s WHERE id = %s",
            (survivor, merged),
        )
        log = (
            "INSERT INTO contact_change_log (entity_id, contact_id, batch_id, kind, xero_org_id, xero_guid, "
            "changed_at) VALUES (%s, %s, %s, 'unlinked', %s, %s, %s)"
        )
        cur.execute(log, (entity, let_go, uuid.uuid4(), org_a, str(uuid.uuid4()), "2026-12-01"))
        cur.execute(log, (entity, let_go, uuid.uuid4(), org_a, guid["let_go"], "2026-12-16"))  # the latest wins
        cur.execute(log, (entity, merged, uuid.uuid4(), org_a, guid["merged"], "2026-12-16"))

        done = _run_cli("patch", str(XCOL_PATCH), "--apply", database_url=url)
        assert done.returncode == 0 and "APPLIED" in done.stdout, done.stdout + done.stderr
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        def links():
            cur.execute("SELECT contact_id, xero_org_id, xero_contact_id FROM xero_contact_org_link")
            return set(cur.fetchall())

        assert links() == {
            (linked, org_b, guid["linked"]),
            (survivor, org_b, guid["survivor"]),
            (let_go, org_a, guid["let_go"]),
        }

        # an organisation change lets go of the id: the link stays; the next organisation adds its own
        cur.execute("UPDATE xero_contact_sync SET xero_contact_id = NULL, xero_org_id = NULL WHERE id = %s", (linked,))
        assert (linked, org_b, guid["linked"]) in links()
        new_guid = str(uuid.uuid4())
        cur.execute(
            "UPDATE xero_contact_sync SET xero_contact_id = %s, xero_org_id = %s WHERE id = %s",
            (new_guid, org_a, linked),
        )
        assert {(linked, org_b, guid["linked"]), (linked, org_a, new_guid)} <= links()

        # another contact takes that Xero contact in that organisation: the link moves to it
        cur.execute("UPDATE xero_contact_sync SET xero_contact_id = NULL, xero_org_id = NULL WHERE id = %s", (linked,))
        cur.execute(
            "UPDATE xero_contact_sync SET xero_contact_id = %s, xero_org_id = %s WHERE id = %s",
            (new_guid, org_a, let_go),
        )
        got_links = links()
        assert (let_go, org_a, new_guid) in got_links and (linked, org_a, new_guid) not in got_links
        assert (let_go, org_a, guid["let_go"]) not in got_links  # one link per contact and organisation

        # a contact made linked records it too; deleting a contact takes its links
        made = uuid.uuid4()
        cur.execute(contact, (made, entity, str(uuid.uuid4()), org_a, "New"))
        assert any(c == made for c, _o, _x in links())
        cur.execute("DELETE FROM xero_contact_sync WHERE id = %s", (made,))
        assert not any(c == made for c, _o, _x in links())

        again = _run_cli("patch", str(XCOL_PATCH), "--apply", database_url=url)
        assert again.returncode != 0  # the guard
        conn.close()
    finally:
        pg.drop_database(name)


PATCHES = ROOT / "minty_db" / "schema" / "patches"


def _patch_migrations() -> dict[str, str]:
    """Each migration's patch file (by name) -> the migration that runs it."""
    import importlib

    from minty_db.operations import RunPatch

    found: dict[str, str] = {}
    for path in sorted((ROOT / "minty_db" / "migrations").glob("0*.py")):
        module = importlib.import_module(f"minty_db.migrations.{path.stem}")
        for op in module.Migration.operations:
            if isinstance(op, RunPatch):
                assert op.patch not in found, f"{op.patch} is run by {found[op.patch]} and {path.stem}"
                found[op.patch] = path.stem
    return found


def test_every_patch_since_the_migrations_began_has_a_migration():
    """A patch can no longer be forgotten on one database: from MIGRATIONS_FROM on, each up patch
    is run by exactly one migration (``status`` lists it until it is), and every file a migration
    names exists, with its way back when the patch has one."""
    found = _patch_migrations()
    wanted = sorted(p.name for p in PATCHES.glob("*.sql") if p.name >= MIGRATIONS_FROM and not p.stem.endswith("_down"))
    missing = [name for name in wanted if name not in found]
    assert not missing, f"no migration runs {missing}"
    for name in found:
        assert (PATCHES / name).is_file(), name
        assert name >= MIGRATIONS_FROM, f"{name} is older than the migrations"


@postgres_only
def test_migrate_brings_a_database_at_0001_up_to_a_fresh_build_and_skips_what_it_has():
    """Production on 22 Dec 2026: at 0001 without the 21-23 Dec patches. ``status`` lists each
    pending migration, ``migrate`` runs them in order and lands exactly on a fresh build (the 14 Dec
    chart included), and a second ``migrate`` has nothing to do. A database that already has a
    patch (local, prestaging, a fresh build) records its migration without running it again."""
    from minty_db.testing import pg

    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    fresh, old = f"{base}_mig_fresh", f"{base}_mig_old"
    chart_sql = (
        "SELECT count(*), md5(string_agg(concat_ws('|', business_type, uses_sales_cash, code, name, type), '~' "
        "ORDER BY business_type, uses_sales_cash, sort_order, code, name)) FROM account_template"
    )
    try:
        built = pg.build(fresh)
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        skipped = _run_cli("migrate", database_url=url)
        assert skipped.returncode == 0, skipped.stdout + skipped.stderr
        assert "already in this schema" in skipped.stdout
        conn = pg.connect(built.uri)
        expected = _catalogue(conn)
        cur = conn.cursor()
        cur.execute("SET search_path TO pettycashv3")
        cur.execute(chart_sql)
        expected_chart = cur.fetchone()
        assert expected_chart[0] == 242
        conn.close()

        built = pg.build(old)
        url = built.uri + "?schema=pettycashv3"
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("SET search_path TO pettycashv3")
        for down in (
            "2026-12-24_xero_contact_org_link",
            "2026-12-24_xero_rate_budget",
            "2026-12-23_ai_read_answer",
            "2026-12-22_ui_event",
            "2026-12-21_business_type_required",
            "2026-12-21_notice_dismissal",
            "2026-12-21_cash_addition_bank",
        ):
            cur.execute((PATCHES / f"{down}_down.sql").read_text(encoding="utf-8"))
        cur.execute("DELETE FROM account_template")
        cur.execute(
            "INSERT INTO account_template (country_code, business_type, uses_sales_cash, code, name, type) "
            "VALUES (NULL, 'fnb', false, '6000', 'Cleaning Expense', 'expense')"
        )
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        status = _run_cli("status", database_url=url).stdout
        pending = sorted(set(_patch_migrations().values()))
        assert pending and all(f"[ ] {m}" in status for m in pending), status

        done = _run_cli("migrate", database_url=url)
        assert done.returncode == 0, done.stdout + done.stderr
        status = _run_cli("status", database_url=url).stdout
        assert "[ ]" not in status and all(f"[X] {m}" in status for m in pending), status
        cur.execute(chart_sql)
        assert cur.fetchone() == expected_chart
        cur.execute("RESET search_path")
        got = _catalogue(conn)
        diff = {k: (expected[k] - got[k], got[k] - expected[k]) for k in expected if expected[k] != got[k]}
        assert not diff, diff

        again = _run_cli("migrate", database_url=url)
        assert again.returncode == 0 and "No migrations to apply" in again.stdout, again.stdout + again.stderr
        conn.close()
    finally:
        pg.drop_database(fresh)
        pg.drop_database(old)


@postgres_only
def test_a_database_that_ran_the_eight_first_migrations_counts_the_squashed_0002_as_applied():
    """Local `postgres` and prestaging ran 0002-0009 as first written before they were squashed
    into one 0002 (the user, 2026-12-22): its ``replaces`` makes Django count it as applied there
    (``status`` shows ``[-]``), and ``migrate`` does not run it, only records it under its new name
    (it runs what comes after it: 0003_release_next)."""
    import importlib

    from minty_db.testing import pg

    squashed = importlib.import_module("minty_db.migrations.0002_release_2026_12_23").Migration
    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_mig_squash"
    try:
        built = pg.build(name)
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        for app, old in squashed.replaces:
            cur.execute(
                "INSERT INTO pettycashv3.django_migrations (app, name, applied) VALUES (%s, %s, now())", (app, old)
            )
        conn.close()
        assert "[-] 0002_release_2026_12_23" in _run_cli("status", database_url=url).stdout
        again = _run_cli("migrate", database_url=url)
        assert again.returncode == 0, again.stdout + again.stderr
        assert "Applying minty_db.0002_release_2026_12_23" not in again.stdout, again.stdout
        assert "[X] 0002_release_2026_12_23" in _run_cli("status", database_url=url).stdout
    finally:
        pg.drop_database(name)


@postgres_only
def test_a_database_that_ran_0003_to_0005_counts_the_squashed_0003_as_applied():
    """0003_seed_catalogue, 0004_ai_read_answer and 0005_xero_rate_budget were squashed into
    0003_release_next (the user, 2026-12-24): a database that recorded the three counts it as
    applied and ``migrate`` only records it; one at 0002 runs it whole (the patches skip where their
    table exists)."""
    import importlib

    from minty_db.testing import pg

    squashed = importlib.import_module("minty_db.migrations.0003_release_next").Migration
    assert [n for _, n in squashed.replaces] == [
        "0003_seed_catalogue",
        "0004_ai_read_answer",
        "0005_xero_rate_budget",
    ]
    base = os.environ.get("MINTY_TEST_PG_DBNAME", "minty_test")
    name = f"{base}_mig_squash3"
    try:
        built = pg.build(name)
        url = built.uri + "?schema=pettycashv3"
        assert _run_cli("migrate", "--baseline", database_url=url).returncode == 0
        conn = pg.connect(built.uri)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO pettycashv3.django_migrations (app, name, applied) VALUES ('minty_db', %s, now())",
            ("0002_release_2026_12_23",),
        )
        for app, old in squashed.replaces:
            cur.execute(
                "INSERT INTO pettycashv3.django_migrations (app, name, applied) VALUES (%s, %s, now())", (app, old)
            )
        conn.close()
        assert "[-] 0003_release_next" in _run_cli("status", database_url=url).stdout
        again = _run_cli("migrate", database_url=url)
        assert again.returncode == 0, again.stdout + again.stderr
        assert "Applying minty_db.0003_release_next" not in again.stdout, again.stdout
        assert "[X] 0003_release_next" in _run_cli("status", database_url=url).stdout
    finally:
        pg.drop_database(name)
