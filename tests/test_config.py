"""Tests for configuration loading."""

import json

import pytest

from call_timer.config import ConfigError, Settings, load_settings


def write(tmp_path, data) -> str:
    path = tmp_path / "config.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def test_file_values_override_defaults(tmp_path):
    settings = load_settings(write(tmp_path, {"notify_after_minutes": 3, "warn_after_minutes": 9}))
    assert settings.notify_after_minutes == 3
    assert settings.warn_after_minutes == 9
    assert settings.poll_interval_seconds == Settings().poll_interval_seconds


def test_defaults_match_the_requested_thresholds():
    settings = Settings()
    assert settings.notify_after_minutes == 5
    assert settings.warn_after_minutes == 15


def test_null_disables_hangup(tmp_path):
    settings = load_settings(write(tmp_path, {"hangup_after_minutes": None}))
    assert settings.hangup_after_minutes is None


def test_missing_file_is_an_error(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_settings(str(tmp_path / "missing.json"))


def test_unknown_key_is_an_error(tmp_path):
    with pytest.raises(ConfigError, match="notify_after_minuts"):
        load_settings(write(tmp_path, {"notify_after_minuts": 3}))


def test_invalid_json_is_an_error(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConfigError, match="valid JSON"):
        load_settings(str(path))


@pytest.mark.parametrize(
    "data",
    [
        {"notify_after_minutes": -1},
        {"notify_after_minutes": "five"},
        {"poll_interval_seconds": 0},
        {"warn_after_minutes": None},
        {"process_names": "ms-teams.exe"},
        {"process_names": []},
    ],
)
def test_invalid_values_are_rejected(tmp_path, data):
    with pytest.raises(ConfigError):
        load_settings(write(tmp_path, data))


def test_fractional_minutes_are_accepted(tmp_path):
    settings = load_settings(write(tmp_path, {"notify_after_minutes": 0.5}))
    assert settings.notify_after_minutes == 0.5


def test_saved_settings_load_back_unchanged(tmp_path):
    from call_timer.config import save_settings, settings_from_dict

    original = settings_from_dict({"notify_after_minutes": 7, "hangup_after_minutes": None})
    path = str(tmp_path / "saved.json")
    save_settings(path, original)
    assert load_settings(path) == original


def test_settings_from_dict_rejects_invalid_values():
    from call_timer.config import settings_from_dict

    with pytest.raises(ConfigError, match="warn_after_minutes"):
        settings_from_dict({"warn_after_minutes": 0})


def test_on_screen_timer_is_on_by_default_and_can_be_switched_off(tmp_path):
    assert Settings().show_timer is True
    assert load_settings(write(tmp_path, {"show_timer": False})).show_timer is False


def test_show_timer_must_be_true_or_false(tmp_path):
    with pytest.raises(ConfigError, match="show_timer"):
        load_settings(write(tmp_path, {"show_timer": "yes"}))
