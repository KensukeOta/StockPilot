import pytest


@pytest.mark.unit
def test_ci_negative_probe() -> None:
    """Verify that CI rejects an intentionally failing test."""
    pytest.fail("Intentional failure for CI quality gate verification")
