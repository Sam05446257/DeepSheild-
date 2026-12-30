from datetime import datetime
from pathlib import Path
from typing import Any

import exifread
from PIL import Image, UnidentifiedImageError


def _safe_exif_value(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def extract_image_metadata(path: Path) -> dict:
    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            width, height = image.size
            detected_format = (image.format or "").upper()
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("The uploaded file is not a valid readable image.") from exc

    exif: dict[str, str] = {}
    gps: dict[str, str] = {}
    with path.open("rb") as stream:
        tags = exifread.process_file(stream, details=False)

    for tag_name, value in tags.items():
        text = _safe_exif_value(value)
        if tag_name.startswith("GPS"):
            gps[tag_name] = text
        else:
            exif[tag_name] = text

    def find(*keys: str) -> str | None:
        for key in keys:
            if exif.get(key):
                return exif[key]
        return None

    timestamp = find("EXIF DateTimeOriginal", "EXIF DateTimeDigitized", "Image DateTime")
    return {
        "file": {
            "name": path.name,
            "type": detected_format,
            "size_bytes": path.stat().st_size,
            "dimensions": {"width": width, "height": height},
        },
        "metadata": {
            "camera_make": find("Image Make"),
            "camera_model": find("Image Model"),
            "timestamp": timestamp,
            "software": find("Image Software"),
            "orientation": find("Image Orientation"),
            "gps": gps,
            "exif_count": len(exif),
            "available": bool(exif),
        },
        "exif": exif,
    }
