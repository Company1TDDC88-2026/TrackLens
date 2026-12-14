"""Test-only launcher for the statistical run with a gate on the baseline build
(#293, test issue #370).

    CT3_REBUILD_GATE=<gate file> python gated_run.py run --records ... --out ...

It wraps company1.statistics.direction.build_baseline, the existing baseline-building path
that a rebuild after a change of k or d_min uses (ADR 0014, decision 5), and
then runs python -m company1.derivation.statistical with the same arguments.
Each build appends {camera_id, k, d_min} as one line to <gate file>.calls and
waits until <gate file> exists, so a test can hold a rebuild while records
arrive. Threads and forked processes of the run share the wrapper.
"""

import json
import os
import runpy
import sys
import time
from pathlib import Path

import company1.statistics.direction as detector

GATE = Path(os.environ["CT3_REBUILD_GATE"])
TIMEOUT_S = 30
build_baseline = detector.build_baseline


def gated_build_baseline(records, camera_id, dataset_id, config):
    call = {"camera_id": camera_id, "k": config.k, "d_min": config.d_min}
    with open(f"{GATE}.calls", "a", encoding="utf-8") as f:
        f.write(json.dumps(call) + "\n")
    deadline = time.monotonic() + TIMEOUT_S
    while not GATE.exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    return build_baseline(records, camera_id, dataset_id, config)


detector.build_baseline = gated_build_baseline

if __name__ == "__main__":
    sys.argv = ["statistical", *sys.argv[1:]]
    runpy.run_module(
        "company1.derivation.statistical", run_name="__main__", alter_sys=True
    )
