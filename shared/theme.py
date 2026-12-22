from __future__ import annotations

import ctypes
import gc
import queue
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

COLORS = {
    "bg_app": "#f8fafc",
    "bg_navbar": "#ffffff",
    "bg_sidebar": "#0f172a",
    "bg_sidebar_hover": "#1e293b",
    "bg_card": "#ffffff",
    "bg_subtle": "#f1f5f9",
    "border": "#e2e8f0",
    "border_mint": "#a7f3d0",
    "primary": "#00bc7d",
    "primary_dark": "#059669",
    "primary_soft": "#ecfdf5",
    "info": "#2563eb",
    "info_soft": "#eff6ff",
    "warning": "#d97706",
    "warning_soft": "#fffbeb",
    "danger": "#dc2626",
    "danger_soft": "#fef2f2",
    "text": "#0f172a",
    "text_muted": "#64748b",
    "text_light": "#f8fafc",
}

FONTS = {
    "hero": ("Segoe UI", 17, "bold"),
    "title": ("Segoe UI", 14, "bold"),
    "h1": ("Segoe UI", 13, "bold"),
    "h2": ("Segoe UI", 11, "bold"),
    "body": ("Segoe UI", 10),
    "bold": ("Segoe UI", 10, "bold"),
    "small": ("Segoe UI", 9),
    "small_bold": ("Segoe UI", 9, "bold"),
    "mono": ("Consolas", 9),
}


