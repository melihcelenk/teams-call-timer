"""Tkinter windows: a quiet corner notification, a prominent warning, a hang-up countdown."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable

_BG_NOTIFY = "#1f2933"
_BG_WARN = "#b42318"
_BG_PROMPT = "#7a271a"
_FG = "#ffffff"
_FONT = "Segoe UI"
_MARGIN = 24
_BADGE_WIDTH, _BADGE_HEIGHT = 150, 60
_BADGE_FRAME = 4
_BADGE_DASH = (10, 8)
_BADGE_FRAME_MS = 60


def _parse_number(text: str, optional: bool) -> float | None:
    """Read a number typed by the user; an empty optional field means None."""
    text = text.strip().replace(",", ".")
    if not text and optional:
        return None
    return float(text)


class Ui:
    """Owns the hidden root window and every popup."""

    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Call Timer")
        self.root.resizable(False, False)
        # Closing the window only hides it to the taskbar; Quit ends the program.
        self.root.protocol("WM_DELETE_WINDOW", self.root.iconify)
        self._status = tk.StringVar(value="No call")
        self._message = tk.StringVar()
        self._notification: tk.Toplevel | None = None
        self._warning: tk.Toplevel | None = None
        self._prompt: tk.Toplevel | None = None
        self._countdown_job: str | None = None
        self._badge: tk.Toplevel | None = None
        self._badge_canvas: tk.Canvas | None = None
        self._badge_animated = False
        self._badge_offset = 0

    def run(self, minimized: bool = False) -> None:
        if minimized:
            self.root.iconify()
        self.root.mainloop()

    def every(self, milliseconds: int, callback: Callable[[], None]) -> None:
        """Call ``callback`` repeatedly on the UI thread."""

        def step() -> None:
            callback()
            self.root.after(milliseconds, step)

        self.root.after(milliseconds, step)

    def call_soon(self, callback: Callable[[], None]) -> None:
        self.root.after(0, callback)

    def set_status(self, text: str) -> None:
        self._status.set(text)

    def build_settings_panel(
        self,
        fields: list[tuple[str, str, float | None, bool]],
        on_save: Callable[[dict[str, float | None]], str | None],
        on_preview: Callable[[str, dict[str, float | None]], str | None],
        switches: list[tuple[str, bool, Callable[[bool], str | None]]],
    ) -> None:
        """Fill the main window with the status line and editable settings.

        ``fields`` holds (key, label, value, optional); an optional field left
        empty means "off". ``on_save`` returns an error text, or None on success.
        ``on_preview`` shows what the setting with the given key controls, using the
        typed (unsaved) values, and returns a text for the message line.
        ``switches`` holds (label, currently on, toggle callback returning an error text).
        """
        frame = tk.Frame(self.root, padx=20, pady=16)
        frame.pack()
        tk.Label(frame, textvariable=self._status, font=(_FONT, 14, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 12)
        )
        entries: dict[str, tuple[tk.Entry, bool]] = {}
        for row, (key, label, value, optional) in enumerate(fields, start=1):
            tk.Label(frame, text=label, font=(_FONT, 10)).grid(row=row, column=0, sticky="w", pady=3)
            entry = tk.Entry(frame, width=8, font=(_FONT, 10), justify="right")
            entry.insert(0, "" if value is None else f"{value:g}")
            entry.grid(row=row, column=1, padx=(16, 0), pady=3)
            entries[key] = (entry, optional)
            tk.Button(frame, text="Preview", font=(_FONT, 9), command=lambda key=key: preview(key)).grid(
                row=row, column=2, padx=(8, 0), pady=3
            )

        def typed_values() -> dict[str, float | None] | None:
            try:
                return {key: _parse_number(entry.get(), optional) for key, (entry, optional) in entries.items()}
            except ValueError:
                self._message.set("Enter numbers only")
                return None

        def save() -> None:
            values = typed_values()
            if values is not None:
                self._message.set(on_save(values) or "Saved")

        def preview(key: str) -> None:
            values = typed_values()
            if values is not None:
                self._message.set(on_preview(key, values) or "")

        last = len(fields) + 1
        for label, enabled, on_toggle in switches:
            flag = tk.BooleanVar(value=enabled)

            def toggle(flag: tk.BooleanVar = flag, on_toggle: Callable[[bool], str | None] = on_toggle) -> None:
                error = on_toggle(flag.get())
                if error:
                    flag.set(not flag.get())
                self._message.set(error or "Saved")

            tk.Checkbutton(frame, text=label, font=(_FONT, 10), variable=flag, command=toggle).grid(
                row=last, column=0, columnspan=3, sticky="w", pady=(6, 0)
            )
            last += 1
        tk.Label(frame, textvariable=self._message, font=(_FONT, 9), fg="#555555").grid(
            row=last, column=0, columnspan=3, sticky="w", pady=(8, 0)
        )
        buttons = tk.Frame(frame)
        buttons.grid(row=last + 1, column=0, columnspan=3, sticky="e", pady=(8, 0))
        tk.Button(buttons, text="Save", width=10, command=save).pack(side=tk.LEFT, padx=(0, 8))
        tk.Button(buttons, text="Quit", width=10, command=self.root.destroy).pack(side=tk.LEFT)

    def show_badge(self, text: str, colour: str, animated: bool) -> None:
        """Keep a small timer in the bottom-right corner; an animated one has a moving frame."""
        if self._badge is None:
            self._create_badge()
        canvas = self._badge_canvas
        canvas.configure(bg=colour)
        canvas.itemconfigure("text", text=text)
        canvas.itemconfigure("frame", dash=_BADGE_DASH if animated else ())
        if animated and not self._badge_animated:
            self._badge_animated = True
            self._animate_badge()
        self._badge_animated = animated

    def hide_badge(self) -> None:
        self._badge_animated = False
        self._badge_canvas = None
        self._close("_badge")

    def _create_badge(self) -> None:
        window = self._popup(_BG_NOTIFY)
        canvas = tk.Canvas(window, width=_BADGE_WIDTH, height=_BADGE_HEIGHT, highlightthickness=0)
        canvas.pack()
        inset = _BADGE_FRAME // 2 + 1
        canvas.create_rectangle(
            inset, inset, _BADGE_WIDTH - inset, _BADGE_HEIGHT - inset, outline=_FG, width=_BADGE_FRAME, tags="frame"
        )
        canvas.create_text(
            _BADGE_WIDTH // 2, _BADGE_HEIGHT // 2, fill=_FG, font=(_FONT, 20, "bold"), tags="text"
        )
        self._badge, self._badge_canvas = window, canvas
        self._place(window, corner=True)

    def _animate_badge(self) -> None:
        if not self._badge_animated or self._badge_canvas is None:
            return
        self._badge_offset = (self._badge_offset + 2) % sum(_BADGE_DASH)
        self._badge_canvas.itemconfigure("frame", dashoffset=self._badge_offset)
        self.root.after(_BADGE_FRAME_MS, self._animate_badge)

    def notify(self, text: str, seconds: float) -> None:
        """Small popup in the bottom-right corner that goes away by itself."""
        self._close("_notification")
        window = self._popup(_BG_NOTIFY)
        label = tk.Label(window, text=text, bg=_BG_NOTIFY, fg=_FG, font=(_FONT, 11), padx=18, pady=14)
        label.pack()
        for widget in (window, label):
            widget.bind("<Button-1>", lambda _event: self._close("_notification"))
        self._place(window, corner=True)
        self._notification = window
        window.after(int(seconds * 1000), lambda: self._close_if("_notification", window))

    def warn(self, text: str) -> None:
        """Large centered popup that stays until dismissed."""
        self._close("_warning")
        window = self._popup(_BG_WARN)
        tk.Label(window, text=text, bg=_BG_WARN, fg=_FG, font=(_FONT, 20, "bold"), padx=48, pady=28).pack()
        tk.Button(
            window, text="OK", font=(_FONT, 12), width=12, command=lambda: self._close("_warning")
        ).pack(pady=(0, 24))
        self._place(window, corner=False)
        self._warning = window

    def hangup_prompt(
        self,
        text: str,
        seconds: float,
        extend_label: str,
        on_extend: Callable[[], None],
        on_keep: Callable[[], None],
        on_hangup: Callable[[], None],
    ) -> None:
        """Countdown popup; ``on_hangup`` runs when it reaches zero or on request."""
        self.close_prompt()
        self._close("_warning")
        window = self._popup(_BG_PROMPT)
        tk.Label(window, text=text, bg=_BG_PROMPT, fg=_FG, font=(_FONT, 18, "bold"), padx=48, pady=20).pack()
        counter = tk.Label(window, bg=_BG_PROMPT, fg=_FG, font=(_FONT, 34, "bold"))
        counter.pack()
        buttons = tk.Frame(window, bg=_BG_PROMPT)
        buttons.pack(pady=24, padx=24)

        def choose(callback: Callable[[], None]) -> Callable[[], None]:
            def run() -> None:
                self.close_prompt()
                callback()

            return run

        for label, callback in (
            (extend_label, on_extend),
            ("Keep this call", on_keep),
            ("Hang up now", on_hangup),
        ):
            tk.Button(buttons, text=label, font=(_FONT, 12), width=16, command=choose(callback)).pack(
                side=tk.LEFT, padx=6
            )
        self._place(window, corner=False)
        self._prompt = window

        def tick(remaining: int) -> None:
            if remaining <= 0:
                choose(on_hangup)()
                return
            counter.config(text=f"{remaining} s")
            self._countdown_job = self.root.after(1000, tick, remaining - 1)

        tick(int(seconds))

    def close_prompt(self) -> None:
        if self._countdown_job is not None:
            self.root.after_cancel(self._countdown_job)
            self._countdown_job = None
        self._close("_prompt")

    def close_all(self) -> None:
        self.close_prompt()
        self._close("_warning")
        self._close("_notification")
        self.hide_badge()

    def _popup(self, background: str) -> tk.Toplevel:
        window = tk.Toplevel(self.root)
        window.overrideredirect(True)
        window.attributes("-topmost", True)
        window.configure(bg=background)
        return window

    def _place(self, window: tk.Toplevel, corner: bool) -> None:
        window.update_idletasks()
        width, height = window.winfo_reqwidth(), window.winfo_reqheight()
        screen_w, screen_h = window.winfo_screenwidth(), window.winfo_screenheight()
        if corner:
            x, y = screen_w - width - _MARGIN, screen_h - height - _MARGIN * 3
        else:
            x, y = (screen_w - width) // 2, (screen_h - height) // 3
        window.geometry(f"+{x}+{y}")

    def _close(self, attribute: str) -> None:
        window = getattr(self, attribute)
        if window is not None:
            window.destroy()
            setattr(self, attribute, None)

    def _close_if(self, attribute: str, window: tk.Toplevel) -> None:
        if getattr(self, attribute) is window:
            self._close(attribute)
