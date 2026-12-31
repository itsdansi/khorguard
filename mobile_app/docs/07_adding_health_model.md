# Plugging in the health model

The health feature is built end to end — API, WebSocket, database, screens —
against a placeholder, so nothing in the app changes when the real model
arrives. This is what to do when it does.

## Where it lives

```
ml/poultry_health/
├── model.py      PoultryHealthModel  ← the only file you need to touch
└── schemas.py    BirdHealth, HealthAssessment

app/health/
├── service.py    holds the single shared instance
├── router.py     REST + WebSocket
└── schemas.py    response shapes
```

`PoultryHealthModel` is deliberately separate from the YOLO detection and
segmentation classes. It implements the same `VisionModel` interface
(`is_ready`, `load`, `predict`), so the router does not know or care which
model is behind it.

## The three steps

### 1. Drop the weights in

Default path is `models/khorguard_health.pt` — change it with
`HEALTH_MODEL_PATH` in `.env`.

### 2. Fill in the two hooks

```python
def _load_weights(self, path: Path) -> Any:
    """Called once at startup when the file exists."""
    from ultralytics import YOLO
    return YOLO(str(path))
    # or, for TorchScript:
    # import torch
    # return torch.jit.load(str(path), map_location=settings.model_device)

def _run_inference(self, frame: np.ndarray) -> dict[str, Any] | None:
    """One BGR frame in, {"birds": [...]} out. Return None to fall back."""
```

Each bird in the returned list needs:

```python
{
    "status": "healthy" | "at_risk" | "sick",
    "confidence": 0.0-1.0,
    "box": {"x1": …, "y1": …, "x2": …, "y2": …},   # or None
    "indicators": {"posture": 0.86, …},            # optional
}
```

A YOLO-style implementation is already written in `_run_inference` and maps
class names onto the three statuses by keyword (`sick`/`unhealthy`/`dead`,
`risk`/`weak`, `healthy`/`normal`). If your labels differ, that mapping is the
line to change.

### 3. Restart

`load()` runs at construction. On restart:

- `is_placeholder` flips to `False`
- `model_version` becomes the weights filename
- `GET /health-analysis/status` reports the change
- **the amber banner disappears from the app on its own**

No app release needed.

## Aggregation

`assess()` turns the per-bird list into the flock-level numbers, so you do not
have to:

```
score  = (healthy + at_risk × 0.5) / total × 100
status = healthy if score ≥ 80, at_risk if ≥ 65, else sick
```

Those two thresholds are in `assess()`. They are a starting point, not a
clinical standard — tune them against real outcomes before anyone acts on the
output.

## Indicators

The five keys in `INDICATOR_KEYS` — `posture`, `plumage`, `activity`,
`comb_colour`, `crowding` — are what the app's signal bars render. Keep the
keys stable and the UI needs no changes; add a key and a new bar appears by
itself. Return `{}` and the signals section is simply not drawn.

## What the placeholder does, and why

With no weights it returns a deterministic assessment derived from a hash of
the frame's own pixels: the same image always gives the same answer. That makes
the whole stack testable — the socket, the database writes, the gauge, the
history — without the model existing, and without flaky random values breaking
tests.

Every placeholder response carries `is_placeholder: true`, a `note` saying so,
and `model_version: "placeholder-0.1"`, stored on each row. When the real model
lands you can tell its rows from the stand-in's with a `WHERE` clause.

## A caution

The health thresholds and the placeholder are not a veterinary instrument.
Before any of this informs a culling or treatment decision, it needs validating
against vet-confirmed outcomes on real flocks. The amber banner exists so no
one forgets that while the stand-in is running — keep an equivalent disclaimer
once the real model is in, until it has been validated.
