"""Simulated poultry barn seen through a CCTV camera.

Watch it live:   python -m simulation.main --birds 60
Save a video:    python -m simulation.main --birds 60 --seconds 30 --output simulation/output/farm.mp4

Saving also writes a CSV next to the video with the true counts for every frame.
"""

import argparse
import csv
import time
from pathlib import Path

import cv2

from simulation.farm import Farm
from simulation.render import Camera, H, W

FPS = 25


def record(farm: Farm, camera: Camera, seconds: float, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    video = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    if not video.isOpened():
        raise SystemExit(f"Cannot write video: {output}")
    truth = output.with_suffix(".csv")
    with truth.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["frame", "seconds", "total_birds", "visible_birds"])
        for number in range(round(seconds * FPS)):
            frame, boxes = camera.render(farm)
            video.write(frame)
            writer.writerow([number, f"{number / FPS:.2f}", farm.n, len(boxes)])
            farm.step(1 / FPS)
    video.release()
    print(f"Saved {output} and {truth}")


def watch(farm: Farm, camera: Camera) -> None:
    title = "KhorGuard farm simulation"
    show_boxes = False
    print("Keys: b = show boxes, q or Esc = quit")
    while True:
        started = time.perf_counter()
        frame, boxes = camera.render(farm)
        if show_boxes:
            for x1, y1, x2, y2 in boxes.values():
                cv2.rectangle(frame, (x1, y1), (x2, y2), (80, 230, 80), 1)
        text = f"Total {farm.n}   Visible {len(boxes)}"
        for color, thickness in (((0, 0, 0), 4), ((80, 230, 80), 2)):
            cv2.putText(frame, text, (20, H - 24), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, thickness)
        cv2.imshow(title, frame)
        farm.step(1 / FPS)
        spare = 1 / FPS - (time.perf_counter() - started)
        key = cv2.waitKey(max(1, int(spare * 1000))) & 0xFF
        if key in (ord("q"), 27) or cv2.getWindowProperty(title, cv2.WND_PROP_VISIBLE) < 1:
            break
        if key == ord("b"):
            show_boxes = not show_boxes
    cv2.destroyAllWindows()


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--birds", type=int, default=60, help="flock size (default: 60)")
    parser.add_argument("--seed", type=int, default=0, help="same seed, same movement")
    parser.add_argument("--output", type=Path, help="save an .mp4 here instead of opening a window")
    parser.add_argument("--seconds", type=float, default=30, help="video length (default: 30)")
    args = parser.parse_args()
    if args.birds < 1 or args.seconds <= 0:
        parser.error("--birds and --seconds must be positive")
    if args.output and args.output.suffix.lower() != ".mp4":
        parser.error("--output must end in .mp4")

    farm, camera = Farm(args.birds, args.seed), Camera(args.seed)
    if args.output:
        record(farm, camera, args.seconds, args.output)
    else:
        watch(farm, camera)


if __name__ == "__main__":
    main()
