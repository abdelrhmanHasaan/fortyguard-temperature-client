"""A read-only Tkinter reader for the FortyGuard product evaluation.

Launch from the repository root::

    python -m gui

Nothing in this package sends an API request. The API and Tests tabs invoke the
repository's own self-test harness with ``--dry-run``, which prints the request
bodies and prices and sends nothing, and they strip ``FORTYGUARD_API_KEY`` from
the child environment first.
"""

__all__ = ["app", "data", "runner", "tabs"]
__version__ = "0.1.0"
