"""Detects a running call: a watched app has an active recording stream.

Teams keeps a recording stream open for the whole call, also while muted, so
this holds where the Windows microphone privacy record does not.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from call_timer.audio_sessions import AudioSession, list_audio_sessions
from call_timer.processes import process_name

_CAPTURE = "capture"


def find_calling_processes(sessions: Iterable[AudioSession], process_names: Sequence[str]) -> list[str]:
    """Distinct executables from ``process_names`` that are recording right now."""
    wanted = {name.lower() for name in process_names}
    found: list[str] = []
    for session in sessions:
        is_call = session.active and session.flow == _CAPTURE and session.process_name.lower() in wanted
        if is_call and session.process_name not in found:
            found.append(session.process_name)
    return found


class AudioSessionCallDetector:
    """Reports a call while a watched app records audio."""

    def __init__(self, process_names: Sequence[str]) -> None:
        self._process_names = tuple(process_names)

    def sessions(self) -> list[AudioSession]:
        return list_audio_sessions(process_name)

    def calling_processes(self) -> list[str]:
        return find_calling_processes(self.sessions(), self._process_names)

    def is_call_active(self) -> bool:
        return bool(self.calling_processes())
