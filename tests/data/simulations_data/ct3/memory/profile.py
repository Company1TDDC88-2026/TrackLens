"""Component profile for #1244; not a full runtime or container acceptance.

Run with the project's Python, passing an output directory outside source.
Each history size runs in a fresh process. Only synthetic sizes, allocation
counts and timings are recorded, never input payloads or credentials.
"""

import argparse
import contextlib
import gc
import hashlib
import io
import json
import resource
import subprocess
import sys
import tempfile
import tracemalloc
from datetime import datetime
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

from generate import ROOT, SPEC, write_events, write_records

from company1.derivation.high_speed import HighSpeedEpisodes
from company1.ingestion.records import read_records
from company1.statistics.learning import rebuild
from company1.statistics.run import EventFile
from company1.statistics.settings import load_statistics_settings


def retained_metadata(count, root):
    """Three active files plus restored High speed suppression; no payload cache."""
    kinds = {
        "wrong_direction": "event_order",
        "long_dwell": "dwell_event_order",
        "high_speed": "high_speed_event_order",
    }
    counts = {}
    archived = {str(n): {} for n in (1, 2)}
    start = 0
    for index, kind in enumerate(kinds):
        size = count // len(kinds) + (index < count % len(kinds))
        write_events(
            root / f"{kind}.statistical.jsonl",
            size,
            start=start,
            event_type=kind,
        )
        counts[kind] = size
        for offset in range(size):
            identity = start + offset
            archived[str(identity % 2 + 1)].setdefault(kinds[kind], {})[
                f"{identity:016x}"
            ] = offset
        start += size
    for camera in archived:
        (root / f"{camera}.history.json").write_text(json.dumps(archived[camera]))
    del archived
    gc.collect()
    tracemalloc.start()
    try:
        histories = {
            str(n): SimpleNamespace(
                data=json.loads((root / f"{n}.history.json").read_text()), dirty=False
            )
            for n in (1, 2)
        }
        files = [
            EventFile(root / f"{kind}.statistical.jsonl", order, histories)
            for kind, order in kinds.items()
        ]
        publisher_bytes = tracemalloc.get_traced_memory()[0]
        episodes = HighSpeedEpisodes()
        # Keep the harness usable with the pre-change production sources too.
        with files[-1].path.open() as source:
            for line in source:
                episodes.statistical(json.loads(line))
        line = None
        retained, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    shared = set()

    def size_of(value):
        identity = id(value)
        if identity in shared:
            return 0
        shared.add(identity)
        size = sys.getsizeof(value)
        if isinstance(value, dict):
            size += sum(size_of(key) + size_of(item) for key, item in value.items())
        elif isinstance(value, (list, tuple, set)):
            size += sum(size_of(item) for item in value)
        return size

    # Attribute shared objects once. This diagnostic traversal runs after
    # tracemalloc stops, so its visited set is not measured as runtime state.
    collections = {
        "event_ids": sum(size_of(file.event_ids) for file in files),
        "published_order": sum(size_of(file.published_order) for file in files),
        "history_order": sum(size_of(history.data) for history in histories.values()),
        "high_speed_episodes": size_of(episodes._statistical),
    }
    return {
        "events_by_file": counts,
        "publisher_id_order_bytes": publisher_bytes,
        "high_speed_episode_bytes": retained - publisher_bytes,
        "retained_bytes": retained,
        "peak_bytes": peak,
        "collection_bytes": collections,
    }


def measure(count, root):
    path = root / "wrong_direction.statistical.jsonl"
    write_events(path, count)
    write_records(root / "records", count)
    gc.collect()
    tracemalloc.start()
    started = perf_counter()
    histories = {str(n): SimpleNamespace(data={}, dirty=False) for n in (1, 2)}
    events = EventFile(path, "event_order", histories)
    retained, load_peak = tracemalloc.get_traced_memory()
    tracemalloc.reset_peak()
    with contextlib.redirect_stdout(io.StringIO()):
        events.publish([])
    _, publish_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    metadata = retained_metadata(count, root / "metadata")
    tracemalloc.start()
    records = read_records(root / "records", 1, 1)
    next(records)
    _, reader_peak = tracemalloc.get_traced_memory()
    records.close()
    tracemalloc.stop()
    settings = load_statistics_settings(
        ROOT / "tests/data/simulations_data/ct3/learning/settings/learning-on.json"
    )
    tracemalloc.start()
    learned = rebuild(
        root / "records",
        1,
        settings,
        datetime.fromisoformat(SPEC["rebuild_at"]),
        (SPEC["rebuild_file"], count + 1),
    )
    _, learning_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {
        "events": count,
        "cameras": 2,
        "padding_bytes": SPEC["padding_bytes"],
        "event_file_bytes": path.stat().st_size,
        "event_retained_bytes": retained,
        "event_load_peak_bytes": load_peak,
        "publish_extra_peak_bytes": max(0, publish_peak - retained),
        "reader_first_record_peak_bytes": reader_peak,
        "learning_peak_bytes": learning_peak,
        "learned_sample_counts": {
            item.feature.name: item.baseline.n for item in learned
        },
        "metadata": metadata,
        "source_sha256": {
            name: hashlib.sha256(
                Path(sys.modules[name].__file__).read_bytes()
            ).hexdigest()
            for name in (
                "company1.statistics.run",
                "company1.statistics.learning",
                "company1.statistics.dwell",
                "company1.ingestion.records",
            )
        },
        "elapsed_seconds": perf_counter() - started,
        "process_max_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        * (1 if sys.platform == "darwin" else 1024),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--events", type=int)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.events is not None:
        with tempfile.TemporaryDirectory() as work:
            result = measure(args.events, Path(work))
        (args.output / f"{args.events}.json").write_text(
            json.dumps(result, indent=2) + "\n"
        )
        print(json.dumps(result))
    else:
        for count in SPEC["history_sizes"]:
            subprocess.run(
                [sys.executable, __file__, str(args.output), "--events", str(count)],
                check=True,
            )
        small, large = [
            json.loads((args.output / f"{count}.json").read_text())
            for count in SPEC["history_sizes"]
        ]
        delta = large["events"] - small["events"]
        event_bytes = (
            large["metadata"]["publisher_id_order_bytes"]
            - small["metadata"]["publisher_id_order_bytes"]
        ) / delta
        speed_delta = (
            large["metadata"]["events_by_file"]["high_speed"]
            - small["metadata"]["events_by_file"]["high_speed"]
        )
        speed_bytes = (
            large["metadata"]["high_speed_episode_bytes"]
            - small["metadata"]["high_speed_episode_bytes"]
        ) / speed_delta
        summary = {
            "publisher_bytes_per_event": event_bytes,
            "additional_bytes_per_high_speed_event": speed_bytes,
            "equal_mix_bytes_per_event": event_bytes + speed_bytes / 4,
            "all_high_speed_bytes_per_event": event_bytes + speed_bytes,
            "collection_bytes_per_published_event": {
                name: (
                    large["metadata"]["collection_bytes"][name]
                    - small["metadata"]["collection_bytes"][name]
                )
                / delta
                for name in large["metadata"]["collection_bytes"]
            },
            "staging_events_per_day": None,
            "staging_days_to_448Mi": None,
            "staging_observation": "Requires matched-revision event counts and container peaks.",
        }
        (args.output / "per-event.json").write_text(
            json.dumps(summary, indent=2) + "\n"
        )
        print(json.dumps(summary))
