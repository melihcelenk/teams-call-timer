"""Tests for call detection from audio sessions."""

from call_timer.audio_sessions import AudioSession
from call_timer.detector import find_calling_processes

NAMES = ("ms-teams.exe",)


def session(name: str, flow: str, active: bool, pid: int = 100) -> AudioSession:
    return AudioSession(process_name=name, process_id=pid, flow=flow, active=active)


def test_active_recording_by_a_watched_app_is_a_call():
    assert find_calling_processes([session("ms-teams.exe", "capture", True)], NAMES) == ["ms-teams.exe"]


def test_inactive_recording_is_not_a_call():
    assert find_calling_processes([session("ms-teams.exe", "capture", False)], NAMES) == []


def test_playback_alone_is_not_a_call():
    # a notification sound or a played video must not start the timer
    assert find_calling_processes([session("ms-teams.exe", "render", True)], NAMES) == []


def test_other_apps_recording_are_ignored():
    assert find_calling_processes([session("obs64.exe", "capture", True)], NAMES) == []


def test_process_name_match_ignores_case():
    assert find_calling_processes([session("MS-Teams.EXE", "capture", True)], NAMES) == ["MS-Teams.EXE"]


def test_several_watched_apps_and_duplicate_sessions():
    sessions = [
        session("ms-teams.exe", "capture", True),
        session("ms-teams.exe", "capture", True),
        session("Zoom.exe", "capture", True),
        session("chrome.exe", "capture", True),
    ]
    assert find_calling_processes(sessions, ("ms-teams.exe", "zoom.exe")) == ["ms-teams.exe", "Zoom.exe"]


def test_no_watched_apps_matches_nothing():
    assert find_calling_processes([session("ms-teams.exe", "capture", True)], ()) == []
