# Khor Guard mobile app — overview

A Flutter client for the Khor Guard poultry vision backend. It does three things
a farmer can do standing in a shed with one hand free:

| # | Feature | What the farmer does | What they get back |
|---|---------|----------------------|--------------------|
| 1 | **Detect** | Takes one photo | Yes / No, plus a bird count and confidence |
| 2 | **Live segmentation** | Points the camera and presses start | Masked video in real time, with live counts |
| 3 | **Flock health** | Takes a photo, or streams | A 0–100 health score and per-signal breakdown |

Everything that comes back is written to a local SQLite database before it is
shown, so the History tab works with no connection. That is not a nicety — a
poultry shed is usually the worst-connected building on the property.

## The screens

```
Overview (dashboard)
├── active flock: placed / alive / mortality %
├── today: detections, open alerts, flocks, birds
└── needs attention: alert list

Detect            →  camera or gallery → yes/no card → optional boxes overlay
Live              →  camera preview → WebSocket → annotated frames + stats bar
Health            →  photo or live stream → gauge, counts, signal bars
History           →  three tabs, read from the local database
Settings          →  server address, active flock, sample/clear local data
```

## Status of each feature

- **Detect** — complete, against `POST /detection/analyze`.
- **Live segmentation** — complete, against `WS /segmentation/stream`.
- **Health** — the app is complete; the *server* runs a placeholder model until
  the trained weights are dropped in. The app shows an amber banner the whole
  time that is true, and the banner disappears on its own once the model
  lands. See `07_adding_health_model.md`.

## Reading order

1. `02_architecture.md` — how the layers fit together
2. `03_api_contract.md` — every endpoint and socket message
3. `04_database.md` — both schemas, server and on-device
4. `05_ui_theme.md` — colours, components, where they come from
5. `06_setup.md` — getting it running
6. `07_adding_health_model.md` — plugging in the real health model
