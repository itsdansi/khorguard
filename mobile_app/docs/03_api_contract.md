# API contract

Base: `{server}/api/v1`. Set the server in the app under **Settings → Server**.

## What changed in the backend for this app

Three additions were needed; the existing endpoints were left in place.

| Added | Why |
|---|---|
| `POST /detection/analyze` | `POST /detection/image` returns an annotated **JPEG**. The app needs a yes/no, a count and a confidence — that is JSON. |
| `WS /segmentation/stream` | `POST /segmentation/video` is a batch upload returning a ZIP. Real-time needs a socket. |
| `/health-analysis/*` | New module for flock health, separate from `/health/` (liveness). |

Two bugs were fixed on the way: `core/lib/schemas.py` had a truncated import
(`from pydantic import BaseModel, ConfigDict, `) and `BoundingBox` did not
exist, so `ml/yolo_poultry/schemas.py` could not import.

---

## Detection

### `POST /detection/analyze`

`multipart/form-data`

| field | type | notes |
|---|---|---|
| `image` | file | required |
| `flock_id` | string | optional, files the result against a flock |
| `source` | string | `camera` \| `gallery` \| `stream` \| `upload` |
| `save` | bool | default `true`, writes a `detection_record` row |

```jsonc
{
  "id": "a3f1…",            // null when save=false
  "is_chicken": true,       // ← the yes/no the app shows
  "chicken_count": 12,
  "top_confidence": 0.91,
  "detections": [
    {
      "label": "chicken",
      "class_id": 0,
      "confidence": 0.91,
      "box": { "x1": 120.0, "y1": 80.0, "x2": 540.0, "y2": 470.0 },
      "is_chicken": true,
      "is_dead": false,
      "box_area_ratio": 0.182
    }
  ],
  "count": {
    "total": 14, "alive": 12, "dead": 0,
    "by_label": { "chicken": 14 },
    "image_width": 1280, "image_height": 720
  },
  "inference_ms": 148.2,
  "model": "yolov11s.pt"
}
```

Boxes are absolute pixels of the **source** image — scale by the displayed
width when drawing over a resized preview.

### `POST /detection/image`
Same upload, returns the annotated `image/jpeg`. The app fetches this lazily,
only when the user taps "Show detection boxes".

### `GET /detection/records?flock_id=&limit=`
Server-side history.

### `WS /detection/video`
Pre-existing socket: send JPEG bytes, receive annotated JPEG bytes. The app
does not use it — the live screen uses the segmentation socket instead.

---

## Segmentation

### `WS /segmentation/stream`

**Client → server**

| kind | payload |
|---|---|
| text | `{"type":"start","flock_id":"…"}` |
| binary | one JPEG frame |
| text | `{"type":"stop"}` |

**Server → client** — two messages per frame, **in this order**:

```jsonc
// 1. text
{
  "type": "frame",
  "frame": 128,
  "detection_count": 14,
  "detections": [
    { "class_id": 0, "class_name": "chicken", "confidence": 0.88,
      "box": { "x1": 10, "y1": 20, "x2": 110, "y2": 180 },
      "polygon": [[12,24],[18,30]] }
  ],
  "inference_ms": 62.4,
  "fps": 7.8
}
// 2. binary — the annotated JPEG for frame 128
```

On `stop` or disconnect the server writes a `segmentation_session` row and, if
the socket is still open, sends:

```jsonc
{ "type": "summary", "session_id": "…", "total_frames": 860,
  "total_detections": 12040, "avg_objects_per_frame": 14.0,
  "peak_objects": 19, "avg_fps": 7.8 }
```

### `POST /segmentation/video`
Whole-video upload. Returns a ZIP: `annotated.mp4` + `segmentation.json`.

### `GET /segmentation/sessions?limit=`

---

## Flock health

### `GET /health-analysis/status`

```jsonc
{ "is_placeholder": true,
  "model_version": "placeholder-0.1",
  "model_path": "models/khorguard_health.pt",
  "expected_classes": ["healthy", "at_risk", "sick"] }
```

The app shows the amber placeholder banner whenever `is_placeholder` is true.

### `POST /health-analysis/image`

`multipart/form-data`: `image`, plus optional `flock_id`, `bird_count`,
`source`, `save`.

```jsonc
{
  "id": "b7c2…",
  "status": "at_risk",          // healthy | at_risk | sick | unknown
  "score": 72.4,                // 0–100
  "confidence": 0.79,
  "birds_assessed": 18,
  "healthy_count": 13, "at_risk_count": 3, "sick_count": 2,
  "birds": [ { "status": "sick", "confidence": 0.81, "box": {…}, "indicators": {} } ],
  "indicators": { "posture": 0.86, "plumage": 0.79, "activity": 0.74,
                  "comb_colour": 0.90, "crowding": 0.68 },
  "model_version": "placeholder-0.1",
  "is_placeholder": true,
  "inference_ms": 31.0,
  "note": "Placeholder result. …"
}
```

### `WS /health-analysis/stream`

Client sends `{"type":"start","flock_id":"…","save_every":30}`, then JPEG
frames, then `{"type":"stop"}`.

Server replies **text only** — there is no annotated frame to send back:

```jsonc
{ "type": "ready", "is_placeholder": true, "model_version": "placeholder-0.1" }
{ "type": "health", "frame": 12, "id": null, …the assessment… }
{ "type": "summary", "frames": 240, "saved": 8, "ended_at": "…" }
```

Only every `save_every`-th frame is written to the database, so a ten-minute
stream does not leave 4,800 near-identical rows behind.

### `GET /health-analysis/records?flock_id=&limit=`

---

## Farm reference data

| Endpoint | Returns |
|---|---|
| `GET /farm/farms` | farms |
| `GET /farm/flocks?farm_id=` | flocks — drives the active-flock picker |
| `GET /farm/alerts?unread_only=&limit=` | alerts for the dashboard |

## Liveness

`GET /health/` → `{"status":"healthy","timestamp":"…"}`. Settings → Test uses it.

## Errors

```jsonc
{ "code": "unsupported_media_type", "detail": "Only image files are supported." }
```

`ApiClient` surfaces `detail` to the user; a `SocketException` becomes a
"cannot reach the server, check Settings" message rather than a raw stack.
