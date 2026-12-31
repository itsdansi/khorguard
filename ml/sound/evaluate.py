"""Score the sound model at several cut-offs.

Run:  uv run python -m ml.sound.evaluate              (validation: choose the cut-off)
      uv run python -m ml.sound.evaluate --split test (final score: run once, at the end)

Columns:
  re-record    share of Healthy and Sick clips without a confident Healthy or Sick result
  missed sick  share of Sick clips confidently called Healthy
  false sick   share of Healthy clips confidently called Sick
  sick right   share of confident Sick results that are correct

Saves reports/sound_eval_<split>.json, including recall per recorder.
"""

import argparse

import torch

from ml.droppings.metrics import save_evaluation, scores
from ml.fusion import SND_CUT
from ml.sound.data import CLASSES, ROOT, load_split
from ml.sound.predict import MODEL_PATH, SoundClassifier
from ml.sound.train import recall_per_recorder

HEALTHY, SICK, NO_CALL = range(3)  # the order of CLASSES


def rates(probabilities: torch.Tensor, y: torch.Tensor, cut: float) -> dict[str, float]:
    confidence, top = probabilities.max(1)
    says_sick = (confidence >= cut) & (top == SICK)
    says_healthy = (confidence >= cut) & (top == HEALTHY)

    def share(hits: torch.Tensor, group: torch.Tensor) -> float:
        return hits[group].float().mean().item()  # nan when the group is empty

    return {
        "re_record": share(~(says_sick | says_healthy), y != NO_CALL),
        "missed_sick": share(says_healthy, y == SICK),
        "false_sick": share(says_sick, y == HEALTHY),
        "sick_right": share(y == SICK, says_sick),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--split", choices=["val", "test"], default="val")
    args = parser.parse_args()

    audio, y, recorders = load_split(args.split)
    probabilities = SoundClassifier().predict_batch(audio)
    predicted = probabilities.argmax(1)
    result = scores(predicted, y, CLASSES)
    result["recall_per_recorder"] = recall_per_recorder(predicted, y, recorders)
    print(f"{args.split}: {len(y)} clips, macro-F1 {result['macro_f1']:.3f}")
    for name, recall in result["recall"].items():
        print(f"  recall {name:8} {recall:.3f}")

    # Off validation, report only the cut-off already chosen.
    cuts = [0.5, 0.6, 0.7, 0.8, 0.9] if args.split == "val" else [SND_CUT]
    print("\ncut-off  re-record  missed sick  false sick  sick right")
    rules = {}
    for cut in cuts:
        r = rules[str(cut)] = rates(probabilities, y, cut)
        print(
            f"{cut:7.2f}  {r['re_record']:9.1%}  {r['missed_sick']:11.1%}  "
            f"{r['false_sick']:10.1%}  {r['sick_right']:10.1%}"
        )
    path = ROOT / "reports" / f"sound_eval_{args.split}.json"
    save_evaluation(path, MODEL_PATH, args.split, result, rules)


if __name__ == "__main__":
    main()
