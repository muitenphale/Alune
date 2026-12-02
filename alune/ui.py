"""
Modern Tkinter UI for controlling Alune, editing all configuration options, and viewing live logs.
"""

from collections.abc import Callable
import queue
from tkinter import scrolledtext
from tkinter import ttk
import tkinter as tk
from typing import Any

from alune.config import AluneConfig
from alune.images import Trait

_BG_DARK = "#0f1419"
_BG_SURFACE = "#161d26"
_BG_CARD = "#1d2633"
_BG_INPUT = "#11171f"
_BORDER = "#2a3441"
_TEXT_PRIMARY = "#f0f4f8"
_TEXT_MUTED = "#94a3b8"
_GOLD = "#c89b3c"
_BLUE = "#3b82f6"
_BLUE_HOVER = "#2563eb"
_GREEN = "#10b981"
_GREEN_HOVER = "#059669"
_RED = "#ef4444"
_RED_HOVER = "#dc2626"


class AluneUI:  # pylint: disable=too-many-instance-attributes,attribute-defined-outside-init
    """
    Desktop UI with Pause/Resume, Stop, game counter, live logs, Trait selector, and full Settings tab.
    """

    def __init__(  # pylint: disable=too-many-arguments
        self,
        config: AluneConfig,
        on_pause_toggle: Callable[[], None],
        on_stop: Callable[[], None],
        on_surrender_toggle: Callable[[bool], None] | None = None,
        on_traits_changed: Callable[[list[Trait]], list[Trait]] | None = None,
        on_settings_saved: Callable[[dict[str, Any]], None] | None = None,
    ):
        self._config = config
        self._on_pause_toggle = on_pause_toggle
        self._on_stop = on_stop
        self._on_surrender_toggle = on_surrender_toggle
        self._on_traits_changed = on_traits_changed
        self._on_settings_saved = on_settings_saved
        self._selected_traits: list[Trait] = list(config.get_traits())
        self._queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self._stopping = False
        self._preview_icons: list[tk.PhotoImage] = []

        self.root = tk.Tk()
        self.root.title("Alune — TFT Automation")
        self.root.geometry("920x620")
        self.root.minsize(760, 500)
        self.root.configure(bg=_BG_DARK)
        self.root.protocol("WM_DELETE_WINDOW", self._handle_stop)

        self._status_var = tk.StringVar(value="● Running")
        self._games_var = tk.StringVar(value="Games Played: 0")
        self._surrender_var = tk.BooleanVar(value=config.should_surrender())
        self._save_feedback_var = tk.StringVar(value="")

        self._init_settings_vars()
        self._configure_styles()
        self._build_layout()
        self._refresh_trait_preview()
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
        style.configure("TNotebook", background=_BG_DARK, borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            background=_BG_SURFACE,
            foreground=_TEXT_MUTED,
            padding=(16, 8),
            font=("Segoe UI", 10, "bold"),
            borderwidth=0,
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", _BG_CARD)],
            foreground=[("selected", _GOLD)],
        )
        style.configure("Dark.TFrame", background=_BG_DARK)
        style.configure(
            "Dark.TCombobox",
            fieldbackground=_BG_INPUT,
            background=_BG_CARD,
            foreground=_TEXT_PRIMARY,
            bordercolor=_BORDER,
            arrowcolor=_TEXT_PRIMARY,
        )
        style.configure("TScrollbar", background=_BG_CARD, troughcolor=_BG_INPUT, bordercolor=_BG_DARK)

    def _build_layout(self):
        self._build_header()

        notebook = ttk.Notebook(self.root)
        notebook.pack(fill=tk.BOTH, expand=True, padx=14, pady=(8, 14))

        dashboard_tab = ttk.Frame(notebook, style="Dark.TFrame")
        settings_tab = ttk.Frame(notebook, style="Dark.TFrame")
        notebook.add(dashboard_tab, text="  Dashboard & Logs  ")
        notebook.add(settings_tab, text="  Settings  ")

        self._build_dashboard_tab(dashboard_tab)
        self._build_settings_tab(settings_tab)

    def _build_header(self):
        header = tk.Frame(self.root, bg=_BG_SURFACE, padx=16, pady=12)
        header.pack(fill=tk.X)

        brand_frame = tk.Frame(header, bg=_BG_SURFACE)
        brand_frame.pack(side=tk.LEFT)
        tk.Label(
            brand_frame,
            text="ALUNE",
            bg=_BG_SURFACE,
            fg=_GOLD,
            font=("Segoe UI", 15, "bold"),
        ).pack(side=tk.LEFT)
        tk.Label(
            brand_frame,
            text="  TFT Mobile Bot",
            bg=_BG_SURFACE,
            fg=_TEXT_MUTED,
            font=("Segoe UI", 10),
        ).pack(side=tk.LEFT, pady=(3, 0))

        right_frame = tk.Frame(header, bg=_BG_SURFACE)
        right_frame.pack(side=tk.RIGHT)

        self._status_lbl = tk.Label(
            right_frame,
            textvariable=self._status_var,
            bg=_BG_CARD,
            fg=_GREEN,
            padx=10,
            pady=4,
            font=("Segoe UI", 9, "bold"),
        )
        self._status_lbl.pack(side=tk.LEFT, padx=(0, 10))

        tk.Label(
            right_frame,
            textvariable=self._games_var,
            bg=_BG_CARD,
            fg=_GOLD,
            padx=10,
            pady=4,
            font=("Segoe UI", 9, "bold"),
        ).pack(side=tk.LEFT, padx=(0, 14))

        self._pause_btn = tk.Button(
            right_frame,
            text="Pause",
            width=10,
            command=self._handle_pause,
            bg=_BLUE,
            fg="#ffffff",
            activebackground=_BLUE_HOVER,
            activeforeground="#ffffff",
            relief=tk.FLAT,
            pady=4,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self._pause_btn.pack(side=tk.LEFT, padx=(0, 8))

        self._stop_btn = tk.Button(
            right_frame,
            text="Stop",
            width=10,
            command=self._handle_stop,
            bg=_RED,
            fg="#ffffff",
            activebackground=_RED_HOVER,
            activeforeground="#ffffff",
            relief=tk.FLAT,
            pady=4,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self._stop_btn.pack(side=tk.LEFT)

    def _build_dashboard_tab(self, parent: ttk.Frame):
        controls = tk.Frame(parent, bg=_BG_CARD, padx=12, pady=10, highlightbackground=_BORDER, highlightthickness=1)
        controls.pack(fill=tk.X, pady=(8, 10))

        self._traits_btn = tk.Button(
            controls,
            text=f"Select Traits ({len(self._selected_traits)})",
            command=self._open_traits_dialog,
            bg=_GOLD,
            fg="#0f1419",
            activebackground="#b0862e",
            activeforeground="#0f1419",
            relief=tk.FLAT,
            padx=12,
            pady=4,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self._traits_btn.pack(side=tk.LEFT, padx=(0, 10))

        self._trait_preview_frame = tk.Frame(controls, bg=_BG_CARD)
        self._trait_preview_frame.pack(side=tk.LEFT, padx=(0, 14))

        self._surrender_chk = tk.Checkbutton(
            controls,
            text="Early Surrender (3-5)",
            variable=self._surrender_var,
            command=self._handle_surrender_toggle,
            bg=_BG_CARD,
            fg=_TEXT_PRIMARY,
            selectcolor=_BG_INPUT,
            activebackground=_BG_CARD,
            activeforeground="#ffffff",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self._surrender_chk.pack(side=tk.LEFT)

        tk.Button(
            controls,
            text="Clear Logs",
            command=self._clear_logs,
            bg=_BG_SURFACE,
            fg=_TEXT_MUTED,
            activebackground=_BORDER,
            activeforeground=_TEXT_PRIMARY,
            relief=tk.FLAT,
            padx=10,
            pady=4,
            font=("Segoe UI", 9),
            cursor="hand2",
        ).pack(side=tk.RIGHT)

        log_card = tk.Frame(parent, bg=_BG_CARD, padx=2, pady=2, highlightbackground=_BORDER, highlightthickness=1)
        log_card.pack(fill=tk.BOTH, expand=True)

        self._log_text = scrolledtext.ScrolledText(
            log_card,
            state=tk.DISABLED,
            wrap=tk.WORD,
            bg=_BG_INPUT,
            fg=_TEXT_PRIMARY,
            insertbackground=_TEXT_PRIMARY,
            relief=tk.FLAT,
            padx=10,
            pady=8,
            font=("Consolas", 9),
        )
        self._log_text.pack(fill=tk.BOTH, expand=True)
        self._log_text.tag_configure("INFO", foreground="#98c379")
        self._log_text.tag_configure("WARNING", foreground="#e5c07b")
        self._log_text.tag_configure("ERROR", foreground="#e06c75")
        self._log_text.tag_configure("CRITICAL", foreground="#e06c75")
        self._log_text.tag_configure("DEBUG", foreground="#61afef")

    def _build_settings_tab(self, parent: ttk.Frame):  # pylint: disable=too-many-locals
        grid = tk.Frame(parent, bg=_BG_DARK)
        grid.pack(fill=tk.BOTH, expand=True, pady=(8, 0))
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        gameplay_card = self._create_card(grid, "Gameplay Settings", 0, 0)
        adb_card = self._create_card(grid, "ADB & Capture Settings", 0, 1)

        self._add_labeled_combo(gameplay_card, "Game Mode", self._var_game_mode, ["normal"], 0)
        self._add_labeled_entry(gameplay_card, "Queue Timeout (s)", self._var_queue_timeout, 1)
        self._add_labeled_entry(gameplay_card, "Surrender Delay (s)", self._var_surrender_delay, 2)

        tk.Label(
            gameplay_card,
            text="Buy XP Chance (%)",
            bg=_BG_CARD,
            fg=_TEXT_MUTED,
            font=("Segoe UI", 9),
        ).grid(row=3, column=0, sticky=tk.W, pady=6)
        xp_scale = tk.Scale(
            gameplay_card,
            from_=0,
            to=100,
            orient=tk.HORIZONTAL,
            variable=self._var_buy_xp,
            bg=_BG_CARD,
            fg=_TEXT_PRIMARY,
            troughcolor=_BG_INPUT,
            highlightthickness=0,
            length=180,
        )
        xp_scale.grid(row=3, column=1, sticky=tk.EW, pady=4)

        self._add_card_checkbox(gameplay_card, "Early Surrender", self._var_surrender_var_proxy(), 4)
        tk.Button(
            gameplay_card,
            text="Configure Traits...",
            command=self._open_traits_dialog,
            bg=_BG_SURFACE,
            fg=_GOLD,
            activebackground=_BORDER,
            activeforeground=_GOLD,
            relief=tk.FLAT,
            padx=12,
            pady=5,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        ).grid(row=5, column=0, columnspan=2, sticky=tk.W, pady=(10, 4))

        self._add_labeled_entry(adb_card, "ADB Host", self._var_adb_host, 0)
        self._add_labeled_entry(adb_card, "ADB Port", self._var_adb_port, 1)
        self._add_labeled_entry(adb_card, "USB Serial (blank = auto)", self._var_adb_serial, 2)
        self._add_labeled_combo(
            adb_card,
            "Log Level",
            self._var_log_level,
            ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
            3,
        )
        self._add_card_checkbox(adb_card, "Prefer USB ADB", self._var_adb_prefer_usb, 4)
        self._add_card_checkbox(adb_card, "TCP Fallback", self._var_adb_tcp_fallback, 5)
        self._add_card_checkbox(adb_card, "Use Screen Recording", self._var_screen_record, 6)

        footer = tk.Frame(parent, bg=_BG_DARK, pady=10)
        footer.pack(fill=tk.X)

        tk.Label(
            footer,
            text="Note: ADB & Screen Recording changes apply after restarting Alune.",
            bg=_BG_DARK,
            fg=_TEXT_MUTED,
            font=("Segoe UI", 9),
        ).pack(side=tk.LEFT)

        tk.Button(
            footer,
            text="Save Settings",
            command=self._save_settings,
            bg=_BLUE,
            fg="#ffffff",
            activebackground=_BLUE_HOVER,
            activeforeground="#ffffff",
            relief=tk.FLAT,
            padx=16,
            pady=6,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        ).pack(side=tk.RIGHT)

        tk.Label(
            footer,
            textvariable=self._save_feedback_var,
            bg=_BG_DARK,
            fg=_GREEN,
            font=("Segoe UI", 9, "bold"),
        ).pack(side=tk.RIGHT, padx=(0, 12))

    def _var_surrender_var_proxy(self):
        return self._surrender_var

    def _create_card(self, parent: tk.Frame, title: str, row: int, col: int) -> tk.Frame:
        outer = tk.Frame(
            parent,
            bg=_BG_CARD,
            padx=14,
            pady=12,
            highlightbackground=_BORDER,
            highlightthickness=1,
        )
        outer.grid(row=row, column=col, sticky=tk.NSEW, padx=6, pady=4)
        outer.columnconfigure(1, weight=1)
        tk.Label(
            outer,
            text=title,
            bg=_BG_CARD,
            fg=_GOLD,
            font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))
        body = tk.Frame(outer, bg=_BG_CARD)
        body.grid(row=1, column=0, columnspan=2, sticky=tk.NSEW)
        body.columnconfigure(1, weight=1)
        return body

    def _add_labeled_entry(self, parent: tk.Frame, label: str, var: tk.StringVar, row: int):
        tk.Label(parent, text=label, bg=_BG_CARD, fg=_TEXT_MUTED, font=("Segoe UI", 9)).grid(
            row=row, column=0, sticky=tk.W, pady=6, padx=(0, 10)
        )
        tk.Entry(
            parent,
            textvariable=var,
            bg=_BG_INPUT,
            fg=_TEXT_PRIMARY,
            insertbackground=_TEXT_PRIMARY,
            relief=tk.FLAT,
            highlightbackground=_BORDER,
            highlightthickness=1,
            font=("Segoe UI", 9),
        ).grid(row=row, column=1, sticky=tk.EW, pady=6, ipady=4)

    def _add_labeled_combo(  # pylint: disable=too-many-arguments
        self, parent: tk.Frame, label: str, var: tk.StringVar, values: list[str], row: int
    ):
        tk.Label(parent, text=label, bg=_BG_CARD, fg=_TEXT_MUTED, font=("Segoe UI", 9)).grid(
            row=row, column=0, sticky=tk.W, pady=6, padx=(0, 10)
        )
        combo = ttk.Combobox(
            parent,
            textvariable=var,
            values=values,
            state="readonly",
            style="Dark.TCombobox",
            font=("Segoe UI", 9),
        )
        combo.grid(row=row, column=1, sticky=tk.EW, pady=6)

    def _add_card_checkbox(self, parent: tk.Frame, label: str, var: tk.BooleanVar, row: int):
        tk.Checkbutton(
            parent,
            text=label,
            variable=var,
            bg=_BG_CARD,
            fg=_TEXT_PRIMARY,
            selectcolor=_BG_INPUT,
            activebackground=_BG_CARD,
            activeforeground="#ffffff",
            font=("Segoe UI", 9),
            cursor="hand2",
        ).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=4)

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
        self.root.after(3000, lambda: self._save_feedback_var.set(""))

    def _clear_logs(self):
        self._log_text.configure(state=tk.NORMAL)
        self._log_text.delete("1.0", tk.END)
        self._log_text.configure(state=tk.DISABLED)

    def _handle_pause(self):
        self._on_pause_toggle()

    def _handle_surrender_toggle(self):
        if self._on_surrender_toggle is not None:
            self._on_surrender_toggle(self._surrender_var.get())

    def _open_traits_dialog(self):  # pylint: disable=too-many-locals,too-many-statements
        dialog = tk.Toplevel(self.root)
        dialog.title("Select Traits")
        dialog.geometry("380x480")
        dialog.configure(bg=_BG_DARK)
        dialog.transient(self.root)
        dialog.grab_set()

        search_var = tk.StringVar()
        search_frame = tk.Frame(dialog, bg=_BG_SURFACE, padx=10, pady=8)
        search_frame.pack(fill=tk.X)
        tk.Label(search_frame, text="Search:", bg=_BG_SURFACE, fg=_TEXT_MUTED, font=("Segoe UI", 9)).pack(side=tk.LEFT)
        tk.Entry(
            search_frame,
            textvariable=search_var,
            bg=_BG_INPUT,
            fg=_TEXT_PRIMARY,
            insertbackground=_TEXT_PRIMARY,
            relief=tk.FLAT,
        ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(8, 0), ipady=3)

        list_container = tk.Frame(dialog, bg=_BG_DARK)
        list_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)

        canvas = tk.Canvas(list_container, bg=_BG_CARD, highlightthickness=0)
        scrollbar = ttk.Scrollbar(list_container, orient=tk.VERTICAL, command=canvas.yview)
        inner_frame = tk.Frame(canvas, bg=_BG_CARD)
        inner_frame.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner_frame, anchor=tk.NW)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        selected_set = set(self._selected_traits)
        trait_vars: dict[Trait, tk.BooleanVar] = {}
        set_widgets: list[tuple[tk.Label, list[tuple[Trait, tk.Checkbutton]]]] = []
        icon_refs: list[tk.PhotoImage] = []

        for set_name, set_traits in Trait.get_traits_by_set().items():
            set_label = tk.Label(
                inner_frame,
                text=set_name,
                bg=_BG_SURFACE,
                fg=_GOLD,
                anchor=tk.W,
                padx=8,
                pady=4,
                font=("Segoe UI", 9, "bold"),
            )
            set_label.pack(fill=tk.X, pady=(4, 2))
            items: list[tuple[Trait, tk.Checkbutton]] = []

            for trait in set_traits:
                var = tk.BooleanVar(value=trait in selected_set)
                try:
                    icon = tk.PhotoImage(file=str(trait))
                    icon_refs.append(icon)
                except tk.TclError:
                    icon = None

                chk = tk.Checkbutton(
                    inner_frame,
                    text=f" {trait.name.lower()}",
                    image=icon,
                    compound=tk.LEFT,
                    variable=var,
                    bg=_BG_CARD,
                    fg=_TEXT_PRIMARY,
                    selectcolor=_BG_INPUT,
                    activebackground=_BG_CARD,
                    activeforeground="#ffffff",
                    anchor=tk.W,
                    font=("Segoe UI", 9),
                )
                chk.pack(fill=tk.X, padx=6, pady=2)
                trait_vars[trait] = var
                items.append((trait, chk))

            set_widgets.append((set_label, items))

        dialog._icon_refs = icon_refs  # pylint: disable=protected-access

        def filter_traits(*_args):
            query = search_var.get().strip().lower()
            for set_label, items in set_widgets:
                set_label.pack_forget()
                for _trait, chk in items:
                    chk.pack_forget()
            for set_label, items in set_widgets:
                matching = [(t, chk) for t, chk in items if not query or query in t.name.lower()]
                if matching:
                    set_label.pack(fill=tk.X, pady=(4, 2))
                    for _trait, chk in matching:
                        chk.pack(fill=tk.X, padx=6, pady=2)

        search_var.trace_add("write", filter_traits)

        btn_frame = tk.Frame(dialog, bg=_BG_SURFACE, padx=10, pady=8)
        btn_frame.pack(fill=tk.X)

        def clear_all():
            for var in trait_vars.values():
                var.set(False)

        def save_traits():
            chosen = [trait for trait, var in trait_vars.items() if var.get()]
            if self._on_traits_changed is not None:
                chosen = self._on_traits_changed(chosen)
            self._selected_traits = list(chosen)
            self._traits_btn.configure(text=f"Select Traits ({len(self._selected_traits)})")
            self._refresh_trait_preview()
            dialog.destroy()

        tk.Button(
            btn_frame,
            text="Clear",
            command=clear_all,
            bg=_BG_CARD,
            fg=_TEXT_PRIMARY,
            relief=tk.FLAT,
            padx=10,
        ).pack(side=tk.LEFT)
        tk.Button(
            btn_frame,
            text="Cancel",
            command=dialog.destroy,
            bg=_BG_CARD,
            fg=_TEXT_PRIMARY,
            relief=tk.FLAT,
            padx=10,
        ).pack(side=tk.RIGHT, padx=(6, 0))
        tk.Button(
            btn_frame,
            text="Save",
            command=save_traits,
            bg=_BLUE,
            fg="#ffffff",
            relief=tk.FLAT,
            padx=12,
        ).pack(side=tk.RIGHT)

    def _handle_stop(self):
        if self._stopping:
            return
        self._stopping = True
        self._pause_btn.configure(state=tk.DISABLED)
        self._stop_btn.configure(state=tk.DISABLED, text="Stopping...")
        self._status_var.set("● Stopping")
        self._status_lbl.configure(fg=_RED)
        self._on_stop()

    def _process_queue(self):
        while not self._queue.empty():
            kind, payload = self._queue.get_nowait()
            if kind == "log":
                level, message = payload
                self._append_log_line(level, message)
            elif kind == "games":
                self._games_var.set(f"Games Played: {payload}")
            elif kind == "paused":
                if payload:
                    self._pause_btn.configure(text="Resume", bg=_GREEN, activebackground=_GREEN_HOVER)
                    self._status_var.set("● Paused")
                    self._status_lbl.configure(fg=_GOLD)
                else:
                    self._pause_btn.configure(text="Pause", bg=_BLUE, activebackground=_BLUE_HOVER)
                    self._status_var.set("● Running")
                    self._status_lbl.configure(fg=_GREEN)
            elif kind == "close":
                self.root.destroy()
                return

        self.root.after(100, self._process_queue)

    def _append_log_line(self, level: str, message: str):
        self._log_text.configure(state=tk.NORMAL)
        tag = level if level in {"INFO", "WARNING", "ERROR", "CRITICAL", "DEBUG"} else "INFO"
        self._log_text.insert(tk.END, message, tag)
        self._log_text.see(tk.END)
        self._log_text.configure(state=tk.DISABLED)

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
