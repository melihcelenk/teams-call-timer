"""Colour stage and clock text of the on-screen call timer."""

from __future__ import annotations

from enum import Enum

from call_timer.config import Settings

_MINUTE = 60


class Stage(Enum):
    """How far the call has gone: (background colour, whether the frame moves)."""

    GREEN = ("#1a7f37", False)
    ORANGE = ("#d9730d", True)
    RED = ("#c62828", True)

    @property
    def colour(self) -> str:
        return self.value[0]

    @property
    def animated(self) -> bool:
        return self.value[1]


def stage_for(elapsed_seconds: float, settings: Settings) -> Stage:
    """Green until the notification threshold, orange until the warning threshold, then red."""
    if elapsed_seconds >= settings.warn_after_minutes * _MINUTE:
        return Stage.RED
    if elapsed_seconds >= settings.notify_after_minutes * _MINUTE:
        return Stage.ORANGE
    return Stage.GREEN


def format_elapsed(seconds: float) -> str:
    """``mm:ss`` below an hour, ``h:mm:ss`` from then on."""
    total = int(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"
