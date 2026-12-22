# minty-db

The Minty schema (`pettycashv3`) as one Python package, shared by every backend:

- `minty_db.models`: a Django model for each of the 75 tables and 3 views. They are generated from the schema file and never edited by hand.
- `minty_db.enums`: the 22 enum types as Django choices.
- `minty_db.fields`: `CharNField`, `PgEnumField` and `UpdatedAtMixin`.
- `minty_db/migrations`: `0001` is the whole schema. It runs `minty_db/schema/01_schema_rebased.sql`, the reviewed source of truth.
- `minty_db.testing.pg`: the test-database builder and pytest plugin, moved from `Minty/tests/pg_harness.py`.
- `python -m minty_db status | migrate [--baseline]`: migrations, run by hand. No service migrates at deploy.

## Use it in a service

Pin the tag's archive, as with minty-shared, never `git+`. The `python:3.13-slim` images have no git.

```
minty-db @ https://github.com/minty-live/minty-db/archive/refs/tags/v0.1.tar.gz
```

```python
INSTALLED_APPS = [..., "minty_db"]
MIGRATION_MODULES = {"minty_db": None}  # a service never runs minty_db's migrations itself
```

```python
# conftest.py: with MINTY_TEST_PG_URI set, tests run on a Postgres built from the schema file;
# the guard makes the service's own code comparing a UUID with uuid text raise under test
pytest_plugins = ["minty_db.testing.pg", "minty_db.testing.uuid_guard"]
```

Ids are Python `uuid.UUID` objects (owner, 2026-10-28). A `<name>_id` column with a foreign key is a `ForeignKey(<name>)` with `db_constraint=False` and `related_name="+"`, so `obj.<name>_id` and `filter(<name>_id=...)` work as they did on a plain id. Behaviour that one API needs (properties, reverse names, choices) stays in that API, for example as a proxy model.

## Change the schema

The owner approves every schema change first.

Every change is both a migration and a `.sql` patch (the user, 2026-12-22; it replaces the owner's 2026-11-03 "`0001` only"):

1. Edit `minty_db/schema/01_schema_rebased.sql` (Minty's copy is frozen with the archived repo).
2. Run `python scripts/generate_models.py`, which builds a throwaway database and rewrites `models.py` and `enums.py`.
3. Fold the change into `0001`'s STATE half by hand (its DATABASE half already runs the file), until `makemigrations --check` has nothing to write.
4. Write a patch in `minty_db/schema/patches/` that brings a database already at `0001` to the new file: no schema names (the runner sets `search_path`), a guard that refuses a second run (or re-runnable), SELECTs for the report, and its `_down.sql` when it can go back.
5. Add the next numbered migration in `minty_db/migrations/` that runs it: `RunPatch("<file>", skip_if="<query true when the schema already has it>")` (no `skip_if` for a re-runnable patch). `test_every_patch_since_the_migrations_began_has_a_migration` fails until you do.
   One migration per live patch: at the production release, squash every migration production has not applied into one (`replaces`, `atomic = False`) and delete the files it replaces - see `docs/features/minty-db.md`.
6. Tag a new version. On each database: `python -m minty_db status` (what it is missing), `python -m minty_db patch <file>` (the dry run and its report), then `python -m minty_db migrate` (ask first for Supabase). Then bump the pin in each service that needs the change.

Keep changes additive first: add now, remove in a later tag, so a service on the older pin keeps working.

## Develop

```
uv venv --python 3.13 .venv
uv pip install --python .venv/Scripts/python.exe -e ".[dev]"
pytest -q                                                    # SQLite
MINTY_TEST_PG_URI=postgresql://postgres:***@localhost:5432/postgres MINTY_TEST_PG_DBNAME=mintydb_<you> pytest -q
```
