# Design

This directory holds the data models, the contracts for the data that the parts of the system exchange.

- [00-index.md](00-index.md): title, owner, status and version of the document.
- [01-data-model.md](01-data-model.md): events, the event store, clips, configuration and the Query API response.
- [02-data-model-statistics.md](02-data-model-statistics.md): the `track_completed` record, the grid rule and the statistical detector.

The architecture that uses them is described in [../architecture/](../architecture/).
