"""Tests for the detectable-difference formula (src/benchmark/power.py)."""

import pytest

from src.benchmark.power import detectable


def test_detectable_difference_follows_the_normal_approximation():
    # (1.96 + 0.8416) * 0.2 / sqrt(100) = 0.0560
    assert detectable(0.2, 100, 0.05) == pytest.approx(0.0560, abs=1e-3)
    assert detectable(0.2, 400, 0.05) == pytest.approx(detectable(0.2, 100, 0.05) / 2)
    assert detectable(0.2, 100, 0.05 / 6) > detectable(0.2, 100, 0.05)
