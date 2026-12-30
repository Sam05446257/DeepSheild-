import base64
import io
import math

import numpy as np
from PIL import Image, ImageEnhance


def _jpeg_recompress(image: Image.Image, quality: int = 90) -> Image.Image:
    buffer = io.BytesIO()
    rgb = image.convert("RGB")
    rgb.save(buffer, format="JPEG", quality=quality)
    buffer.seek(0)
    return Image.open(buffer).convert("RGB")


def analyze_manipulation(path) -> dict:
    with Image.open(path) as source:
        rgb = source.convert("RGB")

    try:
        recompressed = _jpeg_recompress(rgb)
        difference = np.asarray(rgb, dtype=np.float32) - np.asarray(recompressed, dtype=np.float32)
    except Exception:
        difference = np.zeros((*rgb.size[::-1], 3), dtype=np.float32)

    magnitude = np.sqrt(np.sum(difference * difference, axis=2))
    magnitude *= 255.0 / max(float(magnitude.max()), 1.0)
    heat = np.clip(magnitude * 2.2, 0, 255).astype(np.uint8)

    heat_rgb = np.zeros((heat.shape[0], heat.shape[1], 3), dtype=np.uint8)
    heat_rgb[..., 0] = heat
    heat_rgb[..., 1] = np.clip(heat * 0.55, 0, 255).astype(np.uint8)
    heat_rgb[..., 2] = np.clip(heat * 0.85, 0, 255).astype(np.uint8)
    heat_image = Image.fromarray(heat_rgb, "RGB")
    heat_image = heat_image.resize(rgb.size)

    buffer = io.BytesIO()
    heat_image.save(buffer, format="PNG")
    heatmap = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")

    block = 32
    region_count = 0
    height, width = heat.shape
    score_values = []
    for y in range(0, height, block):
        for x in range(0, width, block):
            patch = heat[y:min(y + block, height), x:min(x + block, width)]
            if patch.size:
                score_values.append(float(patch.mean()))

    if score_values:
        mean = sum(score_values) / len(score_values)
        variance = sum((value - mean) ** 2 for value in score_values) / len(score_values)
        deviation = math.sqrt(variance)
        threshold = mean + (1.5 * deviation)
        region_count = sum(1 for value in score_values if value > threshold)
        intensity = min(round(max(score_values) / 255.0, 4), 1.0)
    else:
        intensity = 0.0

    if region_count >= 3:
        indicator = "Multiple localized compression differences"
    elif region_count > 0:
        indicator = "Localized compression differences"
    else:
        indicator = "No strong localized compression pattern"

    return {
        "method": "Error Level Analysis approximation",
        "heatmap": heatmap,
        "indicator": indicator,
        "localized_region_count": region_count,
        "max_relative_intensity": intensity,
        "limitation": (
            "ELA and localized compression differences are indicators, not definitive "
            "proof of editing or manipulation."
        ),
    }
