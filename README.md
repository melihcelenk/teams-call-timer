# Teams Call Timer

A small Windows background tool that notices when a Microsoft Teams call runs long. It shows a quiet
notification first, a prominent warning later, and can end the call after a countdown.

It needs only Python 3.10+ on Windows; there are no third-party runtime dependencies.

## Screenshots

The popups are real captures placed on a drawn desktop to show where they appear.

During a call a timer sits in the bottom-right corner, above the taskbar:

![Timer in the corner of the desktop](docs/images/desktop-timer.png)

It is green at first, orange from the notification threshold and red from the warning threshold. While
orange or red its frame moves.

![Green timer](docs/images/timer-green.png) ![Orange timer](docs/images/timer-orange.png) ![Red timer](docs/images/timer-red.png)

On a long call a warning appears in the middle of the screen:

![Warning in the middle of the desktop](docs/images/desktop-warning.png)

Before the call is ended, a countdown offers to extend or keep the call:

![Hang-up countdown in the middle of the desktop](docs/images/desktop-countdown.png)

The settings window:

![Settings window](docs/images/settings.png)

## How it works

1. **Detection.** The tool asks Windows (WASAPI audio sessions) which apps are recording audio. While
   one of the executables in `process_names` has an active recording stream, a call is considered active.
   The Windows microphone privacy record is not used: it was observed not to update for Teams.
2. **On-screen timer.** During a call a small clock in the bottom-right corner counts the seconds. It is
   green at first, orange from `notify_after_minutes` and red from `warn_after_minutes`; while orange or
   red its frame moves. It stays until the call ends or **Show call timer on screen** is switched off (then
   a short corner notification is shown at `notify_after_minutes` instead).
3. **Warning.** After `warn_after_minutes` a large popup also appears in the middle of the screen and
   stays until dismissed. It repeats every `warn_repeat_minutes`.
4. **Hang-up.** After `hangup_after_minutes` a countdown appears with three choices: extend, keep this
   call, or hang up now. If the countdown reaches zero, the tool focuses the Teams window and sends the
   Teams "end call" shortcut (`hangup_hotkey`).

A call is considered over once the app has stopped recording for longer than `call_end_grace_seconds`.

## Usage

Double-click `Call Timer.pyw` to start it. A small window shows whether a call is running and lets you
change the thresholds; **Save** applies them immediately, also to a call in progress, and writes them to
`config.json`. Closing the window minimizes it; **Quit** ends the program.

The same can be done from a terminal, run from the project folder.

| Command | What it does |
|---------|--------------|
| `python -m call_timer` | Starts the timer (keeps running; stop with Ctrl+C) |
| `pythonw -m call_timer` | Starts it without a console window |
| `python -m call_timer --status` | Prints which apps are recording audio right now, then exits |
| `python -m call_timer --simulate` | Previews the popups with a pretend call; a minute passes per second and the hang-up shortcut is never sent |
| `python -m call_timer --config other.json` | Uses another settings file |

To start it with Windows, tick **Start with Windows** in the window. This adds a `TeamsCallTimer` entry to
the current user's `Run` registry key and starts the program minimized at sign-in; unticking removes it.

Activity is written to `logs/call_timer.log`.

## Settings (`config.json`)

`config.json` is created with the defaults on the first start and is not tracked by git.

The settings from `notify_after_minutes` to `extend_minutes` are editable in the window; the rest only in the file.

| Key | Default | Meaning |
|-----|---------|---------|
| `poll_interval_seconds` | 15 | How often the audio sessions are checked |
| `notify_after_minutes` | 5 | Call length at which the on-screen timer turns orange |
| `warn_after_minutes` | 15 | Call length at which the timer turns red and the prominent warning appears |
| `warn_repeat_minutes` | 5 | Interval between repeated warnings; `null` warns once |
| `hangup_after_minutes` | 30 | Call length that triggers the hang-up countdown; `null` never hangs up |
| `hangup_countdown_seconds` | 60 | Length of the countdown before the call is ended |
| `extend_minutes` | 10 | How far "Extend" postpones the countdown |
| `call_end_grace_seconds` | 30 | How long the app must stay silent on the recording side before the call counts as ended |
| `notification_seconds` | 10 | How long the corner notification stays visible |
| `process_names` | `["ms-teams.exe"]` | Executables watched for calls; their windows receive the hang-up shortcut |
| `hangup_hotkey` | `ctrl+shift+h` | Shortcut that ends a call in the app |
| `show_timer` | `true` | Whether the on-screen timer is shown during a call (the checkbox in the window) |

Minutes may be fractional (`0.5`). Unknown keys and invalid values stop the program with an error.

## Limitations

- Any recording by a watched app counts as a call, including a device test in its settings.
- If an app stops its recording stream while muted, the call would look ended; check with `--status`.
- The hang-up shortcut is sent to every visible window of the app until it stops recording. If
  the window cannot be focused, the call stays open and a warning is shown.
- Scheduled meetings are treated like any other call.

## Tests

```
python -m pytest
```
