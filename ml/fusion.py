"""Rules that turn the model outputs into one action. See section 5 of the project report."""

# Chosen on the validation split: python -m ml.droppings.evaluate and python -m ml.sound.evaluate
IMG_CUT = 0.70
ILL_CUT = 0.70
SND_CUT = 0.70


def fuse(
    img_probs: dict[str, float],
    snd_probs: dict[str, float] | None = None,
    img_cut: float = IMG_CUT,
    ill_cut: float = ILL_CUT,
    snd_cut: float = SND_CUT,
) -> tuple[str, str]:
    """Combine photo and optional sound probabilities into (level, message)."""
    # Sound: keep it only if it is a confident Healthy or Sick.
    sound = "Unclear"
    if snd_probs:
        label = max(snd_probs, key=snd_probs.get)
        if label != "No call" and snd_probs[label] >= snd_cut:
            sound = label

    # Photo: named disease, unclear disease, healthy, or retake.
    top = max(img_probs, key=img_probs.get)
    p_disease = 1 - img_probs["Healthy"]
    if top != "Healthy" and img_probs[top] >= img_cut:
        finding, advice = f"Possible {top}", "Confirm with a lab test."
    elif p_disease >= ill_cut:
        finding, advice = "Possible disease, type unclear", "Call a vet."
    elif img_probs["Healthy"] >= img_cut:
        finding, advice = None, "No warning signs found. Keep monitoring."
    else:
        message = "Photo unclear: please retake it."
        if sound == "Sick":
            message += " Birds sound sick: check the flock."
        return "RETAKE", message

    # Combine.
    if finding and sound == "Sick":
        return "HIGH ALERT", f"{finding}, and birds sound sick. Isolate them and call a vet."
    if finding:
        level, message = "ALERT", f"{finding}. {advice}"
    elif sound == "Sick":
        return "WARNING", "Possible respiratory problem. Check the flock."
    else:
        level, message = "OK", advice
    if sound == "Unclear":
        message += " Based on the photo only."
        if snd_probs:
            message += " Please re-record the sound."
    return level, message
