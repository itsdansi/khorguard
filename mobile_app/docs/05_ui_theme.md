# UI and theme

## Where the colours come from

The palette is read straight off the Khor Guard shield mark: a circuit-traced
shield running deep blue at the base, through cyan, into mint at the top right.

| Token | Hex | Used for |
|---|---|---|
| `brandDeep` | `#1340C4` | gradient start |
| `brandBlue` | `#1E6FE8` | gradient, secondary accents |
| `brandCyan` | `#00B8E6` | primary interactive colour, selected states |
| `brandMint` | `#12E09A` | gradient end, positive numbers |

`brandGradient` is the full bottom-left → top-right sweep, matching the logo's
direction. It appears on primary buttons and the shield loader only — a
gradient on every surface stops reading as a brand and starts reading as noise.

### Surfaces

`background #060E1C` · `surface #0D1A2E` · `card #122339` ·
`cardElevated #17304C` · `border #1E3450`

Dark by default, and not just for looks: the app is used in dim sheds and at
dawn, and a white screen at 5 a.m. is genuinely unpleasant.

### Status

| State | Hex |
|---|---|
| healthy | `#12E09A` |
| at risk | `#FFB020` |
| sick | `#FF4D6A` |
| info | `#00B8E6` |

`AppColors.forStatus()` and `forSeverity()` map API strings to these, so no
screen hard-codes a status colour.

## Components — `core/widgets/brand_widgets.dart`

| Widget | Notes |
|---|---|
| `GradientButton` | primary action; handles its own busy spinner |
| `ShieldMark` | the logo, drawn in code. `spinning: true` rotates the circuit nodes — this is the app's loading indicator |
| `StatusPill` | small capsule; `filled` for the LIVE badge |
| `StatTile` | labelled number for the dashboards |
| `SectionHeader` | uppercase label, optional trailing action |
| `EmptyState` | icon + title + message + optional action |
| `PlaceholderBanner` | amber warning shown while the health model is a stand-in |

`ShieldMark` is a `CustomPainter` rather than an asset so it scales to any size
without a sprite set and animates for free. Drop `assets/images/logo.png` in if
you want the real mark on a splash screen.

## Layout conventions

- 16 px screen gutter, 10 px between grid cells
- `AppTheme.radius` 16 for cards, `radiusSmall` 10 for buttons and inputs
- every card: 1 px `border` stroke, no elevation — shadows disappear on dark
  backgrounds anyway
- numbers use `FontWeight.w800` with negative letter spacing; labels use
  `labelSmall`, uppercase, `letterSpacing: 0.6`

## Screen patterns

**Detect** — 4:3 preview with the spinning shield overlaid while analysing, then
a verdict card whose border takes the verdict's colour. "Yes" and "No" are set
at 26 px: readable at arm's length, one-handed, in a shed.

**Live** — the same 4:3 frame, border turning mint while streaming, a `LIVE`
pill top-left, and a four-cell stats strip beneath. Annotated frames replace
the camera preview as soon as they arrive, with `gaplessPlayback: true` so the
swap does not flicker.

**Health** — an arc gauge for the 0–100 score, four counts, then one bar per
signal (posture, plumage, activity, comb colour, crowding). Bars colour
themselves by threshold: ≥0.80 healthy, ≥0.65 at risk, below that sick.

## If you want a light theme

`AppTheme.dark` is the only theme defined. A light one means a second
`ColorScheme` and swapping the four surface constants; the brand and status
colours all hold up on white as they are.
