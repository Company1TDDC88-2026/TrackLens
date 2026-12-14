"""Map completed track positions to cells in a configured image grid."""

from company1.derivation.geometry import centre


def map_track_positions(record, grid_resolution):
    """Return zero-based cells and unchanged times in the original path order."""
    rows = grid_resolution["rows"]
    columns = grid_resolution["columns"]
    mapped = []
    for position in record["payload"]["path"]:
        x, y = centre(position["box"])
        mapped.append(
            {
                "row": min(int(y * rows), rows - 1),
                "column": min(int(x * columns), columns - 1),
                "t": position["t"],
            }
        )
    return mapped
