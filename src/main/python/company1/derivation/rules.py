"""Dispatch completed Human tracks only to Wrong way (#640, ADR 0016).

Forbidden zone and manual Long dwell consume frames in frame_rules.
"""

from company1.derivation import configured_wrong_way


def evaluate_track(record, store):
    """Evaluate Wrong way with the configuration saved at track receipt."""
    if (
        record["record_type"] != "track_completed"
        or record["payload"]["class_type"] != "Human"
    ):
        return []
    configuration = store.get(record["camera_id"], "wrong_direction")
    if (
        configuration is None
        or not configuration["source_cells"]
        or not configuration["destination_cells"]
    ):
        return []
    return configured_wrong_way.detect_configured_wrong_way(record, configuration)
