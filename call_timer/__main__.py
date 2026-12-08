"""Command line entry point: ``python -m call_timer``."""

from __future__ import annotations

import argparse
import logging
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

from call_timer.config import ConfigError, Settings, load_settings, save_settings
from call_timer.detector import AudioSessionCallDetector

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = PROJECT_ROOT / "config.json"
LAUNCHER = PROJECT_ROOT / "Call Timer.pyw"
LOG_FILE = PROJECT_ROOT / "logs" / "call_timer.log"


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="call_timer", description="Warns about long calls and can end them.")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG), help="path to the JSON settings file")
    parser.add_argument("--status", action="store_true", help="print what is detected right now and exit")
    parser.add_argument(
        "--simulate",
        action="store_true",
        help="pretend a call is active to preview the popups; never sends the hang-up hotkey",
    )
    parser.add_argument(
        "--speed", type=float, default=60.0, help="time multiplier for --simulate (default 60: a minute per second)"
    )
    parser.add_argument("--minimized", action="store_true", help="start with the window minimized")
    return parser.parse_args()


def _setup_logging() -> None:
    LOG_FILE.parent.mkdir(exist_ok=True)
    handlers: list[logging.Handler] = [RotatingFileHandler(LOG_FILE, maxBytes=1_000_000, backupCount=3, encoding="utf-8")]
    if sys.stderr is not None:  # pythonw has no console
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=handlers)


def _print_status(detector: AudioSessionCallDetector) -> None:
    recording = sorted({s.process_name for s in detector.sessions() if s.active and s.flow == "capture"})
    calling = detector.calling_processes()
    print(f"Apps recording audio: {', '.join(recording) if recording else 'none'}")
    print(f"Watched apps in a call: {', '.join(calling) if calling else 'none'}")
    print(f"Call active: {'yes' if calling else 'no'}")


def main() -> int:
    args = _parse_args()
    try:
        if args.config == str(DEFAULT_CONFIG) and not DEFAULT_CONFIG.exists():
            # First run: the settings file is personal and not shipped, so start from the defaults.
            save_settings(args.config, Settings())
        settings = load_settings(args.config)
    except (ConfigError, OSError) as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2

    detector = AudioSessionCallDetector(settings.process_names)
    if args.status:
        _print_status(detector)
        return 0

    from call_timer.app import App

    _setup_logging()
    log = logging.getLogger("call_timer")
    if args.simulate:
        if args.speed <= 0:
            print("--speed must be greater than 0", file=sys.stderr)
            return 2
        log.info("Simulation started (speed x%g)", args.speed)
        app = App(
            settings,
            args.config,
            is_call_active=lambda: True,
            clock=lambda: time.monotonic() * args.speed,
            poll_seconds=0.5,
            dry_run_hangup=True,
        )
    else:
        log.info("Call timer started with %s", args.config)
        from call_timer.autostart import Autostart, build_command

        app = App(
            settings,
            args.config,
            is_call_active=detector.is_call_active,
            autostart=Autostart(build_command(sys.executable, str(LAUNCHER))),
            start_minimized=args.minimized,
        )
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
