# Database

Two schemas, deliberately close to each other: the server's **PostgreSQL**
(SQLAlchemy 2.0, async, asyncpg) and the phone's SQLite (sqflite). The phone
holds a subset — whatever it needs to show History without a connection. It
stays SQLite because it is a phone; nothing else would make sense there.

---

## Server — PostgreSQL

### Why these type choices

**`JSONB`, not `JSON`.** `boxes`, `indicators` and `summary` use
`JSON().with_variant(JSONB, "postgresql")` — binary on Postgres, plain JSON on
SQLite so the test suite still runs off a throwaway file. JSONB is stored
parsed rather than as text, so it can actually be queried:

```sql
-- every scan that found a live bird
SELECT count(*) FROM detection_record
WHERE boxes @> '[{"is_chicken": true}]';

-- the first box's confidence, as a number
SELECT (boxes -> 0 ->> 'confidence')::float FROM detection_record;
```

With plain `JSON` both of those re-parse the text on every row.

**Enums are `VARCHAR` + `CHECK`, not native Postgres `ENUM` types.** Adding a
value to a native enum needs `ALTER TYPE`, which does not roll back inside a
transaction and is awkward in a migration. A `CHECK` constraint is a plain DDL
change. `values_callable` makes them store `at_risk`, not `AT_RISK`, so the
table reads the same as the API's JSON.

**Ids are `VARCHAR(32)`** holding a uuid4 hex, generated in Python. Postgres
has a native `uuid` type and `gen_random_uuid()`; the string keeps the ids
identical across the server and the phone's SQLite cache, which matters for the
`remote_id` mapping below.

### Pooling

Set in `core/config.py`, applied in `core/db/session.py`:

| Setting | Default | Why |
|---|---|---|
| `DB_POOL_SIZE` | 10 | steady-state connections |
| `DB_MAX_OVERFLOW` | 20 | burst room |
| `DB_POOL_RECYCLE_SECONDS` | 1800 | drops connections before a proxy or managed provider kills them mid-query |
| `DB_ECHO` | false | logs every statement — useful once, noisy forever |

`pool_pre_ping=True` is always on: it costs one cheap round trip and avoids the
"server closed the connection unexpectedly" class of error after an idle spell.

Each live WebSocket writes a session row when it closes, so if many farmers
stream at once, `DB_POOL_SIZE` is the number to raise.

### URL handling

`to_async_url()` rewrites `postgres://` and `postgresql://` to
`postgresql+asyncpg://`. Managed providers hand out the bare form, so their URL
can be pasted into `.env` untouched.

### Tables — `core/db/models.py`

Six tables.

```
farm ──< flock ──< detection_record
                ├─< health_record
                ├─< segmentation_session
                └─< alert
```

### `farm`
`id` · `name` · `location` · `owner_name` · `shed_count` · timestamps

### `flock`
One batch of birds placed on one date. Broiler cycles run 35–42 days.

`id` · `farm_id` · `name` · `shed_label` · `breed` ·
`stage` (`brooding`/`growing`/`finishing`/`laying`/`closed`) ·
`placed_on` · `initial_count` · `current_count` · `mortality_count`

`mortality_rate` is a Python property, not a column — it is derived, so storing
it would just be a second thing to keep in step.

### `detection_record`
`id` · `flock_id` · **`is_chicken`** · `chicken_count` · `top_confidence` ·
`source` · `image_width` · `image_height` · `boxes` (JSON) ·
`annotated_path` · `inference_ms` · `note`

### `segmentation_session`
`id` · `flock_id` · `source` · `started_at` · `ended_at` · `total_frames` ·
`total_detections` · `avg_objects_per_frame` · `peak_objects` · `avg_fps` ·
`artifact_path` · `summary` (JSON)

Written when a stream stops or a batch video finishes. Per-frame detail is
**not** stored — a ten-minute stream is ~5,000 frames and the aggregates are
what anyone actually reads.

