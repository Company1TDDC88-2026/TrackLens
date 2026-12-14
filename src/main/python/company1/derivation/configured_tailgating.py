"""Whether a saved tailgating configuration is configured (FR-285). The
passages and events are decided on frames, in
company1.derivation.frame_detectors.tailgating (#1239)."""

PASSAGE_KEYS = ("source_cells", "destination_cells", "min_delta", "max_delta")


def configured(configuration):
    """Whether a saved tailgating configuration has A, B, min_delta and
    max_delta. One saved before they existed is unconfigured (FR-285)."""
    return configuration is not None and all(
        key in configuration for key in PASSAGE_KEYS
    )
