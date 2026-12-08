"""Tests for the start-with-Windows switch, run against a scratch registry key."""

import winreg

import pytest

from call_timer.autostart import Autostart, build_command

SCRATCH_KEY = r"Software\TeamsCallTimerTests\Run"


@pytest.fixture
def autostart():
    yield Autostart(command='"pythonw.exe" "app.pyw" --minimized', key_path=SCRATCH_KEY)
    for path in (SCRATCH_KEY, r"Software\TeamsCallTimerTests"):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
        except FileNotFoundError:
            pass


def test_disabled_by_default(autostart):
    assert not autostart.is_enabled()


def test_enable_then_disable(autostart):
    autostart.set_enabled(True)
    assert autostart.is_enabled()
    autostart.set_enabled(False)
    assert not autostart.is_enabled()


def test_disable_when_already_disabled_is_harmless(autostart):
    autostart.set_enabled(False)
    assert not autostart.is_enabled()


def test_entry_pointing_elsewhere_counts_as_disabled(autostart):
    Autostart(command="something else", key_path=SCRATCH_KEY).set_enabled(True)
    assert not autostart.is_enabled()


def test_build_command_prefers_the_windowless_interpreter(tmp_path):
    python = tmp_path / "python.exe"
    pythonw = tmp_path / "pythonw.exe"
    python.touch()
    pythonw.touch()
    command = build_command(str(python), r"C:\apps\Call Timer.pyw")
    assert command == f'"{pythonw}" "C:\\apps\\Call Timer.pyw" --minimized'


def test_build_command_falls_back_to_the_given_interpreter(tmp_path):
    python = tmp_path / "python.exe"
    python.touch()
    command = build_command(str(python), r"C:\apps\Call Timer.pyw")
    assert command.startswith(f'"{python}" ')
