"""Wires detector, timer, popups and hang-up together."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import asdict

from call_timer.autostart import Autostart
from call_timer.badge import Stage, format_elapsed, stage_for
from call_timer.config import ConfigError, Settings, save_settings, settings_from_dict
from call_timer.hangup import hang_up
from call_timer.timer import Action, CallTimer
from call_timer.ui import Ui

log = logging.getLogger(__name__)


# (setting name, label, optional: empty means "off")
_PANEL_FIELDS = (
    ("notify_after_minutes", "Notification after (min)", False),
    ("warn_after_minutes", "Warning after (min)", False),
    ("warn_repeat_minutes", "Repeat warning every (min, empty = once)", True),
    ("hangup_after_minutes", "Hang up after (min, empty = never)", True),
    ("hangup_countdown_seconds", "Hang-up countdown (s)", False),
    ("extend_minutes", "Extend by (min)", False),
)


_BADGE_REFRESH_MS = 250
_BADGE_PREVIEW_SECONDS = 5


def _minutes(seconds: float) -> str:
    return f"{int(seconds // 60)} min"


class App:
    """Polls for a call and reacts to the timer's actions."""

    def __init__(
        self,
        settings: Settings,
        config_path: str,
        is_call_active: Callable[[], bool],
        clock: Callable[[], float] = time.monotonic,
        poll_seconds: float | None = None,
        dry_run_hangup: bool = False,
        autostart: Autostart | None = None,
        start_minimized: bool = False,
    ) -> None:
        self._settings = settings
        self._config_path = config_path
        self._is_call_active = is_call_active
        self._clock = clock
        self._poll_seconds = settings.poll_interval_seconds if poll_seconds is None else poll_seconds
        self._dry_run_hangup = dry_run_hangup
        self._timer = CallTimer(settings)
        self._ui = Ui()
        self._ui.build_settings_panel(
            [(key, label, getattr(settings, key), optional) for key, label, optional in _PANEL_FIELDS],
            self._save,
            self._preview,
            self._switches(autostart),
        )
        self._preview_stage: Stage | None = None
        self._preview_seconds = 0.0
        self._preview_until = 0.0
        self._autostart = autostart
        self._start_minimized = start_minimized
        self._was_in_call = False
        self._last_elapsed = 0.0

    def run(self) -> None:
        self._ui.every(int(self._poll_seconds * 1000), self._tick)
        self._ui.every(_BADGE_REFRESH_MS, self._refresh_badge)
        self._ui.run(minimized=self._start_minimized)

    def _switches(self, autostart: Autostart | None) -> list[tuple[str, bool, Callable[[bool], str | None]]]:
        switches = [("Show call timer on screen", self._settings.show_timer, self._set_show_timer)]
        if autostart is not None:
            switches.append(("Start with Windows", autostart.is_enabled(), self._set_autostart))
        return switches

    def _set_show_timer(self, enabled: bool) -> str | None:
        """Turn the on-screen timer on or off and remember the choice; returns an error text."""
        error = self._save({"show_timer": enabled})
        self._refresh_badge()
        return error

    def _refresh_badge(self) -> None:
        """Redraw the on-screen timer: a running preview first, otherwise the current call."""
        now = self._clock()
        if self._timer.in_call:
            self._ui.set_status(f"On a call: {format_elapsed(self._timer.elapsed_seconds(now))}")
        if time.monotonic() < self._preview_until and self._preview_stage is not None:
            stage, seconds = self._preview_stage, self._preview_seconds
        elif self._timer.in_call and self._settings.show_timer:
            seconds = self._timer.elapsed_seconds(now)
            stage = stage_for(seconds, self._settings)
        else:
            self._ui.hide_badge()
            return
        self._ui.show_badge(format_elapsed(seconds), stage.colour, stage.animated)

    def _preview_badge(self, minutes: float, settings: Settings) -> None:
        self._preview_seconds = minutes * 60
        self._preview_stage = stage_for(self._preview_seconds, settings)
        self._preview_until = time.monotonic() + _BADGE_PREVIEW_SECONDS
        self._refresh_badge()

    def _save(self, values: dict[str, float | bool | None]) -> str | None:
        """Validate, store and apply values from the settings panel; returns an error text."""
        try:
            settings = settings_from_dict({**asdict(self._settings), **values})
            save_settings(self._config_path, settings)
        except (ConfigError, OSError) as error:
            return str(error)
        self._settings = settings
        self._timer.reconfigure(settings)
        log.info("Settings saved")
        return None

    def _preview(self, key: str, values: dict[str, float | None]) -> str | None:
        """Show the popup a setting controls, built from the typed values; nothing is saved or ended."""
        try:
            settings = settings_from_dict({**asdict(self._settings), **values})
        except ConfigError as error:
            return str(error)
        if key == "notify_after_minutes":
            self._preview_badge(settings.notify_after_minutes, settings)
            return "Preview: from here the on-screen timer is orange and its frame moves"
        if key == "warn_after_minutes":
            self._preview_badge(settings.warn_after_minutes, settings)
            self._ui.warn(f"This call has been going on for {settings.warn_after_minutes:g} min")
            return "Preview: the timer turns red and this warning stays until you press OK"
        if key == "warn_repeat_minutes":
            if settings.warn_repeat_minutes is None:
                return "Empty: the warning is shown only once"
            again = settings.warn_after_minutes + settings.warn_repeat_minutes
            self._ui.warn(f"This call has been going on for {again:g} min")
            return f"Preview: the warning comes back every {settings.warn_repeat_minutes:g} min"
        if key == "hangup_after_minutes" and settings.hangup_after_minutes is None:
            return "Empty: calls are never ended automatically"
        return self._preview_hangup(key, settings)

    def _preview_hangup(self, key: str, settings: Settings) -> str:
        after = settings.hangup_after_minutes
        length = "a long time" if after is None else f"{after:g} min"

        def ended() -> None:
            self._ui.notify("Preview: the call would be ended now", settings.notification_seconds)

        self._ui.hangup_prompt(
            text=f"Call running for {length}. Hanging up in:",
            seconds=settings.hangup_countdown_seconds,
            extend_label=f"Extend {settings.extend_minutes:g} min",
            on_extend=lambda: None,
            on_keep=lambda: None,
            on_hangup=ended,
        )
        hints = {
            "hangup_countdown_seconds": "Preview: the countdown before the call is ended",
            "extend_minutes": "Preview: the Extend button postpones the countdown by this long",
        }
        return hints.get(key, "Preview: countdown shown at this call length (no call is ended)")

    def _set_autostart(self, enabled: bool) -> str | None:
        """Flip the start-with-Windows entry; returns an error text."""
        try:
            self._autostart.set_enabled(enabled)
        except OSError as error:
            return str(error)
        log.info("Start with Windows %s", "enabled" if enabled else "disabled")
        return None

    def _tick(self) -> None:
        try:
            active = self._is_call_active()
        except OSError:
            log.exception("Call detection failed")
            return
        now = self._clock()
        actions = self._timer.update(now, active)
        self._log_transition(now)
        for action in actions:
            self._handle(action, now)

    def _log_transition(self, now: float) -> None:
        in_call = self._timer.in_call
        if in_call and not self._was_in_call:
            log.info("Call started")
        elif not in_call and self._was_in_call:
            log.info("Call ended after %s", _minutes(self._last_elapsed))
            self._ui.close_all()
        self._was_in_call = in_call
        if in_call:
            self._last_elapsed = self._timer.elapsed_seconds(now)
        self._ui.set_status(f"On a call: {format_elapsed(self._last_elapsed)}" if in_call else "No call")

    def _handle(self, action: Action, now: float) -> None:
        length = _minutes(self._timer.elapsed_seconds(now))
        log.info("%s at %s", action.value, length)
        if action is Action.NOTIFY:
            # With the on-screen timer visible, its turn to orange is the notification.
            if not self._settings.show_timer:
                self._ui.notify(f"On a call for {length}", self._settings.notification_seconds)
        elif action is Action.WARN:
            self._ui.warn(f"This call has been going on for {length}")
        elif action is Action.HANGUP_PROMPT:
            self._ui.hangup_prompt(
                text=f"Call running for {length}. Hanging up in:",
                seconds=self._settings.hangup_countdown_seconds,
                extend_label=f"Extend {self._settings.extend_minutes:g} min",
                on_extend=self._extend,
                on_keep=self._keep,
                on_hangup=self._hang_up,
            )

    def _extend(self) -> None:
        log.info("Hang-up postponed by %g min", self._settings.extend_minutes)
        self._timer.extend(self._clock())

    def _keep(self) -> None:
        log.info("Hang-up skipped for this call")
        self._timer.skip_hangup()

    def _hang_up(self) -> None:
        # Stop prompting either way; if the hotkey fails the warnings keep repeating.
        self._timer.skip_hangup()
        if self._dry_run_hangup:
            log.info("Hang-up (dry run): hotkey %s not sent", self._settings.hangup_hotkey)
            self._ui.notify("Dry run: the call would be ended now", self._settings.notification_seconds)
            return
        threading.Thread(target=self._hang_up_worker, daemon=True).start()

    def _hang_up_worker(self) -> None:
        settings = self._settings
        try:
            ended = hang_up(settings.process_names, settings.hangup_hotkey, self._is_call_active)
        except OSError:
            log.exception("Hang-up failed")
            ended = False
        if not ended:
            self._ui.call_soon(lambda: self._ui.warn("Could not end the call automatically"))
