# Khor Guard — mobile app

Flutter client for the Khor Guard poultry vision backend.

- **Detect** — one photo, yes/no, bird count, confidence
- **Live segmentation** — real-time masked video over a WebSocket
- **Flock health** — 0–100 score from a photo or a live stream
- **History** — everything, read from a local database, works offline

## Quick start

```bash
# backend, from the repo root
brew install postgresql@16    # once
make                          # setup -> build -> run, http://localhost:8000/docs

# app
cd mobile_app
flutter create . --project-name khorguard --platforms=android,ios
flutter pub get
flutter run
```

Then set the server address in **Settings → Server** and press **Test**.
Requires Flutter 3.27+.

## Docs

| | |
|---|---|
| [01 Overview](docs/01_overview.md) | what it does, screen by screen |
| [02 Architecture](docs/02_architecture.md) | layers, streaming design, file map |
| [03 API contract](docs/03_api_contract.md) | every endpoint and socket message |
| [04 Database](docs/04_database.md) | server and on-device schemas |
| [05 UI and theme](docs/05_ui_theme.md) | colours, components, patterns |
| [06 Setup](docs/06_setup.md) | full setup and troubleshooting |
| [07 Health model](docs/07_adding_health_model.md) | plugging in the trained model |

## Note

The health feature currently runs against a **placeholder model** on the
server. The app shows an amber banner the whole time that is true, and the
banner clears itself once real weights are dropped at
`models/khorguard_health.pt`. See doc 07.
