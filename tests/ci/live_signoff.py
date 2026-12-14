"""Validate optional live-camera measurements for the current commit."""

import json
import math
from pathlib import Path


def status(path: Path, commit: str):
    if not path.exists():
        return "pending live-camera verification", {}
    try:
        data = json.loads(path.read_text())
        runs = data["runs"]
        if data["commit"] != commit:
            raise ValueError("sign-off commit differs from this pipeline")
        if data["camera_id"] != 1 or len(runs) < 3:
            raise ValueError("need at least three runs from camera 1")
        limits = {"notification_s": 1, "clip_s": 2, "alignment_error_s": 1}
        measurements = {key: [float(run[key]) for run in runs] for key in limits}
        if any(
            not math.isfinite(value) or value < 0 or value > limits[key]
            for key, values in measurements.items()
            for value in values
        ):
            raise ValueError("one or more live measurements exceeded its limit")
        maxima = {key: max(values) for key, values in measurements.items()}
        return "passed", maxima
    except (OSError, ValueError, KeyError, TypeError) as error:
        return f"failed: {error}", {}
