"""Settings and their loading from a JSON file."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields


class ConfigError(Exception):
    """Raised when the configuration file is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    """All tunable values. Durations left as ``None`` disable that step."""

    poll_interval_seconds: float = 15
    notify_after_minutes: float = 5
    warn_after_minutes: float = 15
    warn_repeat_minutes: float | None = 5
    hangup_after_minutes: float | None = 30
    hangup_countdown_seconds: float = 60
    extend_minutes: float = 10
    call_end_grace_seconds: float = 30
    notification_seconds: float = 10
    process_names: tuple[str, ...] = ("ms-teams.exe",)
    hangup_hotkey: str = "ctrl+shift+h"
    show_timer: bool = True


_REQUIRED_POSITIVE = (
    "poll_interval_seconds",
    "notify_after_minutes",
    "warn_after_minutes",
    "hangup_countdown_seconds",
    "extend_minutes",
    "notification_seconds",
)
_OPTIONAL_POSITIVE = ("warn_repeat_minutes", "hangup_after_minutes")
_NON_NEGATIVE = ("call_end_grace_seconds",)
_STRING_LISTS = ("process_names",)


def load_settings(path: str) -> Settings:
    """Read settings from ``path``; keys absent from the file keep their defaults."""
    return settings_from_dict(_read_json(path))


def save_settings(path: str, settings: Settings) -> None:
    """Write every setting to ``path`` as JSON."""
    data = asdict(settings)
    for name in _STRING_LISTS:
        data[name] = list(data[name])
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")


def settings_from_dict(values: dict) -> Settings:
    """Build validated settings; keys absent from ``values`` keep their defaults."""
    data = dict(values)
    known = {field.name for field in fields(Settings)}
    unknown = sorted(set(data) - known)
    if unknown:
        raise ConfigError(f"Unknown setting(s): {', '.join(unknown)}")

    for name in _STRING_LISTS:
        if name in data:
            data[name] = _string_tuple(name, data[name])
    settings = Settings(**data)
    _validate(settings)
    return settings


def _read_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError as error:
        raise ConfigError(f"Configuration file not found: {path}") from error
    except json.JSONDecodeError as error:
        raise ConfigError(f"{path} is not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise ConfigError(f"{path} must contain a JSON object")
    return data


def _string_tuple(name: str, value: object) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)) or not value or not all(isinstance(item, str) and item for item in value):
        raise ConfigError(f"{name} must be a non-empty list of strings")
    return tuple(value)


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _validate(settings: Settings) -> None:
    for name in _REQUIRED_POSITIVE:
        value = getattr(settings, name)
        if not _is_number(value) or value <= 0:
            raise ConfigError(f"{name} must be a number greater than 0")
    for name in _OPTIONAL_POSITIVE:
        value = getattr(settings, name)
        if value is not None and (not _is_number(value) or value <= 0):
            raise ConfigError(f"{name} must be a number greater than 0, or null to disable")
    for name in _NON_NEGATIVE:
        value = getattr(settings, name)
        if not _is_number(value) or value < 0:
            raise ConfigError(f"{name} must be a number equal to or greater than 0")
    if not isinstance(settings.hangup_hotkey, str) or not settings.hangup_hotkey.strip():
        raise ConfigError("hangup_hotkey must be a non-empty string")
    if not isinstance(settings.show_timer, bool):
        raise ConfigError("show_timer must be true or false")
