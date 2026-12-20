import tkinter as tk
import pytest


@pytest.fixture(scope="session")
def tk_root():
    """Single session-scoped hidden Tk root to avoid Windows Tcl 8.6 multi-Tk teardown errors."""
    root = tk.Tk()
    root.withdraw()
    yield root
    try:
        root.update_idletasks()
        root.destroy()
    except Exception:
        pass
