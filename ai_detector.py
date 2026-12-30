from functools import lru_cache
from typing import Any

from PIL import Image

from .config import settings


@lru_cache(maxsize=2)
def _load_classifier(model_id: str):
    try:
        from transformers import pipeline
        import torch
    except ImportError as exc:
        raise RuntimeError(
            "AI model dependencies are not installed."
        ) from exc

    device = 0 if torch.cuda.is_available() else -1
    return pipeline(
        "image-classification",
        model=model_id,
        device=device,
    )


def analyze_ai_generated(path) -> dict[str, Any]:
    model_id = settings.ai_image_model_id.strip()
    if not model_id:
        return {
            "status": "Unavailable",
            "classification": "Inconclusive",
            "confidence": None,
            "model": None,
            "message": "AI model not configured. Set AI_IMAGE_MODEL_ID in the backend environment.",
        }

    try:
        classifier = _load_classifier(model_id)
        with Image.open(path) as image:
            rgb_image = image.convert("RGB")
            predictions = classifier(rgb_image)
    except Exception as exc:
        return {
            "status": "Unavailable",
            "classification": "Inconclusive",
            "confidence": None,
            "model": model_id,
            "message": f"The configured model could not be loaded: {type(exc).__name__}.",
        }

    normalized = []
    for prediction in predictions:
        label = str(prediction.get("label", "")).lower()
        score = float(prediction.get("score", 0.0))
        normalized.append({"label": prediction.get("label", ""), "score": round(score, 4)})

    ai_terms = ("ai", "fake", "synthetic", "generated")
    ai_prediction = max(
        (item for item in normalized if any(term in item["label"].lower() for term in ai_terms)),
        key=lambda item: item["score"],
        default=None,
    )

    if ai_prediction is None:
        top = max(normalized, key=lambda item: item["score"], default=None)
        return {
            "status": "Model result",
            "classification": "Inconclusive",
            "confidence": round(top["score"], 4) if top else None,
            "model": model_id,
            "predictions": normalized,
            "message": "The model output does not expose a verified AI-generated label.",
        }

    confidence = ai_prediction["score"]
    threshold = settings.ai_confidence_threshold
    if confidence >= threshold:
        classification = "Likely AI-Generated"
    else:
        classification = "No Strong AI Indicators Detected"

    return {
        "status": "Model result",
        "classification": classification,
        "confidence": round(confidence, 4),
        "model": model_id,
        "predictions": normalized,
        "threshold": threshold,
        "message": "Model output is an analytical indicator, not proof of authenticity or provenance.",
    }
