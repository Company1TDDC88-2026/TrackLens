"""Fictional tests run in isolation to verify reporter semantics."""
import pytest


@pytest.mark.issue(320)
@pytest.mark.xfail(reason="#320 not implemented yet")
def test_expected_failure():
    assert False


@pytest.mark.xfail(reason="#321 already works")
def test_unexpected_pass():
    pass


@pytest.mark.xfail(reason="#322 skipped by design", run=False)
def test_not_implemented():
    raise RuntimeError("must not execute")


@pytest.mark.parametrize("value", [1, 2])
def test_parameters(value):
    assert value > 0


def test_failure():
    assert False, "fictional captured output must not enter report"


def test_skip():
    pytest.skip("optional local dependency")


@pytest.fixture
def broken_setup():
    raise RuntimeError("fictional private setup detail")


def test_setup_error(broken_setup):
    pass


@pytest.fixture
def broken_teardown():
    yield
    raise RuntimeError("fictional private teardown detail")


def test_teardown_error(broken_teardown):
    pass
