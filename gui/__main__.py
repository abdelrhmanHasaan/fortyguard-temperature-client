"""Entry point: ``python -m gui``.

``python -m gui --selftest`` builds the whole widget tree, reports what it
found, and exits without entering the event loop. That is the check to run on a
machine with a display, and it is also what CI can run under Xvfb.
"""
from __future__ import annotations

import sys
from typing import Optional, Sequence

MISSING_TK = (
    "tkinter is not available in this Python installation, so the window cannot "
    "open. On Debian or Ubuntu install it with:  sudo apt install python3-tk\n"
    "The rest of the repository does not need it: the tests run with\n"
    "    python -m unittest discover -s tests"
)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    try:
        import tkinter as tk
    except ModuleNotFoundError:
        print(MISSING_TK, file=sys.stderr)
        return 2

    from .app import FeedbackApp

    root = tk.Tk()
    try:
        app = FeedbackApp(root)
    except Exception:
        root.destroy()
        raise

    if "--selftest" in args:
        root.update_idletasks()
        tabs = app.notebook.tabs()
        names = [app.notebook.tab(tab, "text") for tab in tabs]
        print(f"built {len(tabs)} tabs: {', '.join(names)}")
        print(f"defects loaded: {app.evaluation.total}")
        print(f"defect rows in the table: {len(app.tabs['defects']._tree.get_children())}")
        print(f"endpoint rows: {len(app.tabs['api']._tree.get_children())}")
        root.destroy()
        return 0

    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
