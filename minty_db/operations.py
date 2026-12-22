"""The migration operations: building the schema from the reviewed SQL file (0001), and running one
of the hand-run patches in minty_db/schema/patches/ (0002 on)."""

import os

from django.db.migrations.operations.base import Operation

from minty_db import BUILT_SCHEMA, DEFAULT_SCHEMA, PATCHES_DIR, SCHEMA_SQL


class RunSchemaFile(Operation):
    """Run ``01_schema_rebased.sql`` and rename its schema to ``MINTY_DB_SCHEMA``.

    Postgres only, and only into a database that does not have the schema yet. An existing
    database (production, development, a local copy) already IS this schema: baseline it with
    ``python -m minty_db migrate --baseline`` (which records 0001 without running it). A SQLite
    unit run never migrates minty_db (``MIGRATION_MODULES = {"minty_db": None}``).
    """

    reversible = False
    reduces_to_sql = False

    def state_forwards(self, app_label, state):
        pass

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        connection = schema_editor.connection
        if connection.vendor != "postgresql":
            raise RuntimeError(
                "minty_db 0001 builds the Postgres schema; a SQLite run sets MIGRATION_MODULES = {'minty_db': None}"
            )
        schema = os.environ.get("MINTY_DB_SCHEMA", DEFAULT_SCHEMA)
        with connection.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_namespace WHERE nspname = %s", [schema])
            if cur.fetchone():
                raise RuntimeError(
                    f"schema {schema!r} already exists: record 0001 with `python -m minty_db migrate --baseline` "
                    "instead of running it"
                )
            cur.execute(SCHEMA_SQL.read_text(encoding="utf-8"))
            cur.execute(f'ALTER SCHEMA {BUILT_SCHEMA} RENAME TO "{schema}"')

    def database_backwards(self, app_label, schema_editor, from_state, to_state):
        raise NotImplementedError("0001 is the whole schema; it is never reversed")

    def describe(self):
        return "Run 01_schema_rebased.sql and rename its schema to MINTY_DB_SCHEMA"


class RunPatch(Operation):
    """Run one patch file from ``minty_db/schema/patches/`` - the same file ``python -m minty_db
    patch`` runs by hand - so a database's ``django_migrations`` says which patches it has
    (the user, 2026-12-22: "migration and sql").

    ``skip_if`` is a query whose one value is true when the schema already has the change: a fresh
    build (01_schema_rebased.sql is always the whole schema), or a database patched by hand before
    the patch had a migration. The migration is then recorded without running the file, whose
    guard would refuse. A patch that is safe to run again (``ADD VALUE IF NOT EXISTS``, a data
    patch) needs none. The way back is the patch's ``_down.sql``, when it has one.

    No state change: 0001's STATE half is regenerated with the models at every version, so it
    already carries what the patch adds. Postgres only; the APIs never run minty_db's migrations.
    """

    reduces_to_sql = False

    def __init__(self, patch, skip_if=None):
        self.patch = patch
        self.skip_if = skip_if

    @property
    def _down(self):
        return PATCHES_DIR / self.patch.replace(".sql", "_down.sql")

    @property
    def reversible(self):
        return self._down.is_file()

    def deconstruct(self):
        kwargs = {"skip_if": self.skip_if} if self.skip_if else {}
        return (self.__class__.__qualname__, [self.patch], kwargs)

    def state_forwards(self, app_label, state):
        pass

    def _run(self, schema_editor, path):
        connection = schema_editor.connection
        if connection.vendor != "postgresql":
            raise RuntimeError(f"{self.patch} is a Postgres patch")
        with connection.cursor() as cur:
            cur.execute(path.read_text(encoding="utf-8"))

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        if self.skip_if:
            with schema_editor.connection.cursor() as cur:
                cur.execute(self.skip_if)
                if cur.fetchone()[0]:
                    print(f"\n    {self.patch}: already in this schema, recorded without running", end="")
                    return
        self._run(schema_editor, PATCHES_DIR / self.patch)

    def database_backwards(self, app_label, schema_editor, from_state, to_state):
        if not self.reversible:
            raise NotImplementedError(f"{self.patch} has no way back")
        self._run(schema_editor, self._down)

    def describe(self):
        return f"Run patches/{self.patch}"
