"""Pure state machine that turns "is a call active" samples into actions."""

from __future__ import annotations

import math
from enum import Enum

from call_timer.config import Settings

_MINUTE = 60.0


class Action(Enum):
    """What the caller should do after an update."""

    NOTIFY = "notify"
    WARN = "warn"
    HANGUP_PROMPT = "hangup_prompt"


class CallTimer:
    """Tracks one call at a time; time is passed in so it can be tested."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._started_at: float | None = None
        self._last_seen: float = 0.0
        self._notified = False
        self._warned = False
        self._next_warn_at = math.inf
        self._hangup_at = math.inf
        self._hangup_decided = False
        self._prompt_open = False

    @property
    def in_call(self) -> bool:
        return self._started_at is not None

    def elapsed_seconds(self, now: float) -> float:
        """Length of the current call so far, 0 when there is none."""
        return 0.0 if self._started_at is None else now - self._started_at

    def update(self, now: float, call_active: bool) -> list[Action]:
        """Feed one sample; returns the actions that became due."""
        if call_active:
            if self._started_at is None:
                self._start(now)
            self._last_seen = now
        elif self._started_at is not None and now - self._last_seen > self._settings.call_end_grace_seconds:
            self._started_at = None
        if self._started_at is None:
            return []
        return self._due_actions(now)

    def extend(self, now: float) -> None:
        """Postpone the hang-up prompt by the configured extension."""
        self._hangup_at = now + self._settings.extend_minutes * _MINUTE
        self._hangup_decided = True
        self._prompt_open = False

    def skip_hangup(self) -> None:
        """Do not prompt for hang-up again during the current call."""
        self._hangup_at = math.inf
        self._hangup_decided = True
        self._prompt_open = False

    def reconfigure(self, settings: Settings) -> None:
        """Switch to new settings; a running call follows them from now on.

        A hang-up the user already postponed or skipped is left as decided.
        """
        self._settings = settings
        if self._started_at is None:
            return
        if not self._warned:
            self._next_warn_at = self._started_at + settings.warn_after_minutes * _MINUTE
        if not self._hangup_decided and not self._prompt_open:
            self._hangup_at = self._initial_hangup_at(self._started_at)

    def _start(self, now: float) -> None:
        self._started_at = now
        self._notified = False
        self._warned = False
        self._hangup_decided = False
        self._prompt_open = False
        self._next_warn_at = now + self._settings.warn_after_minutes * _MINUTE
        self._hangup_at = self._initial_hangup_at(now)

    def _initial_hangup_at(self, started_at: float) -> float:
        minutes = self._settings.hangup_after_minutes
        return math.inf if minutes is None else started_at + minutes * _MINUTE

    def _due_actions(self, now: float) -> list[Action]:
        settings = self._settings
        actions: list[Action] = []
        if not self._notified and self.elapsed_seconds(now) >= settings.notify_after_minutes * _MINUTE:
            self._notified = True
            actions.append(Action.NOTIFY)
        if now >= self._next_warn_at:
            repeat = settings.warn_repeat_minutes
            self._warned = True
            self._next_warn_at = math.inf if repeat is None else now + repeat * _MINUTE
            actions.append(Action.WARN)
        if not self._prompt_open and now >= self._hangup_at:
            self._prompt_open = True
            actions.append(Action.HANGUP_PROMPT)
        return actions
