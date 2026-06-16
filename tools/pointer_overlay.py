"""On-screen overlay so you can *see* what the computer-use agent is doing.

When enabled (``LocalComputer(show_pointer=True)`` / ``main.py --show-pointer``)
this draws two always-on-top, click-through widgets:

  * a red **ring** that flashes at the exact screen point of every click / move /
    scroll / drag, and
  * a small **action log** in the top-left corner listing the most recent actions
    (``CLICK (x,y) left``, ``TYPE "hello"``, ``KEYPRESS enter`` ...).

Both windows are layered + ``WS_EX_TRANSPARENT`` so they never intercept the
mouse — the agent's real clicks pass straight through them.

Design notes:
  * Tk runs on its own daemon thread with a thread-safe queue; callers only ever
    call :meth:`show`, which just enqueues. All Tk calls stay on the Tk thread.
  * Everything is best-effort: if Tk or the Win32 calls are unavailable the
    overlay quietly disables itself and never breaks the agent.
  * Coordinates are absolute screen pixels. The host process is DPI-aware (it
    imports pyautogui, which calls SetProcessDPIAware), so Tk geometry and
    pyautogui share the same pixel space.
"""

from __future__ import annotations

import queue
import threading
import time

try:
    import tkinter as tk
except Exception:  # noqa: BLE001 - headless / no Tk
    tk = None


class PointerOverlay:
    """A click-through ring + action-log overlay driven from any thread."""

    def __init__(self, ring_ms: int = 700, hud_lines: int = 8):
        self._q: "queue.Queue" = queue.Queue()
        self._ring_ms = ring_ms
        self._hud_max = hud_lines
        self._available = tk is not None
        self._thread = None
        self._root = None
        self._marker = None
        self._marker_size = 64
        self._marker_hide_at = 0.0
        self._hud_label = None
        self._hud = []

    # -- public API (any thread) ------------------------------------------------
    def start(self) -> bool:
        if not self._available:
            return False
        self._thread = threading.Thread(target=self._run, name="pointer-overlay", daemon=True)
        self._thread.start()
        return True

    def show(self, action: str, x=None, y=None, detail: str = "") -> None:
        """Flash a marker at (x, y) (absolute screen px) and log the action."""
        if self._available:
            self._q.put((action, x, y, detail))

    # -- Tk thread --------------------------------------------------------------
    def _run(self) -> None:
        try:
            self._root = tk.Tk()
            self._root.withdraw()
            self._build_marker()
            self._build_hud()
            self._root.after(30, self._poll)
            self._root.mainloop()
        except Exception:  # noqa: BLE001 - disable on any Tk failure
            self._available = False

    def _build_marker(self) -> None:
        s = self._marker_size
        m = tk.Toplevel(self._root)
        m.overrideredirect(True)
        m.attributes("-topmost", True)
        try:
            m.attributes("-transparentcolor", "black")
            bg = "black"
        except Exception:  # noqa: BLE001
            m.attributes("-alpha", 0.6)
            bg = "#000000"
        m.config(bg=bg)
        c = tk.Canvas(m, width=s, height=s, bg=bg, highlightthickness=0)
        c.pack()
        c.create_oval(5, 5, s - 5, s - 5, outline="#ff3b30", width=4)
        c.create_oval(s // 2 - 4, s // 2 - 4, s // 2 + 4, s // 2 + 4, fill="#ff3b30", outline="")
        m.withdraw()
        self._marker = m
        self._make_clickthrough(m)

    def _build_hud(self) -> None:
        h = tk.Toplevel(self._root)
        h.overrideredirect(True)
        h.attributes("-topmost", True)
        h.attributes("-alpha", 0.85)
        h.config(bg="#11151c")
        self._hud_label = tk.Label(
            h, text="  CUA pointer overlay ready  ", justify="left", anchor="w",
            bg="#11151c", fg="#e6edf3", font=("Consolas", 11), padx=10, pady=8,
        )
        self._hud_label.pack(fill="both")
        h.geometry("+24+24")
        self._make_clickthrough(h)

    @staticmethod
    def _make_clickthrough(win) -> None:
        try:
            import ctypes

            win.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
            GWL_EXSTYLE = -20
            WS_EX_LAYERED = 0x00080000
            WS_EX_TRANSPARENT = 0x00000020
            WS_EX_TOOLWINDOW = 0x00000080
            WS_EX_NOACTIVATE = 0x08000000
            style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            ctypes.windll.user32.SetWindowLongW(
                hwnd, GWL_EXSTYLE,
                style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
            )
        except Exception:  # noqa: BLE001
            pass

    def _poll(self) -> None:
        try:
            drained = 0
            while drained < 100:
                try:
                    action, x, y, detail = self._q.get_nowait()
                except queue.Empty:
                    break
                drained += 1
                self._render(action, x, y, detail)
            if self._marker_hide_at and time.time() >= self._marker_hide_at:
                self._marker.withdraw()
                self._marker_hide_at = 0.0
        except Exception:  # noqa: BLE001
            pass
        if self._root is not None:
            self._root.after(30, self._poll)

    def _render(self, action: str, x, y, detail: str) -> None:
        loc = f"({int(x)},{int(y)})" if x is not None and y is not None else ""
        line = f"{action.upper():9} {loc} {detail}".rstrip()
        self._hud.append(line)
        self._hud = self._hud[-self._hud_max:]
        self._hud_label.config(text="\n".join(self._hud) + "  ")
        if x is not None and y is not None:
            s = self._marker_size
            self._marker.geometry(f"{s}x{s}+{int(x - s / 2)}+{int(y - s / 2)}")
            self._marker.deiconify()
            self._marker.lift()
            self._marker_hide_at = time.time() + self._ring_ms / 1000.0


if __name__ == "__main__":  # quick visual smoke test: flash a few rings
    import math

    ov = PointerOverlay()
    if not ov.start():
        raise SystemExit("Tk not available — overlay disabled.")
    time.sleep(0.5)
    cx, cy = 700, 500
    for i in range(8):
        ang = i / 8 * 2 * math.pi
        x = int(cx + 220 * math.cos(ang))
        y = int(cy + 180 * math.sin(ang))
        ov.show("click", x, y, "left" if i % 2 == 0 else "right")
        time.sleep(0.45)
    ov.show("type", None, None, '"hello world"')
    time.sleep(0.3)
    ov.show("keypress", None, None, "enter")
    time.sleep(1.2)
    print("pointer_overlay smoke test OK")
