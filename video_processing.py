import base64
import math
from pathlib import Path

import cv2
import numpy as np

from .ai_detector import analyze_ai_generated
from .manipulation import analyze_manipulation


def _encode_jpeg(frame) -> str:
    success, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 82])
    if not success:
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(encoded.tobytes()).decode("ascii")


def analyze_video(path: Path, max_frames: int = 16) -> dict:
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise ValueError("The uploaded file is not a readable supported video.")

    fps = float(capture.get(cv2.CAP_PROP_FPS) or 0)
    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    duration = frame_count / fps if fps > 0 else 0

    interval_seconds = 2.0
    interval_frames = max(int(fps * interval_seconds), 1) if fps > 0 else 60
    candidate_indexes = []
    index = 0
    while index < frame_count:
        candidate_indexes.append(index)
        index += interval_frames
    if frame_count > 0 and (not candidate_indexes or candidate_indexes[-1] != frame_count - 1):
        candidate_indexes.append(frame_count - 1)

    if len(candidate_indexes) > max_frames:
        candidate_indexes = [
            candidate_indexes[int(round(i * (len(candidate_indexes) - 1) / (max_frames - 1)))]
            for i in range(max_frames)
        ]

    frames = []
    frame_dir = path.parent / f"{path.stem}_frames"
    frame_dir.mkdir(parents=True, exist_ok=True)

    try:
        for position, frame_index in enumerate(candidate_indexes):
            capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
            success, frame = capture.read()
            if not success:
                continue

            frame_path = frame_dir / f"frame_{position:03d}.jpg"
            cv2.imwrite(str(frame_path), frame)
            timestamp = frame_index / fps if fps > 0 else 0

            ai_result = analyze_ai_generated(frame_path)
            manipulation = analyze_manipulation(frame_path)
            suspicious = (
                ai_result.get("classification") == "Likely AI-Generated"
                or manipulation.get("localized_region_count", 0) >= 3
            )

            frames.append({
                "frame_index": frame_index,
                "timestamp_seconds": round(timestamp, 2),
                "preview": _encode_jpeg(frame),
                "classification": ai_result.get("classification", "Inconclusive"),
                "ai_indicator": ai_result,
                "manipulation_indicator": manipulation,
                "suspicious": suspicious,
            })
    finally:
        capture.release()
        for frame_file in frame_dir.glob("*.jpg"):
            frame_file.unlink(missing_ok=True)
        frame_dir.rmdir()

    suspicious_count = sum(1 for frame in frames if frame["suspicious"])
    return {
        "duration_seconds": round(duration, 2),
        "fps": round(fps, 2),
        "dimensions": {"width": width, "height": height},
        "extracted_frame_count": len(frames),
        "suspicious_frame_count": suspicious_count,
        "frames": frames,
        "summary": (
            f"{len(frames)} sampled frame(s) analyzed; "
            f"{suspicious_count} met a local AI or manipulation indicator."
        ),
        "limitations": (
            "Frame-level findings are indicators only. They do not prove that an entire "
            "video is authentic or manipulated."
        ),
    }
