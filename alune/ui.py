"""
Modern sidebar-based Tkinter UI for Alune, inspired by OK-WW's clean dark layout.
"""

from collections.abc import Callable
import queue
from tkinter import scrolledtext
from tkinter import ttk
import tkinter as tk
from typing import Any

from alune.config import AluneConfig
from alune.images import Trait

_BG_BASE = "#0d1117"
_BG_SIDEBAR = "#11161f"
_BG_HEADER = "#131922"
_BG_CARD = "#161c26"
_BG_CARD_ALT = "#1c2330"
_BG_INPUT = "#0d1219"
_BORDER = "#252e3d"
_TEXT = "#e6edf3"
_TEXT_MUTED = "#8b949e"
_ACCENT_BLUE = "#1d7afc"
_ACCENT_BLUE_HOVER = "#1565d8"
_ACCENT_NAV = "#18283e"
_GOLD = "#e5c07b"
_GREEN = "#2ea043"
_RED = "#da3633"
_RED_HOVER = "#b62324"


class ToggleSwitch(tk.Canvas):  # pylint: disable=too-many-ancestors
    """Custom pill toggle switch matching modern desktop UIs."""

    def __init__(self, parent: tk.Widget, variable: tk.BooleanVar, command: Callable[[], None] | None = None):
        super().__init__(parent, width=42, height=22, bg=_BG_CARD, highlightthickness=0, cursor="hand2")
        self._var = variable
        self._command = command
        self.bind("<Button-1>", self._toggle)
        self._var.trace_add("write", lambda *_a: self._draw())
        self._draw()

    def _toggle(self, _event=None):
        self._var.set(not self._var.get())
        if self._command is not None:
            self._command()

    def _draw(self):
        self.delete("all")
        on = self._var.get()
        track_color = _ACCENT_BLUE if on else "#303846"
        self.create_oval(1, 1, 21, 21, fill=track_color, outline=track_color)
        self.create_oval(21, 1, 41, 21, fill=track_color, outline=track_color)
        self.create_rectangle(11, 1, 31, 21, fill=track_color, outline=track_color)
        knob_x = 23 if on else 3
        self.create_oval(knob_x, 3, knob_x + 16, 19, fill="#ffffff", outline="#ffffff")


