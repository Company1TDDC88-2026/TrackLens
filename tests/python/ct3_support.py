"""Shared helpers for the CT3 statistics tests. Imported as
tests.python.ct3_support, like ct1_support.

The direction tests use small detector config files that hold only k, alpha,
d_min and n_min. load_detector_config was removed in #525, so
detector_settings gives the statistics settings of camera 1's saved file with
those four values, the same merge as save_settings in test_ct3_run.py. They
are read with statistics_settings, the reader the commands use, so they are
normalized and checked as saved settings are (#198).
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMERA_1 = ROOT / "tests/data/samples_data/ct3/config/statistics/1.json"
DIRECTION_KEYS = ("k", "alpha", "d_min", "n_min")


def detector_settings(direction):
    """StatisticsSettings with the k, alpha, d_min and n_min of a detector
    config file, or of a dict holding them."""
    from company1.statistics.settings import statistics_settings

    if not isinstance(direction, dict):
        direction = json.loads(Path(direction).read_text())
    values = json.loads(CAMERA_1.read_text())
    return statistics_settings(values | {key: direction[key] for key in DIRECTION_KEYS})