### `health_record`
`id` · `flock_id` · `status` · `score` (0–100) · `confidence` ·
`birds_assessed` · `healthy_count` · `at_risk_count` · `sick_count` ·
`indicators` (JSON) · `model_version` · `source` · `note`

`model_version` matters: once the real model lands you will want to tell its
rows apart from the placeholder's.

### `alert`
`id` · `flock_id` · `severity` (`info`/`warning`/`critical`) · `title` ·
`body` · `source_feature` · `is_read`

### Indexes

Every history endpoint runs "newest first, optionally filtered by flock", so
the indexes are composite rather than per-column:

| Index | Serves |
|---|---|
| `ix_detection_record_flock_created` | `/detection/records?flock_id=` |
| `ix_detection_record_created` | `/detection/records` unfiltered |
| `ix_health_record_flock_created` | `/health-analysis/records?flock_id=` |
| `ix_health_record_created` | `/health-analysis/records` unfiltered |
| `ix_segmentation_session_created` | `/segmentation/sessions` |
| `ix_alert_unread_created` | the dashboard's unread-alerts query |

`flock_id` carries no standalone index on the two record tables — the composite
already covers any lookup one would serve.

Verified on Postgres 16 with 80,000 rows: the unfiltered history query plans as
`Index Scan Backward using ix_detection_record_created`, with no sort step.
(On the seeded 24 rows it sequential-scans, which is correct — Postgres will
not use an index on a table that small.)

### Setup

```bash
make db           # start Postgres, create the role and database if missing
make seed         # create the tables, insert sample rows if empty
make reseed       # drop every table and start over
make db-reset     # drop the whole database, recreate, reseed
```

`scripts.seed_db` is idempotent: it creates the tables and only inserts sample
rows when the database is empty, so running it repeatedly is safe.

Everything runs natively — PostgreSQL comes from Homebrew (`make pg-install`),
not a container.

Seed contents: 1 farm, 3 flocks, 24 detections, 3 segmentation sessions,
15 health records, 3 alerts.

### Migrations — not done yet

Tables are created on startup by `init_db()` (`Base.metadata.create_all`). That
creates what is missing and **silently ignores changes to tables that already
exist** — a renamed or retyped column will not appear, and you will chase a
confusing error.

That is tolerable in development and not in production. Add Alembic before the
first deployment with data you care about:

```bash
alembic init migrations
# point sqlalchemy.url at DATABASE_URL, target_metadata at Base.metadata
alembic revision --autogenerate -m "initial"
alembic upgrade head
```

Then drop the `init_db()` call from the lifespan in `core/main.py`.

---

## Phone — `lib/data/local/database_helper.dart`

Five tables, no `farm` (the app only ever scopes to one).

| Table | Purpose |
|---|---|
| `flocks` | cached from `/farm/flocks`, for the picker |
| `detections` | every scan run on this phone |
| `segmentation_sessions` | one row per stream |
| `health_records` | every assessment |
| `alerts` | cached from `/farm/alerts` |

Two columns exist on the phone that do not exist on the server:

- **`remote_id`** — the server's id when the row was saved there, `NULL` when it
  was not. Keeps local and server identity apart.
- **`synced`** — `0` when the row has never reached the server. Nothing consumes
  it yet; it is the hook for an offline-queue upload, which is the obvious next
  piece of work.

### Changing the schema

`DatabaseHelper._migrate` runs on version bump. Add one block per version and
raise `schemaVersion`:

```dart
static const int schemaVersion = 2;

Future<void> _migrate(Database db, int from, int to) async {
  if (from < 2) {
    await db.execute('ALTER TABLE $tableDetections ADD COLUMN weather TEXT');
  }
}
```

Do not edit `_createAll` alone — a fresh install would get the new column and
an upgrade would not.

### Sample data

`SeedData.seedIfEmpty()` runs from `main()` and fills the tables the first time
only, so a fresh install has something to show before it has ever reached the
API. Settings → **Load sample data** runs it on demand; **Clear local data**
empties every table but keeps the schema.
