"""Helpers shared by the File Wizard tools.

Nothing in here imports tkinter, so the core modules and their tests can run on
machines without a GUI toolkit.
"""

import queue


def parse_extensions(text):
    """Turn user input such as ".ppf, min ,.NC" into [".ppf", ".min", ".nc"].

    Blank entries are dropped, each entry gets a leading dot, and everything is
    lower-cased so comparisons are case-insensitive. Returns None when the text
    holds no extensions, which callers treat as "no filter".
    """
    if not text:
        return None
    extensions = []
    for raw in text.replace(";", ",").split(","):
        ext = raw.strip().lower()
        if not ext:
            continue
        if not ext.startswith("."):
            ext = "." + ext
        if ext not in extensions:
            extensions.append(ext)
    return extensions or None


def normalize_extensions(extensions):
    """Return a lower-cased frozenset of extensions, or None for "no filter"."""
    if not extensions:
        return None
    return frozenset(e.lower() if e.startswith(".") else "." + e.lower() for e in extensions)


def format_size(size_bytes):
    """Format a byte count the way the GUI shows it (KB below 1 MB, else MB/GB)."""
    size_kb = size_bytes / 1024
    if size_kb < 1024:
        return f"{size_kb:.1f} KB"
    size_mb = size_kb / 1024
    if size_mb < 1024:
        return f"{size_mb:.1f} MB"
    return f"{size_mb / 1024:.2f} GB"


class UiDispatcher:
    """Run callables on the Tk main thread.

    Tkinter is not thread-safe: worker threads must not touch widgets. Workers
    call ``dispatcher.call(fn, *args)``, which only puts the call on a queue;
    the main thread drains the queue on a timer via ``widget.after``.
    """

    def __init__(self, widget, interval_ms=50, max_per_tick=200):
        self._widget = widget
        self._queue = queue.Queue()
        self._interval_ms = interval_ms
        self._max_per_tick = max_per_tick
        self._widget.after(self._interval_ms, self._drain)

    def call(self, fn, *args, **kwargs):
        self._queue.put((fn, args, kwargs))

    def _drain(self):
        for _ in range(self._max_per_tick):
            try:
                fn, args, kwargs = self._queue.get_nowait()
            except queue.Empty:
                break
            try:
                fn(*args, **kwargs)
            except Exception:  # keep the pump alive even if one update fails
                import logging
                logging.getLogger(__name__).exception("UI update failed")
        try:
            self._widget.after(self._interval_ms, self._drain)
        except Exception:
            # The widget was destroyed (window closed); stop pumping.
            pass
