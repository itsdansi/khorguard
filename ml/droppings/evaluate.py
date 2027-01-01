"""Score the photo flow (model + rules) at several cut-offs.

Run:  uv run python -m ml.droppings.evaluate              (validation: choose the cut-off)
      uv run python -m ml.droppings.evaluate --split test (final score: run once, at the end)

The same value is used for img_cut and ill_cut. Columns:
  retake        share of photos the app asks to retake
  missed sick   share of diseased photos answered OK (the most serious error)
  false alarm   share of healthy photos answered ALERT
  right class   accuracy of the top class among photos that were not sent back

Saves reports/droppings_eval_<split>.json.
"""

import argparse

from ml.droppings.data import CLASSES, ROOT, load_split
from ml.droppings.metrics import save_evaluation, scores
from ml.droppings.predict import MODEL_PATH, DroppingsClassifier
from ml.fusion import IMG_CUT, fuse


def rates(probabilities: list[list[float]], labels: list[str], cut: float) -> dict[str, float]:
    """Run the rules on every photo and summarise the outcomes."""
    rows = []
    for values, label in zip(probabilities, labels, strict=True):
        probs = dict(zip(CLASSES, values, strict=True))
        level, _ = fuse(probs, img_cut=cut, ill_cut=cut)
        rows.append((level, max(probs, key=probs.get), label))

    def share(hits: list[bool]) -> float:
        return sum(hits) / len(hits) if hits else float("nan")

    return {
        "retake": share([level == "RETAKE" for level, _, _ in rows]),
        "missed_sick": share([level == "OK" for level, _, y in rows if y != "Healthy"]),
        "false_alarm": share([level == "ALERT" for level, _, y in rows if y == "Healthy"]),
        "right_class": share([top == y for level, top, y in rows if level != "RETAKE"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--split", choices=["val", "test", "external"], default="val")
    args = parser.parse_args()

    images, y = load_split(args.split)
    probabilities = DroppingsClassifier().predict_batch(images)
    result = scores(probabilities.argmax(1), y, CLASSES)
    print(f"{args.split}: {len(y)} photos, macro-F1 {result['macro_f1']:.3f}")
    for name, recall in result["recall"].items():
        print(f"  recall {name:12} {recall:.3f}")

    # Off validation, report only the cut-off already chosen.
    cuts = [0.5, 0.6, 0.7, 0.8, 0.9] if args.split == "val" else [IMG_CUT]
    labels = [CLASSES[i] for i in y.tolist()]
    print("\ncut-off  retake  missed sick  false alarm  right class")
    rules = {}
    for cut in cuts:
        r = rules[str(cut)] = rates(probabilities.tolist(), labels, cut)
        print(
            f"{cut:7.2f}  {r['retake']:6.1%}  {r['missed_sick']:11.1%}  "
            f"{r['false_alarm']:11.1%}  {r['right_class']:11.1%}"
        )
    path = ROOT / "reports" / f"droppings_eval_{args.split}.json"
    save_evaluation(path, MODEL_PATH, args.split, result, rules)


if __name__ == "__main__":
    main()
