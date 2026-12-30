import base64
import io

import numpy as np
from PIL import Image


def compare_images(first_path, second_path) -> dict:
    with Image.open(first_path) as first, Image.open(second_path) as second:
        first_rgb = first.convert("RGB")
        second_rgb = second.convert("RGB")
        first_size = first_rgb.size
        second_size = second_rgb.size

    size = (320, 320)
    first_resized = np.asarray(first_rgb.resize(size).convert("RGB"), dtype=np.float32)
    second_resized = np.asarray(second_rgb.resize(size).convert("RGB"), dtype=np.float32)

    absolute_difference = np.abs(first_resized - second_resized)
    mean_difference = float(absolute_difference.mean())
    similarity = max(0.0, 1.0 - (mean_difference / 255.0))

    heat = np.clip(absolute_difference.mean(axis=2) * 3.0, 0, 255).astype(np.uint8)
    heat_rgb = np.zeros((size[1], size[0], 3), dtype=np.uint8)
    heat_rgb[..., 0] = heat
    heat_rgb[..., 1] = np.clip(heat * 0.42, 0, 255).astype(np.uint8)
    heat_rgb[..., 2] = np.clip(heat * 0.18, 0, 255).astype(np.uint8)
    heat_image = Image.fromarray(heat_rgb, "RGB")

    buffer = io.BytesIO()
    heat_image.save(buffer, format="PNG")
    diff_preview = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")

    if similarity >= 0.95:
        summary = "Very strong visual similarity; common origin is not established."
    elif similarity >= 0.80:
        summary = "Substantial visual similarity; differences may indicate edits or separate encodings."
    elif similarity >= 0.50:
        summary = "Moderate visual similarity; a shared subject or source may require further review."
    else:
        summary = "Limited visual similarity across the compared images."

    return {
        "similarity": round(similarity, 4),
        "mean_pixel_difference": round(mean_difference, 4),
        "difference_preview": diff_preview,
        "first_dimensions": {"width": first_size[0], "height": first_size[1]},
        "second_dimensions": {"width": second_size[0], "height": second_size[1]},
        "summary": summary,
        "limitation": (
            "Visual similarity is not proof of common origin, editing, or manipulation."
        ),
    }
