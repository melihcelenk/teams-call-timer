"""Tests for hotkey parsing."""

import pytest

from call_timer.hangup import HotkeyError, parse_hotkey


def test_parses_modifiers_and_letter():
    assert parse_hotkey("ctrl+shift+h") == [0x11, 0x10, 0x48]


def test_parsing_ignores_case_and_spaces():
    assert parse_hotkey(" Ctrl + Shift + H ") == [0x11, 0x10, 0x48]


def test_parses_alt_and_digit():
    assert parse_hotkey("alt+1") == [0x12, 0x31]


@pytest.mark.parametrize("text", ["", "ctrl+", "ctrl+hello", "ctrl+shift"])
def test_rejects_invalid_hotkeys(text):
    with pytest.raises(HotkeyError):
        parse_hotkey(text)
