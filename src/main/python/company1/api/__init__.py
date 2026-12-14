from datetime import timezone


def iso(moment):
    """ISO 8601 UTC with microseconds, the way the camera writes timestamps."""
    if moment is None:
        return None
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
