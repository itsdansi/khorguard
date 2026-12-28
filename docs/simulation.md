# Farm simulation

A simulated poultry barn, seen through a wall-mounted CCTV camera, with chickens that move on their own. The exact number of birds is always known, so it can be used to test chicken counting without a real farm camera.

## Run it

Run these from the project root, after `uv sync`.

Watch it live:

```bash
uv run python -m simulation.main --birds 60
```

Press `b` to show or hide the boxes around visible birds, and `q` or `Esc` to quit.

Save a video:

```bash
uv run python -m simulation.main --birds 60 --seconds 30 --output simulation/output/farm.mp4
```

| Option | Default | Meaning |
|---|---|---|
| `--birds` | 60 | Number of chickens in the barn |
| `--seed` | 0 | The same seed and flock size give the same movement |
| `--output` | none | Save an `.mp4` here instead of opening a window |
| `--seconds` | 30 | Length of the saved video |

Videos are 1280×720 at 25 frames per second. Git ignores `simulation/output/`.

## True counts

Each saved video gets a CSV with the same name, with one row per frame:

| Column | Meaning |
|---|---|
| `frame` | Frame number, starting at 0 |
| `seconds` | Time in the video |
| `total_birds` | Every bird in the barn |
| `visible_birds` | Birds with at least 25% of their body showing |

**Compare a counter with `visible_birds`.** Some birds are hidden behind others or stand in the blind spot under the camera, so no counter could find them from this view. In a 30-second run with 60 birds, 51 to 57 were visible.

To score a counter, take the difference between its count and `visible_birds` in each frame, ignoring the sign, and average over all frames. This is the mean absolute error (MAE).

The 25% limit is `MIN_VISIBLE` in `simulation/render.py`.

## How it works

| File | Role |
|---|---|
| `simulation/farm.py` | Barn layout and chicken movement |
| `simulation/render.py` | Draws the camera view and finds which birds are visible |
| `simulation/main.py` | Commands, live window, video and CSV saving |

**Barn.** The floor is 8 m × 14 m, with six feeders and four drinkers. Change the layout at the top of `farm.py`.

**Movement.** Each bird picks an activity: stand, peck, eat, drink or rest. It often walks somewhere first, and always walks to a nearby feeder or drinker to eat or drink. Birds push apart when they get too close, and are pushed away from the equipment.

**Camera.** It is 3.4 m high and tilted 31° down. Distant birds are drawn first and nearer ones over them, so birds overlap as they would in real footage. The program records which bird owns each pixel, which gives the visible count and the boxes.

## Limits

- **It does not prove real-world accuracy.** The birds look like clean 3D cartoons. Use the simulation to test video handling and counting code, and measure accuracy on labelled footage from a real farm.
- **Behaviour is approximate.** Activity times and probabilities were chosen to look natural, not measured from real flocks.
- **One fixed scene.** There is one camera and one daytime lighting setup, with no night view, dust or people.
- **Large flocks play slowly in the live window.** On the development Mac, 60 birds ran at about 29 frames per second. Saved videos always play at normal speed.

## Status

The chicken detector is not connected to the simulation yet, so there are no counting results to report.
