# Architecture

## Layers

```
features/            screens + ChangeNotifier controllers
      │
      ▼
data/repositories/   decides: network, cache, or both
      │
      ├──────────────┬─────────────────────┐
      ▼              ▼                     ▼
data/remote/     data/remote/sockets/   data/local/
  REST clients     WebSocket clients      SQLite
      │              │                     │
      ▼              ▼                     ▼
   FastAPI        FastAPI WS          device storage
```

One rule runs through all of it: **the repository writes to the local database
before it returns.** A screen never reaches the network directly, and a screen
never reaches SQLite directly either.

## Why ChangeNotifier and not Riverpod/Bloc

Four screens, each with one controller and no shared mutable state between
them. `ChangeNotifier` + `provider` covers that with no code generation and no
new vocabulary. If the app grows a cross-screen cache or offline sync queue,
that is the point to reconsider — not before.

## The streaming design

Both streaming screens share `FrameSocket` (`data/remote/sockets/frame_socket.dart`).
It handles connection state, the `start`/`stop` handshake and — the part that
matters — **backpressure**:

- frames are capped at `AppConfig.streamTargetFps` (8)
- a new frame is dropped while the previous one is still unanswered

Without the second rule, a slow server turns into an unbounded queue of stale
frames, the UI drifts seconds behind reality, and memory climbs until the app
is killed. With it, a slow server simply produces a slower stream.

Subclasses differ only in how they read replies:

| | replies with | releases the next frame from |
|---|---|---|
| `SegmentationSocket` | JSON **then** annotated JPEG | `handleBinary` |
| `HealthSocket` | JSON only | `handleText` (`markReplyReceived()`) |

`SegmentationSocket` holds the JSON until its image arrives and emits the pair
as one `SegmentationFrame`, so the stats bar can never show numbers from one
frame over the picture from another.

## Camera frames

`core/utils/frame_grabber.dart` uses `takePicture()` on a timer rather than
`startImageStream`.

The image stream gives YUV420 on Android and BGRA on iOS. Converting either to
JPEG in Dart costs more than it saves at 8 fps, and the two paths differ per
platform — a lot of surface for bugs, for frames the server cannot consume any
faster anyway. `takePicture` at `ResolutionPreset.medium` returns a real JPEG
on both platforms with no conversion.

If the pipeline ever needs 20+ fps, the fix is a native plugin doing the YUV
conversion, and only `FrameGrabber` changes.

## File map

```
lib/
├── main.dart                 loads config, seeds the local DB, runs the app
├── app.dart                  MaterialApp + theme
├── core/
│   ├── config/               AppConfig (base URL, active flock), ApiEndpoints
│   ├── theme/                AppColors, AppTheme
│   ├── utils/                FrameGrabber, Fmt
│   └── widgets/              GradientButton, ShieldMark, StatusPill, StatTile…
├── data/
│   ├── models/               DetectionResult, SegmentationFrame, HealthRecord…
│   ├── local/                DatabaseHelper, LocalStore, SeedData
│   ├── remote/               ApiClient + one client per feature
│   │   └── sockets/          FrameSocket, SegmentationSocket, HealthSocket
│   └── repositories/         the four repositories + Services locator
└── features/
    ├── home/                 shell + dashboard
    ├── detection/            controller, screen, result card
    ├── segmentation/         controller, screen, live stats bar
    ├── health/               controller, screen, gauge
    ├── history/              three-tab list
    └── settings/             server, flock, local data
```

`Services.instance` (in `repositories.dart`) wires the clients together. It is a
plain singleton rather than a DI container because there are four dependencies
and they never change at runtime.
