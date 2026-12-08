"""Tests for the on-screen timer's colour stage and clock text."""

import pytest

from call_timer.badge import Stage, format_elapsed, stage_for
from call_timer.config import Settings

SETTINGS = Settings(notify_after_minutes=5, warn_after_minutes=15)


@pytest.mark.parametrize(
    ("seconds", "stage"),
    [
        (0, Stage.GREEN),
        (299, Stage.GREEN),
        (300, Stage.ORANGE),
        (899, Stage.ORANGE),
        (900, Stage.RED),
        (7200, Stage.RED),
    ],
)
def test_stage_follows_the_two_thresholds(seconds, stage):
    assert stage_for(seconds, SETTINGS) is stage


def test_only_green_stands_still():
    assert not Stage.GREEN.animated
    assert Stage.ORANGE.animated
    assert Stage.RED.animated


@pytest.mark.parametrize(
    ("seconds", "text"),
    [(0, "00:00"), (59.9, "00:59"), (61, "01:01"), (3599, "59:59"), (3600, "1:00:00"), (7384, "2:03:04")],
)
def test_elapsed_is_shown_as_a_running_clock(seconds, text):
    assert format_elapsed(seconds) == text