def enable_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def center_window(win: tk.Misc, width: int, height: int) -> None:
    """Size and center a window, never shrinking below its requested content size."""
    win.update_idletasks()
    sw = win.winfo_screenwidth()
    sh = win.winfo_screenheight()
    final_w = min(max(1, sw - 40), max(int(width), int(win.winfo_reqwidth())))
    final_h = min(max(1, sh - 60), max(int(height), int(win.winfo_reqheight())))
    x = max(0, (sw - final_w) // 2)
    y = max(0, (sh - final_h) // 2)
    win.geometry(f"{final_w}x{final_h}+{x}+{y}")


def apply_ttk_theme(root: tk.Misc) -> None:
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    style.configure(".", font=FONTS["body"], background=COLORS["bg_app"], foreground=COLORS["text"])
    style.configure("TFrame", background=COLORS["bg_app"])
    style.configure("Card.TFrame", background=COLORS["bg_card"])
    style.configure("TLabel", background=COLORS["bg_app"], foreground=COLORS["text"])
    style.configure("Card.TLabel", background=COLORS["bg_card"], foreground=COLORS["text"])
    style.configure("Muted.TLabel", background=COLORS["bg_card"], foreground=COLORS["text_muted"], font=FONTS["small"])

    style.configure(
        "TEntry",
        padding=[8, 6],
        fieldbackground="#ffffff",
        bordercolor=COLORS["border"],
        lightcolor=COLORS["border"],
        darkcolor=COLORS["border"],
    )
    style.configure(
        "TCombobox",
        padding=[8, 5],
        fieldbackground="#ffffff",
        bordercolor=COLORS["border"],
    )

    style.configure(
        "TNotebook",
        background=COLORS["bg_app"],
        borderwidth=0,
        tabmargins=[0, 4, 0, 0],
    )
    style.configure(
        "TNotebook.Tab",
        font=FONTS["bold"],
        padding=[16, 9],
        background="#eef2f6",
        foreground=COLORS["text_muted"],
        borderwidth=0,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", COLORS["bg_card"]), ("active", "#e2e8f0")],
        foreground=[("selected", COLORS["primary_dark"]), ("active", COLORS["text"])],
    )

    style.configure(
        "Treeview",
        background=COLORS["bg_card"],
        fieldbackground=COLORS["bg_card"],
        foreground=COLORS["text"],
        rowheight=32,
        font=FONTS["small"],
        borderwidth=0,
    )
    style.configure(
        "Treeview.Heading",
        font=FONTS["small_bold"],
        background="#f1f5f9",
        foreground=COLORS["text"],
        padding=[8, 8],
        relief="flat",
    )
    style.map(
        "Treeview",
        background=[("selected", COLORS["primary_soft"])],
        foreground=[("selected", COLORS["primary_dark"])],
    )

    style.configure(
        "Primary.TButton",
        font=FONTS["bold"],
        padding=[14, 7],
        background=COLORS["primary"],
        foreground="#ffffff",
        borderwidth=0,
    )
    style.map(
        "Primary.TButton",
        background=[("active", COLORS["primary_dark"]), ("disabled", "#94a3b8")],
        foreground=[("active", "#ffffff")],
    )

    style.configure(
        "Danger.TButton",
        font=FONTS["bold"],
        padding=[12, 7],
        background=COLORS["danger"],
        foreground="#ffffff",
        borderwidth=0,
    )
    style.map("Danger.TButton", background=[("active", "#b91c1c")])

    style.configure(
        "Warn.TButton",
        font=FONTS["bold"],
        padding=[12, 7],
        background=COLORS["warning"],
        foreground="#ffffff",
        borderwidth=0,
    )
    style.map("Warn.TButton", background=[("active", "#b45309")])

    style.configure(
        "Info.TButton",
        font=FONTS["bold"],
        padding=[12, 7],
        background=COLORS["info"],
        foreground="#ffffff",
        borderwidth=0,
    )
    style.map("Info.TButton", background=[("active", "#1d4ed8")])

    style.configure(
        "Secondary.TButton",
        font=FONTS["body"],
        padding=[12, 7],
        background="#eef2f6",
        foreground=COLORS["text"],
        borderwidth=0,
    )
    style.map("Secondary.TButton", background=[("active", "#e2e8f0")])


def make_card(
    parent: tk.Misc,
    pad: int = 14,
    bg: str | None = None,
    border_color: str | None = None,
) -> tk.Frame:
    bg_color = bg or COLORS["bg_card"]
    bd_color = border_color or COLORS["border"]
    return tk.Frame(
        parent,
        bg=bg_color,
        highlightbackground=bd_color,
        highlightthickness=1,
        padx=pad,
        pady=pad,
    )


def make_badge(
    parent: tk.Misc,
    text: str,
    fg: str,
    bg: str,
    border_color: str | None = None,
    padx: int = 9,
    pady: int = 3,
) -> tk.Label:
    lbl = tk.Label(
        parent,
        text=text,
        fg=fg,
        bg=bg,
        font=FONTS["small_bold"],
        padx=padx,
        pady=pady,
    )
    if border_color:
        lbl.configure(highlightbackground=border_color, highlightthickness=1)
    return lbl


def make_pill_button(
    parent: tk.Misc,
    text: str,
    command: Callable[[], None],
    bg: str = "#ffffff",
    fg: str = COLORS["text"],
    active_bg: str = COLORS["bg_subtle"],
    border_color: str = COLORS["border"],
    font: tuple = FONTS["small_bold"],
    padx: int = 12,
    pady: int = 5,
) -> tk.Button:
    return tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=active_bg,
        activeforeground=fg,
        font=font,
        bd=0,
        relief="flat",
        highlightbackground=border_color,
        highlightthickness=1,
        padx=padx,
        pady=pady,
        cursor="hand2",
    )


class ScrollableFrame(tk.Frame):
    """Vertical scrollable container with dynamic inner width matching."""

    def __init__(self, parent: tk.Misc, bg: str | None = None, **kwargs) -> None:
        bg_color = bg or COLORS["bg_app"]
        super().__init__(parent, bg=bg_color, **kwargs)

        self.canvas = tk.Canvas(self, bg=bg_color, highlightthickness=0, bd=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg_color)

        self._win_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)

    def _on_inner_configure(self, _event=None) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event) -> None:
        self.canvas.itemconfigure(self._win_id, width=event.width)

    def _on_mousewheel(self, event) -> None:
        try:
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except tk.TclError:
            pass

    def _bind_wheel(self, _event=None) -> None:
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _unbind_wheel(self, _event=None) -> None:
        self.canvas.unbind_all("<MouseWheel>")

    def scroll_to_bottom(self) -> None:
        self.update_idletasks()
        self.canvas.yview_moveto(1.0)


def drain_queue_quiet(q: queue.Queue[Any]) -> None:
    """Drain queued items silently so bound closures can be released immediately."""
    while True:
        try:
            q.get_nowait()
        except queue.Empty:
            break


def bind_tk_lifecycle_cleanup(root: tk.Misc, app: Any = None) -> None:
    """Finalize app callbacks and Tk Variables on the Main thread during <Destroy>."""
    app_ref = [app]

    def _on_destroy(event: tk.Event) -> None:
        if event.widget is not root:
            return
        target = app_ref[0]
        app_ref[0] = None
        if target is not None:
            shutdown_fn = getattr(target, "shutdown", None)
            if callable(shutdown_fn):
                try:
                    shutdown_fn()
                except Exception:
                    pass
            for attr, val in list(vars(target).items()):
                if isinstance(val, tk.Variable):
                    setattr(target, attr, None)
        gc.collect()

    try:
        root.bind("<Destroy>", _on_destroy, add="+")
    except tk.TclError:
        pass
