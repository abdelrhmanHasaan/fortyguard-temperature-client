"""Run a child process and stream its output into a Tk text pane.

Used only by the API and Tests tabs, and only ever with ``--dry-run`` or the
unit-test runner. The child's environment has ``FORTYGUARD_API_KEY`` removed
before it starts, so a harness mistake cannot become a live request.

``tkinter`` is imported only for type checking, so this module - and therefore
``child_env`` - can be imported and tested on a machine without Tk.
"""
from __future__ import annotations

import os
import queue
import subprocess
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Mapping, Optional, Sequence

if TYPE_CHECKING:  # pragma: no cover - typing only
    import tkinter as tk

#: Set in the child environment to this value, so the app can prove at a glance
#: that it is not holding a key.
KEY_ENV = "FORTYGUARD_API_KEY"

NORMAL = "normal"
DISABLED = "disabled"
END = "end"


def child_env(base: Optional[Mapping[str, str]] = None) -> dict:
    """A copy of the environment with the API key removed."""
    env = dict(os.environ if base is None else base)
    env.pop(KEY_ENV, None)
    return env


class OutputPump:
    """One child process at a time, output appended to a Tk text widget."""

    def __init__(
        self,
        text: "tk.Text",
        *,
        on_start: Optional[Callable[[], None]] = None,
        on_finish: Optional[Callable[[int], None]] = None,
    ) -> None:
        self._text = text
        self._on_start = on_start
        self._on_finish = on_finish
        self._queue: "queue.Queue[tuple[str, object]]" = queue.Queue()
        self._thread: Optional[threading.Thread] = None
        self._proc: Optional[subprocess.Popen] = None
        self._polling = False

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def clear(self) -> None:
        self._text.configure(state=NORMAL)
        self._text.delete("1.0", END)
        self._text.configure(state=DISABLED)

    def append(self, line: str) -> None:
        self._text.configure(state=NORMAL)
        self._text.insert(END, line)
        self._text.see(END)
        self._text.configure(state=DISABLED)

    def start(self, argv: Sequence[str], cwd: Path) -> bool:
        """Launch ``argv``. Returns False when a run is already in flight."""
        if self.running:
            return False
        self.clear()
        self._queue = queue.Queue()
        if self._on_start is not None:
            self._on_start()
        self._thread = threading.Thread(
            target=self._worker, args=(list(argv), Path(cwd)), daemon=True
        )
        self._thread.start()
        if not self._polling:
            self._polling = True
            self._text.after(80, self._drain)
        return True

    def _worker(self, argv: list[str], cwd: Path) -> None:
        self._queue.put(("line", f"$ {' '.join(argv)}\n"))
        self._queue.put(("line", f"  {KEY_ENV} removed from the child environment\n\n"))
        try:
            self._proc = subprocess.Popen(
                argv,
                cwd=str(cwd),
                env=child_env(),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
        except OSError as exc:
            self._queue.put(("line", f"could not start the process: {exc}\n"))
            self._queue.put(("done", 127))
            return

        assert self._proc.stdout is not None
        for line in self._proc.stdout:
            self._queue.put(("line", line))
        self._queue.put(("done", self._proc.wait()))

    def _drain(self) -> None:
        finished = False
        code = 0
        while True:
            try:
                kind, payload = self._queue.get_nowait()
            except queue.Empty:
                break
            if kind == "line":
                self.append(str(payload))
            elif kind == "done":
                finished = True
                code = int(payload)  # type: ignore[arg-type]
        if finished:
            self._polling = False
            self.append(f"\n[exit {code}]\n")
            if self._on_finish is not None:
                self._on_finish(code)
            return
        self._text.after(80, self._drain)