class AluneUI:  # pylint: disable=too-many-instance-attributes,attribute-defined-outside-init
    """
    Sidebar-navigated dark desktop UI for Alune with live logs, trait selector, and full settings.
    """

    def __init__(  # pylint: disable=too-many-arguments
        self,
        config: AluneConfig,
        version: str,
        on_pause_toggle: Callable[[], None],
        on_stop: Callable[[], None],
        on_surrender_toggle: Callable[[bool], None] | None = None,
        on_traits_changed: Callable[[list[Trait]], list[Trait]] | None = None,
        on_settings_saved: Callable[[dict[str, Any]], None] | None = None,
    ):
        self._config = config
        self._version = version
        self._on_pause_toggle = on_pause_toggle
        self._on_stop = on_stop
        self._on_surrender_toggle = on_surrender_toggle
        self._on_traits_changed = on_traits_changed
        self._on_settings_saved = on_settings_saved
        self._selected_traits: list[Trait] = list(config.get_traits())
        self._queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self._stopping = False
        self._icon_refs: list[tk.PhotoImage] = []
        self._preview_icons: list[tk.PhotoImage] = []
        self._nav_buttons: dict[str, tk.Button] = {}
        self._views: dict[str, tk.Frame] = {}

        self.root = tk.Tk()
        self.root.title(f"Alune  v{version}")
        self.root.geometry("980x640")
        self.root.minsize(820, 520)
        self.root.configure(bg=_BG_BASE)
        self.root.protocol("WM_DELETE_WINDOW", self._handle_stop)

        self._status_var = tk.StringVar(value="● Running")
        self._games_var = tk.StringVar(value="Games: 0")
        self._surrender_var = tk.BooleanVar(value=config.should_surrender())
        self._save_feedback_var = tk.StringVar(value="")

        self._init_settings_vars()
        self._configure_styles()
        self._build_layout()
        self._refresh_trait_preview()
        self._switch_view("dashboard")
        self.root.after(100, self._process_queue)

    def _init_settings_vars(self):
        adb_cfg = self._config.get_adb_config()
        self._var_log_level = tk.StringVar(value=self._config.get_log_level())
        self._var_game_mode = tk.StringVar(value=self._config.get_game_mode())
        self._var_queue_timeout = tk.StringVar(value=str(self._config.get_queue_timeout()))
        self._var_surrender_delay = tk.StringVar(value=str(self._config.get_raw_surrender_delay()))
        self._var_buy_xp = tk.IntVar(value=int(self._config.get_chance_to_buy_xp()))
        self._var_screen_record = tk.BooleanVar(value=self._config.should_use_screen_record())
        self._var_adb_host = tk.StringVar(value=str(adb_cfg.get("host", "localhost")))
        self._var_adb_port = tk.StringVar(value=str(adb_cfg.get("port", 5555)))
        self._var_adb_prefer_usb = tk.BooleanVar(value=bool(adb_cfg.get("prefer_usb", False)))
        self._var_adb_serial = tk.StringVar(
            value="" if adb_cfg.get("serial_port") is None else str(adb_cfg["serial_port"])
        )
        self._var_adb_tcp_fallback = tk.BooleanVar(value=bool(adb_cfg.get("tcp_fallback", True)))

    def _configure_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(
            "Dark.TCombobox",
            fieldbackground=_BG_INPUT,
            background=_BG_CARD_ALT,
            foreground=_TEXT,
            bordercolor=_BORDER,
            arrowcolor=_TEXT,
        )
        style.configure("TScrollbar", background=_BG_CARD_ALT, troughcolor=_BG_INPUT, bordercolor=_BG_BASE)

    def _build_layout(self):
        self._build_header()

        body = tk.Frame(self.root, bg=_BG_BASE)
        body.pack(fill=tk.BOTH, expand=True)

        self._build_sidebar(body)

        self._content_area = tk.Frame(body, bg=_BG_BASE, padx=16, pady=14)
        self._content_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._views["dashboard"] = self._build_dashboard_view(self._content_area)
        self._views["logs"] = self._build_logs_view(self._content_area)
        self._views["traits"] = self._build_traits_view(self._content_area)
        self._views["settings"] = self._build_settings_view(self._content_area)

    def _build_header(self):
        header = tk.Frame(self.root, bg=_BG_HEADER, height=54, padx=16, pady=10)
        header.pack(fill=tk.X)
        header.pack_propagate(False)

        left = tk.Frame(header, bg=_BG_HEADER)
        left.pack(side=tk.LEFT)

        tk.Label(left, text="ALUNE", bg=_BG_HEADER, fg=_TEXT, font=("Segoe UI", 13, "bold")).pack(side=tk.LEFT)
        tk.Label(
            left,
            text=f"v{self._version}",
            bg=_BG_CARD_ALT,
            fg=_TEXT_MUTED,
            padx=8,
            pady=2,
            font=("Segoe UI", 8, "bold"),
        ).pack(side=tk.LEFT, padx=(10, 12))

        self._status_lbl = tk.Label(
            left,
            textvariable=self._status_var,
            bg=_BG_CARD,
            fg=_GREEN,
            padx=10,
            pady=3,
            font=("Segoe UI", 9, "bold"),
        )
        self._status_lbl.pack(side=tk.LEFT, padx=(0, 8))

        tk.Label(
            left,
            textvariable=self._games_var,
            bg=_BG_CARD,
            fg=_GOLD,
            padx=10,
            pady=3,
            font=("Segoe UI", 9, "bold"),
        ).pack(side=tk.LEFT)

        right = tk.Frame(header, bg=_BG_HEADER)
        right.pack(side=tk.RIGHT)

        self._pause_btn = tk.Button(
            right,
            text="Pause  (Alt+P)",
            command=self._handle_pause,
            bg=_ACCENT_BLUE,
            fg="#ffffff",
            activebackground=_ACCENT_BLUE_HOVER,
            activeforeground="#ffffff",
            relief=tk.FLAT,
            padx=14,
            pady=5,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self._pause_btn.pack(side=tk.LEFT, padx=(0, 8))

        self._stop_btn = tk.Button(
            right,
            text="Stop",
            command=self._handle_stop,
            bg=_RED,
            fg="#ffffff",
            activebackground=_RED_HOVER,
            activeforeground="#ffffff",
            relief=tk.FLAT,
            padx=14,
            pady=5,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self._stop_btn.pack(side=tk.LEFT)

        tk.Frame(self.root, bg=_BORDER, height=1).pack(fill=tk.X)

    def _build_sidebar(self, parent: tk.Frame):
        sidebar = tk.Frame(parent, bg=_BG_SIDEBAR, width=185, pady=12)
        sidebar.pack(side=tk.LEFT, fill=tk.Y)
        sidebar.pack_propagate(False)

        self._add_nav_section(sidebar, "RUN")
        self._add_nav_item(sidebar, "dashboard", "  Dashboard")
        self._add_nav_item(sidebar, "logs", "  Live Logs")

        self._add_nav_section(sidebar, "GAME")
        self._add_nav_item(sidebar, "traits", "  Traits (Set 19)")

        spacer = tk.Frame(sidebar, bg=_BG_SIDEBAR)
        spacer.pack(fill=tk.BOTH, expand=True)

        tk.Frame(sidebar, bg=_BORDER, height=1).pack(fill=tk.X, padx=12, pady=6)
        self._add_nav_item(sidebar, "settings", "  Settings")

        tk.Frame(parent, bg=_BORDER, width=1).pack(side=tk.LEFT, fill=tk.Y)

    def _add_nav_section(self, parent: tk.Frame, title: str):
        tk.Label(
            parent,
            text=title,
            bg=_BG_SIDEBAR,
            fg=_TEXT_MUTED,
            anchor=tk.W,
            padx=16,
            pady=6,
            font=("Segoe UI", 8, "bold"),
        ).pack(fill=tk.X, pady=(6, 2))

    def _add_nav_item(self, parent: tk.Frame, key: str, label: str):
        btn = tk.Button(
            parent,
            text=label,
            command=lambda k=key: self._switch_view(k),
            bg=_BG_SIDEBAR,
            fg=_TEXT_MUTED,
            activebackground=_ACCENT_NAV,
            activeforeground=_TEXT,
            anchor=tk.W,
            relief=tk.FLAT,
            padx=14,
            pady=8,
            font=("Segoe UI", 10),
            cursor="hand2",
        )
        btn.pack(fill=tk.X, padx=8, pady=2)
        self._nav_buttons[key] = btn

    def _switch_view(self, key: str):
        for frame in self._views.values():
            frame.pack_forget()
        self._views[key].pack(fill=tk.BOTH, expand=True)

        for k, btn in self._nav_buttons.items():
            if k == key:
                btn.configure(bg=_ACCENT_NAV, fg=_TEXT, font=("Segoe UI", 10, "bold"))
            else:
                btn.configure(bg=_BG_SIDEBAR, fg=_TEXT_MUTED, font=("Segoe UI", 10))

    def _create_card(self, parent: tk.Frame, title: str) -> tk.Frame:
        card = tk.Frame(
            parent,
            bg=_BG_CARD,
            padx=16,
            pady=14,
            highlightbackground=_BORDER,
            highlightthickness=1,
        )
        tk.Label(card, text=title, bg=_BG_CARD, fg=_TEXT, font=("Segoe UI", 11, "bold")).pack(anchor=tk.W, pady=(0, 10))
        return card

    def _add_toggle_row(  # pylint: disable=too-many-arguments
        self,
        parent: tk.Frame,
        title: str,
        subtitle: str,
        variable: tk.BooleanVar,
        command: Callable[[], None] | None = None,
    ):
        row = tk.Frame(parent, bg=_BG_CARD, pady=8)
        row.pack(fill=tk.X)

        text_col = tk.Frame(row, bg=_BG_CARD)
        text_col.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 12))
        tk.Label(text_col, text=title, bg=_BG_CARD, fg=_TEXT, font=("Segoe UI", 10, "bold")).pack(anchor=tk.W)
        tk.Label(text_col, text=subtitle, bg=_BG_CARD, fg=_TEXT_MUTED, font=("Segoe UI", 8)).pack(anchor=tk.W)

        ToggleSwitch(row, variable, command=command).pack(side=tk.RIGHT)
        tk.Frame(parent, bg=_BORDER, height=1).pack(fill=tk.X)

    def _build_dashboard_view(self, parent: tk.Frame) -> tk.Frame:
        view = tk.Frame(parent, bg=_BG_BASE)

        cols = tk.Frame(view, bg=_BG_BASE)
        cols.pack(fill=tk.BOTH, expand=True)
        cols.columnconfigure(0, weight=1)
        cols.columnconfigure(1, weight=1)
        cols.rowconfigure(0, weight=1)

        left_card = self._create_card(cols, "Quick Controls")
        left_card.grid(row=0, column=0, sticky=tk.NSEW, padx=(0, 8))

        self._add_toggle_row(
            left_card,
            "Early Surrender (3-5)",
            "Automatically surrender at stage 3-5 for faster pass XP",
            self._surrender_var,
            command=self._handle_surrender_toggle,
        )
        self._add_toggle_row(
            left_card,
            "Screen Recording",
            "Use live H.264 stream (restart required)",
            self._var_screen_record,
            command=self._save_settings,
        )
        self._add_toggle_row(
            left_card,
            "Prefer USB ADB",
            "Connect via USB before TCP (restart required)",
            self._var_adb_prefer_usb,
            command=self._save_settings,
        )

        traits_box = tk.Frame(left_card, bg=_BG_CARD, pady=12)
        traits_box.pack(fill=tk.X)
        header_row = tk.Frame(traits_box, bg=_BG_CARD)
        header_row.pack(fill=tk.X, pady=(0, 6))
        self._traits_count_lbl = tk.Label(
            header_row,
            text=f"Selected Traits ({len(self._selected_traits)})",
            bg=_BG_CARD,
            fg=_TEXT,
            font=("Segoe UI", 10, "bold"),
        )
        self._traits_count_lbl.pack(side=tk.LEFT)
        tk.Button(
            header_row,
            text="Edit Traits",
            command=lambda: self._switch_view("traits"),
            bg=_BG_CARD_ALT,
            fg=_ACCENT_BLUE,
            activebackground=_BORDER,
            activeforeground=_TEXT,
            relief=tk.FLAT,
            padx=10,
            pady=2,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        ).pack(side=tk.RIGHT)

        self._trait_preview_frame = tk.Frame(traits_box, bg=_BG_CARD)
        self._trait_preview_frame.pack(fill=tk.X)

        right_card = self._create_card(cols, "Recent Activity")
        right_card.grid(row=0, column=1, sticky=tk.NSEW, padx=(8, 0))

        self._dash_log_text = scrolledtext.ScrolledText(
            right_card,
            state=tk.DISABLED,
            wrap=tk.WORD,
            bg=_BG_INPUT,
            fg=_TEXT,
            relief=tk.FLAT,
            padx=10,
            pady=8,
            font=("Consolas", 9),
        )
        self._dash_log_text.pack(fill=tk.BOTH, expand=True)
        self._configure_log_tags(self._dash_log_text)
        return view

    def _build_logs_view(self, parent: tk.Frame) -> tk.Frame:
        view = tk.Frame(parent, bg=_BG_BASE)

        top = tk.Frame(view, bg=_BG_BASE)
        top.pack(fill=tk.X, pady=(0, 10))
        tk.Label(top, text="Live Logs", bg=_BG_BASE, fg=_TEXT, font=("Segoe UI", 13, "bold")).pack(side=tk.LEFT)
        tk.Button(
            top,
            text="Clear Logs",
            command=self._clear_logs,
            bg=_BG_CARD_ALT,
            fg=_TEXT_MUTED,
            activebackground=_BORDER,
            activeforeground=_TEXT,
            relief=tk.FLAT,
            padx=12,
            pady=4,
            font=("Segoe UI", 9),
            cursor="hand2",
        ).pack(side=tk.RIGHT)

        card = tk.Frame(view, bg=_BG_CARD, padx=2, pady=2, highlightbackground=_BORDER, highlightthickness=1)
        card.pack(fill=tk.BOTH, expand=True)

        self._log_text = scrolledtext.ScrolledText(
            card,
            state=tk.DISABLED,
            wrap=tk.WORD,
            bg=_BG_INPUT,
            fg=_TEXT,
            relief=tk.FLAT,
            padx=10,
            pady=8,
            font=("Consolas", 9),
        )
        self._log_text.pack(fill=tk.BOTH, expand=True)
        self._configure_log_tags(self._log_text)
        return view

    def _build_traits_view(self, parent: tk.Frame) -> tk.Frame:  # pylint: disable=too-many-locals,too-many-statements
        view = tk.Frame(parent, bg=_BG_BASE)

        top = tk.Frame(view, bg=_BG_BASE)
        top.pack(fill=tk.X, pady=(0, 10))
        tk.Label(top, text="Trait Selector", bg=_BG_BASE, fg=_TEXT, font=("Segoe UI", 13, "bold")).pack(side=tk.LEFT)

        selected_count_var = tk.StringVar(value=f"{len(self._selected_traits)} / {len(Trait)} selected")
        tk.Label(
            top,
            textvariable=selected_count_var,
            bg=_BG_CARD_ALT,
            fg=_GOLD,
            padx=10,
            pady=3,
            font=("Segoe UI", 9, "bold"),
        ).pack(side=tk.LEFT, padx=(12, 0))

        search_frame = tk.Frame(top, bg=_BG_BASE)
        search_frame.pack(side=tk.RIGHT)
        search_var = tk.StringVar()
        search_entry = tk.Entry(
            search_frame,
            textvariable=search_var,
            bg=_BG_INPUT,
            fg=_TEXT,
            insertbackground=_TEXT,
            relief=tk.FLAT,
            highlightbackground=_BORDER,
            highlightthickness=1,
            width=22,
            font=("Segoe UI", 9),
        )
        search_entry.pack(side=tk.LEFT, ipady=4)
        search_entry.bind("<Escape>", lambda _e: search_var.set(""))
        tk.Button(
            search_frame,
            text="×",
            command=lambda: search_var.set(""),
            bg=_BG_CARD_ALT,
            fg=_TEXT_MUTED,
            activebackground=_BORDER,
            activeforeground=_TEXT,
            relief=tk.FLAT,
            padx=8,
            pady=3,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        ).pack(side=tk.LEFT, padx=(4, 0))

        card = tk.Frame(view, bg=_BG_CARD, highlightbackground=_BORDER, highlightthickness=1)
        card.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(card, bg=_BG_CARD, highlightthickness=0)
        scrollbar = ttk.Scrollbar(card, orient=tk.VERTICAL, command=canvas.yview)
        inner = tk.Frame(canvas, bg=_BG_CARD, padx=12, pady=10)
        window_id = canvas.create_window((0, 0), window=inner, anchor=tk.NW)
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window_id, width=e.width))
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def on_mousewheel(event):
            delta = -1 if event.num == 4 or getattr(event, "delta", 0) > 0 else 1
            canvas.yview_scroll(delta, "units")

        for widget in (canvas, inner):
            widget.bind("<MouseWheel>", on_mousewheel)
            widget.bind("<Button-4>", on_mousewheel)
            widget.bind("<Button-5>", on_mousewheel)

        selected_set = set(self._selected_traits)
        trait_vars: dict[Trait, tk.BooleanVar] = {}
        set_widgets: list[tuple[tk.Label, tk.Frame, list[tuple[Trait, tk.Checkbutton]]]] = []

        def update_count(*_args):
            count = sum(1 for v in trait_vars.values() if v.get())
            selected_count_var.set(f"{count} / {len(trait_vars)} selected")

        for set_name, set_traits in Trait.get_traits_by_set().items():
            set_label = tk.Label(
                inner,
                text=f"{set_name}  ({len(set_traits)})",
                bg=_BG_CARD_ALT,
                fg=_GOLD,
                anchor=tk.W,
                padx=10,
                pady=6,
                font=("Segoe UI", 10, "bold"),
            )
            set_label.pack(fill=tk.X, pady=(2, 8))

            grid_frame = tk.Frame(inner, bg=_BG_CARD)
            grid_frame.pack(fill=tk.X, pady=(0, 10))
            for col in range(3):
                grid_frame.columnconfigure(col, weight=1, uniform="trait_col")
            items: list[tuple[Trait, tk.Checkbutton]] = []

            for idx, trait in enumerate(set_traits):
                var = tk.BooleanVar(value=trait in selected_set)
                var.trace_add("write", update_count)
                try:
                    icon = tk.PhotoImage(file=str(trait))
                    self._icon_refs.append(icon)
                except tk.TclError:
                    icon = None

                chk = tk.Checkbutton(
                    grid_frame,
                    text=f"  {trait.name.lower()}",
                    image=icon,
                    compound=tk.LEFT,
                    variable=var,
                    bg=_BG_CARD_ALT if var.get() else _BG_CARD,
                    fg=_TEXT,
                    selectcolor=_BG_INPUT,
                    activebackground=_BG_CARD_ALT,
                    activeforeground="#ffffff",
                    anchor=tk.W,
                    padx=8,
                    pady=5,
                    font=("Segoe UI", 9),
                    cursor="hand2",
                )
                chk.bind("<MouseWheel>", on_mousewheel)
                chk.bind("<Button-4>", on_mousewheel)
                chk.bind("<Button-5>", on_mousewheel)
                var.trace_add("write", lambda *_a, c=chk, v=var: c.configure(bg=_BG_CARD_ALT if v.get() else _BG_CARD))
                chk.grid(row=idx // 3, column=idx % 3, sticky=tk.EW, padx=4, pady=3)
                trait_vars[trait] = var
                items.append((trait, chk))

            set_widgets.append((set_label, grid_frame, items))

        def filter_traits(*_args):
            query = search_var.get().strip().lower()
            for set_label, grid_frame, items in set_widgets:
                set_label.pack_forget()
                grid_frame.pack_forget()
                for _t, chk in items:
                    chk.grid_forget()
                matching = [(t, chk) for t, chk in items if not query or query in t.name.lower()]
                if matching:
                    set_label.pack(fill=tk.X, pady=(2, 8))
                    grid_frame.pack(fill=tk.X, pady=(0, 10))
                    for idx, (_t, chk) in enumerate(matching):
                        chk.grid(row=idx // 3, column=idx % 3, sticky=tk.EW, padx=4, pady=3)

        search_var.trace_add("write", filter_traits)

        footer = tk.Frame(view, bg=_BG_BASE, pady=10)
        footer.pack(fill=tk.X)
        feedback_lbl = tk.Label(footer, text="", bg=_BG_BASE, fg=_GREEN, font=("Segoe UI", 9, "bold"))
        feedback_lbl.pack(side=tk.LEFT)

        def save_traits():
            chosen = [t for t, v in trait_vars.items() if v.get()]
            if self._on_traits_changed is not None:
                chosen = self._on_traits_changed(chosen)
            self._selected_traits = list(chosen)
            self._traits_count_lbl.configure(text=f"Selected Traits ({len(self._selected_traits)})")
            self._refresh_trait_preview()
            feedback_lbl.configure(text="Traits saved!")
            self.root.after(2500, lambda: feedback_lbl.configure(text=""))

        tk.Button(
            footer,
            text="Save Traits",
            command=save_traits,
            bg=_ACCENT_BLUE,
            fg="#ffffff",
            activebackground=_ACCENT_BLUE_HOVER,
            relief=tk.FLAT,
            padx=16,
            pady=6,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        ).pack(side=tk.RIGHT)
        tk.Button(
            footer,
            text="Clear All",
            command=lambda: [v.set(False) for v in trait_vars.values()],
            bg=_BG_CARD_ALT,
            fg=_TEXT_MUTED,
            relief=tk.FLAT,
            padx=12,
            pady=6,
            font=("Segoe UI", 9),
            cursor="hand2",
        ).pack(side=tk.RIGHT, padx=(0, 8))
        tk.Button(
            footer,
            text="Select All",
            command=lambda: [v.set(True) for v in trait_vars.values()],
            bg=_BG_CARD_ALT,
            fg=_TEXT,
            relief=tk.FLAT,
            padx=12,
            pady=6,
            font=("Segoe UI", 9),
            cursor="hand2",
        ).pack(side=tk.RIGHT, padx=(0, 8))
        return view

    def _build_settings_view(self, parent: tk.Frame) -> tk.Frame:
        view = tk.Frame(parent, bg=_BG_BASE)

        cols = tk.Frame(view, bg=_BG_BASE)
        cols.pack(fill=tk.BOTH, expand=True)
        cols.columnconfigure(0, weight=1)
        cols.columnconfigure(1, weight=1)

        gameplay = self._create_card(cols, "Gameplay Settings")
        gameplay.grid(row=0, column=0, sticky=tk.NSEW, padx=(0, 8))

        self._add_setting_combo(gameplay, "Game Mode", self._var_game_mode, ["normal"])
        self._add_setting_entry(gameplay, "Queue Timeout (s)", self._var_queue_timeout)
        self._add_setting_entry(gameplay, "Surrender Random Delay (s)", self._var_surrender_delay)

        xp_row = tk.Frame(gameplay, bg=_BG_CARD, pady=6)
        xp_row.pack(fill=tk.X)
        tk.Label(xp_row, text="Buy XP Chance (%)", bg=_BG_CARD, fg=_TEXT_MUTED, font=("Segoe UI", 9)).pack(side=tk.LEFT)
        tk.Scale(
            xp_row,
            from_=0,
            to=100,
            orient=tk.HORIZONTAL,
            variable=self._var_buy_xp,
            bg=_BG_CARD,
            fg=_TEXT,
            troughcolor=_BG_INPUT,
            highlightthickness=0,
            length=160,
        ).pack(side=tk.RIGHT)

        adb = self._create_card(cols, "ADB & System Settings")
        adb.grid(row=0, column=1, sticky=tk.NSEW, padx=(8, 0))

        self._add_setting_entry(adb, "ADB Host", self._var_adb_host)
        self._add_setting_entry(adb, "ADB Port", self._var_adb_port)
        self._add_setting_entry(adb, "USB Serial (blank = auto)", self._var_adb_serial)
        self._add_setting_combo(
            adb, "Log Level", self._var_log_level, ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        )
        self._add_toggle_row(adb, "TCP Fallback", "Fall back to TCP if USB fails", self._var_adb_tcp_fallback)

        footer = tk.Frame(view, bg=_BG_BASE, pady=12)
        footer.pack(fill=tk.X)
        tk.Label(
            footer,
            text="ADB & Screen Recording changes apply after restarting Alune.",
            bg=_BG_BASE,
            fg=_TEXT_MUTED,
            font=("Segoe UI", 8),
        ).pack(side=tk.LEFT)
        tk.Button(
            footer,
            text="Save Settings",
            command=self._save_settings,
            bg=_ACCENT_BLUE,
            fg="#ffffff",
            activebackground=_ACCENT_BLUE_HOVER,
            relief=tk.FLAT,
            padx=16,
            pady=6,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        ).pack(side=tk.RIGHT)
        tk.Label(
            footer,
            textvariable=self._save_feedback_var,
            bg=_BG_BASE,
            fg=_GREEN,
            font=("Segoe UI", 9, "bold"),
        ).pack(side=tk.RIGHT, padx=(0, 12))
        return view

    def _add_setting_entry(self, parent: tk.Frame, label: str, var: tk.StringVar):
        row = tk.Frame(parent, bg=_BG_CARD, pady=6)
        row.pack(fill=tk.X)
        tk.Label(row, text=label, bg=_BG_CARD, fg=_TEXT_MUTED, font=("Segoe UI", 9)).pack(side=tk.LEFT)
        tk.Entry(
            row,
            textvariable=var,
            bg=_BG_INPUT,
            fg=_TEXT,
            insertbackground=_TEXT,
            relief=tk.FLAT,
            highlightbackground=_BORDER,
            highlightthickness=1,
            width=20,
            font=("Segoe UI", 9),
        ).pack(side=tk.RIGHT, ipady=3)

    def _add_setting_combo(self, parent: tk.Frame, label: str, var: tk.StringVar, values: list[str]):
        row = tk.Frame(parent, bg=_BG_CARD, pady=6)
        row.pack(fill=tk.X)
        tk.Label(row, text=label, bg=_BG_CARD, fg=_TEXT_MUTED, font=("Segoe UI", 9)).pack(side=tk.LEFT)
        ttk.Combobox(
            row,
            textvariable=var,
            values=values,
            state="readonly",
            style="Dark.TCombobox",
            width=18,
            font=("Segoe UI", 9),
        ).pack(side=tk.RIGHT)

    def _configure_log_tags(self, widget: scrolledtext.ScrolledText):
        widget.tag_configure("INFO", foreground="#98c379")
        widget.tag_configure("WARNING", foreground="#e5c07b")
        widget.tag_configure("ERROR", foreground="#e06c75")
        widget.tag_configure("CRITICAL", foreground="#e06c75")
        widget.tag_configure("DEBUG", foreground="#61afef")

    def _refresh_trait_preview(self):
        for widget in self._trait_preview_frame.winfo_children():
            widget.destroy()
        self._preview_icons.clear()
        for trait in self._selected_traits[:8]:
            try:
                icon = tk.PhotoImage(file=str(trait))
                self._preview_icons.append(icon)
                tk.Label(self._trait_preview_frame, image=icon, bg=_BG_CARD).pack(side=tk.LEFT, padx=2)
            except tk.TclError:
                pass
        if len(self._selected_traits) > 8:
            tk.Label(
                self._trait_preview_frame,
                text=f"+{len(self._selected_traits) - 8}",
                bg=_BG_CARD,
                fg=_TEXT_MUTED,
                font=("Segoe UI", 8, "bold"),
            ).pack(side=tk.LEFT, padx=(4, 0))

    def _save_settings(self):
        try:
            queue_timeout = max(10, int(self._var_queue_timeout.get().strip()))
        except ValueError:
            queue_timeout = self._config.get_queue_timeout()
        try:
            surrender_delay = max(0, int(self._var_surrender_delay.get().strip()))
        except ValueError:
            surrender_delay = self._config.get_raw_surrender_delay()
        try:
            adb_port = int(self._var_adb_port.get().strip())
        except ValueError:
            adb_port = self._config.get_adb_port()

        serial_raw = self._var_adb_serial.get().strip()
        payload = {
            "log_level": self._var_log_level.get().strip().upper(),
            "game_mode": self._var_game_mode.get().strip().lower(),
            "queue_timeout": queue_timeout,
            "surrender_early": self._surrender_var.get(),
            "surrender_random_delay": surrender_delay,
            "buy_xp": int(self._var_buy_xp.get()),
            "screen_record_enabled": self._var_screen_record.get(),
            "adb_host": self._var_adb_host.get().strip() or "localhost",
            "adb_port": adb_port,
            "adb_prefer_usb": self._var_adb_prefer_usb.get(),
            "adb_serial_port": serial_raw or None,
            "adb_tcp_fallback": self._var_adb_tcp_fallback.get(),
        }
        if self._on_settings_saved is not None:
            self._on_settings_saved(payload)
        self._save_feedback_var.set("Settings saved!")
        self.root.after(2500, lambda: self._save_feedback_var.set(""))

    def _clear_logs(self):
        for widget in (self._log_text, self._dash_log_text):
            widget.configure(state=tk.NORMAL)
            widget.delete("1.0", tk.END)
            widget.configure(state=tk.DISABLED)

    def _handle_pause(self):
        self._on_pause_toggle()

    def _handle_surrender_toggle(self):
        if self._on_surrender_toggle is not None:
            self._on_surrender_toggle(self._surrender_var.get())

    def _handle_stop(self):
        if self._stopping:
            return
        self._stopping = True
        self._pause_btn.configure(state=tk.DISABLED)
        self._stop_btn.configure(state=tk.DISABLED, text="Stopping...")
        self._status_var.set("● Stopping")
        self._status_lbl.configure(fg=_RED)
        self._on_stop()
        # Ensure the UI never hangs indefinitely if ADB cleanup stalls.
        self.root.after(4500, self.close)

    def _process_queue(self):
        while not self._queue.empty():
            kind, payload = self._queue.get_nowait()
            if kind == "log":
                level, message = payload
                self._append_log_line(level, message)
            elif kind == "games":
                self._games_var.set(f"Games: {payload}")
            elif kind == "paused":
                if payload:
                    self._pause_btn.configure(text="Resume  (Alt+P)", bg=_GREEN, activebackground="#238636")
                    self._status_var.set("● Paused")
                    self._status_lbl.configure(fg=_GOLD)
                else:
                    self._pause_btn.configure(
                        text="Pause  (Alt+P)", bg=_ACCENT_BLUE, activebackground=_ACCENT_BLUE_HOVER
                    )
                    self._status_var.set("● Running")
                    self._status_lbl.configure(fg=_GREEN)
            elif kind == "close":
                if self.root.winfo_exists():
                    self.root.destroy()
                return

        self.root.after(100, self._process_queue)

    def _append_log_line(self, level: str, message: str):
        tag = level if level in {"INFO", "WARNING", "ERROR", "CRITICAL", "DEBUG"} else "INFO"
        for widget in (self._log_text, self._dash_log_text):
            widget.configure(state=tk.NORMAL)
            widget.insert(tk.END, message, tag)
            widget.see(tk.END)
            widget.configure(state=tk.DISABLED)

    def log_sink(self, message):
        """Loguru sink that forwards formatted log records to the UI."""
        record = message.record
        level = record["level"].name
        formatted = f"{record['time'].strftime('%H:%M:%S')} | {level:<8} - {record['message']}\n"
        self._queue.put(("log", (level, formatted)))

    def set_games_played(self, count: int):
        """Update the displayed games counter."""
        self._queue.put(("games", count))

    def set_paused(self, paused: bool):
        """Update Pause/Resume button and status text."""
        self._queue.put(("paused", paused))

    def close(self):
        """Request the UI window to close from any thread."""
        self._queue.put(("close", None))

    def run(self):
        """Start the Tkinter main loop."""
        self.root.mainloop()
