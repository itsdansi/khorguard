# Setup

## 1. Backend

Everything runs natively — no containers.

```bash
cd khorguard
brew install postgresql@16   # once, if you do not have it
make                         # setup -> build -> run
```

`make` alone does the lot: starts Postgres, creates the `khorguard` role and
database if missing, writes `.env`, `uv sync`, compile-checks the code,
creates the tables, seeds sample rows, and starts the API on
<http://localhost:8000/docs>.

Without `make`:

```bash
brew services start postgresql@16
psql -d postgres -c "CREATE ROLE khorguard LOGIN PASSWORD 'khorguard' CREATEDB"
createdb -O khorguard khorguard

cp .env.example .env
uv sync
uv run python -m scripts.seed_db
uv run uvicorn core.main:app --reload --host 0.0.0.0 --port 8000
```

`--host 0.0.0.0` matters. On `127.0.0.1` the API is reachable only from this
machine, and a phone on the same Wi-Fi will not see it.

### Targets

```
make db        start Postgres, ensure role + db   make test    run the tests
make db-stop   stop Postgres                      make lint    ruff check + format
make db-reset  drop the db, recreate, reseed      make fmt     format and autofix
make reseed    drop tables and reseed             make psql    psql shell
make dev       API with reload                    make clean   remove caches
make app-setup flutter create + pub get           make help    list everything
```

On a different Postgres major version, or a different host:

```bash
make PG=postgresql@17
make PGHOST=db.internal PGPORT=5433
```

`make db` skips Homebrew entirely if something is already answering on the
port — Postgres.app or a remote server both work.

### Not on macOS, or no Homebrew?

Install PostgreSQL 16 however you like, create the role and database as in the
manual block above, and the rest of the targets work unchanged. A managed
provider's URL (Neon, Supabase, RDS) can be pasted straight into
`DATABASE_URL` — the `postgres://` prefix is rewritten to the asyncpg driver
automatically.

### Models

`core/config.py` expects:

| Setting | Default | Needed for |
|---|---|---|
| `yolo_model_path` | `models/yolov11s.pt` | detection |
| `segmentation_model_path` | `models/best_high_range.pt` | segmentation |
| `health_model_path` | `models/khorguard_health.pt` | health — placeholder runs until this exists |

Detection and segmentation fail at import if their weights are missing. The
health model does not — that is the point of the placeholder.

### A note on pyproject.toml

`[tool.setuptools]` used to declare a `src/` layout that does not exist in
this repository, which would have broken any attempt to install the project,
and `[tool.pytest.ini_options]` pointed `pythonpath` at the same missing
directory. Both now point at the repository root.

The dev tools also moved from `[project.optional-dependencies]` into
`[dependency-groups]`. uv installs dependency groups by default and extras
only on request, so previously `uv sync` quietly left out pytest, ruff and
httpx. Use `uv sync --no-dev` for a production install.

Because `pyproject.toml` changed, the first `uv sync` regenerates `uv.lock`.
That is expected.

## 2. Generate the platform folders

The repo holds `lib/`, `pubspec.yaml` and `docs/` — the `android/` and `ios/`
folders are generated, not committed:

```bash
cd mobile_app
flutter create . --project-name khorguard --platforms=android,ios
flutter pub get
```

`flutter create` will not overwrite `lib/` or `pubspec.yaml`.

Requires **Flutter 3.27+** (Dart 3.6+) — the theme uses `Color.withValues()`.

## 3. Permissions

### Android — `android/app/src/main/AndroidManifest.xml`

```xml
<uses-permission android:name="android.permission.INTERNET" />
<uses-permission android:name="android.permission.CAMERA" />
<uses-feature android:name="android.hardware.camera" android:required="false" />
```

For a plain-HTTP server during development, add to `<application>`:

```xml
android:usesCleartextTraffic="true"
```

Android 9+ blocks cleartext by default, and the symptom is a connection error
that looks exactly like the server being down. Use HTTPS in production and drop
this line.

### iOS — `ios/Runner/Info.plist`

```xml
<key>NSCameraUsageDescription</key>
<string>Khor Guard uses the camera to detect and assess your birds.</string>
<key>NSPhotoLibraryUsageDescription</key>
<string>Khor Guard reads photos you choose to analyse.</string>
```

Plus, for a plain-HTTP dev server:

```xml
<key>NSAppTransportSecurity</key>
<dict><key>NSAllowsArbitraryLoads</key><true/></dict>
```

## 4. Point the app at the server

**Settings → Server**, then **Test**.

| Running on | Address |
|---|---|
| Android emulator | `http://10.0.2.2:8000` (the default) |
| iOS simulator | `http://127.0.0.1:8000` |
| Real device | `http://<your machine's LAN IP>:8000` |

Find the LAN IP with `ipconfig getifaddr en0` (macOS) or `hostname -I` (Linux).
Phone and machine must be on the same network.

## 5. Run

```bash
flutter run
```

## Troubleshooting

**`asyncpg.exceptions.InvalidCatalogNameError: database "khorguard" does not
exist`** — Postgres is up but the database was never created. `make db`
creates both the role and the database.

**`ConnectionRefusedError` on startup** — Postgres is not running, or is on a
different port. Check with `pg_isready -h localhost -p 5432`, then `make db`.

**`psql: role "khorguard" does not exist`** — run `make db`, which creates it.
If `psql -d postgres` itself fails, your Homebrew Postgres never initialised:
`brew services restart postgresql@16`.

**A schema change did not appear** — `init_db()` only creates what is missing;
it never alters an existing table. Run `make reseed`, or add Alembic (doc 04).

**"Cannot reach the server"** (from the app) — in order: is uvicorn bound to `0.0.0.0`; is the
address in Settings the LAN IP rather than localhost; are both devices on the
same Wi-Fi; is `usesCleartextTraffic` set on Android.

**The live stream connects then stalls** — the socket drops a frame while one
is still unanswered, by design. A stalled stream means the server is not
replying: check the uvicorn log for an inference error, usually a missing or
mismatched segmentation model.

**Camera preview is black on an emulator** — most emulators have no real
camera. Use the gallery picker on Detect, and a physical device for Live.

**Health results look invented** — they are. The placeholder is running. See
`07_adding_health_model.md`.
