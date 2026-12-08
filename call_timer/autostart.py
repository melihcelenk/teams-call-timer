"""Start-with-Windows switch, stored in the current user's Run registry key."""

from __future__ import annotations

import winreg
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "TeamsCallTimer"


def build_command(python_executable: str, launcher: str) -> str:
    """Command line that starts ``launcher`` minimized, without a console when possible."""
    windowless = Path(python_executable).with_name("pythonw.exe")
    interpreter = windowless if windowless.exists() else Path(python_executable)
    return f'"{interpreter}" "{launcher}" --minimized'


class Autostart:
    """Reads and flips the Run entry for one command."""

    def __init__(self, command: str, key_path: str = RUN_KEY, value_name: str = VALUE_NAME) -> None:
        self._command = command
        self._key_path = key_path
        self._value_name = value_name

    def is_enabled(self) -> bool:
        """True when the Run entry exists and starts this installation."""
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self._key_path) as key:
                value, _ = winreg.QueryValueEx(key, self._value_name)
        except FileNotFoundError:
            return False
        return value == self._command

    def set_enabled(self, enabled: bool) -> None:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, self._key_path, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, self._value_name, 0, winreg.REG_SZ, self._command)
                return
            try:
                winreg.DeleteValue(key, self._value_name)
            except FileNotFoundError:
                pass
