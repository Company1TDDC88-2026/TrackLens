"""W-T 45-43: the nightly pipeline runs and records a measurement (#420).

The smoke suite proves the whole chain: the value it records reaches the
nightly report and the "Nightly quality" section on the status page.
"""

import pytest

pytestmark = [pytest.mark.issue(420), pytest.mark.nightly]


def test_45_43_nightly_pipeline_records_a_measurement(nightly_metric):
    nightly_metric(
        "Nightly pipeline ran",
        1,
        unit="",
        target="1",
        met=True,
        requirement="Test plan: testing on main",
        goal="Pipeline",
    )
