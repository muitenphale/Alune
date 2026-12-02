"""
Simple Tkinter UI for controlling Alune and viewing live logs and game count.
"""

from collections.abc import Callable
import queue
from tkinter import scrolledtext
from tkinter import ttk
import tkinter as tk

from alune.images import Trait


class AluneUI:  # pylint: disable=too-many-instance-attributes
    """
    Lightweight desktop window with Pause/Resume, Stop, Early Surrender toggle,
    Trait selector, game counter, and live log viewer.
    """

    def __init__(  # pylint: disable=too-many-arguments
        self,
        on_pause_toggle: Callable[[], None],
        on_stop: Callable[[], None],
        initial_surrender_early: bool = False,
        initial_traits: list[Trait] | None = None,
        on_surrender_toggle: Callable[[bool], None] | None = None,
        on_traits_changed: Callable[[list[Trait]], list[Trait]] | None = None,
    ):
        self._on_pause_toggle = on_pause_toggle
        self._on_stop = on_stop
        self._on_surrender_toggle = on_surrender_toggle
        self._on_traits_changed = on_traits_changed
        self._selected_traits: list[Trait] = list(initial_traits or Trait.get_default_traits())
        self._queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self._stopping = False

        self.root = tk.Tk()
        self.root.title("Alune")
        self.root.geometry("820x520")
        self.root.minsize(640, 380)
        self.root.configure(bg="#181a1f")
        self.root.protocol("WM_DELETE_WINDOW", self._handle_stop)

        self._status_var = tk.StringVar(value="Status: Running")
        self._games_var = tk.StringVar(value="Games Played: 0")
        self._surrender_var = tk.BooleanVar(value=initial_surrender_early)

        self._build_layout()
        self.root.after(100, self._process_queue)

    def _build_layout(self):
        top_frame = tk.Frame(self.root, bg="#21252b", padx=12, pady=10)
        top_frame.pack(fill=tk.X)

        self._pause_btn = tk.Button(
            top_frame,
            text="Pause",
            width=10,
            command=self._handle_pause,
            bg="#3b82f6",
            fg="#ffffff",
            activebackground="#2563eb",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )
        self._pause_btn.pack(side=tk.LEFT, padx=(0, 8))

        self._stop_btn = tk.Button(
            top_frame,
            text="Stop",
            width=10,
            command=self._handle_stop,
            bg="#ef4444",
            fg="#ffffff",
            activebackground="#dc2626",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )
        self._stop_btn.pack(side=tk.LEFT, padx=(0, 12))

        self._traits_btn = tk.Button(
            top_frame,
            text=f"Traits ({len(self._selected_traits)})",
            command=self._open_traits_dialog,
            bg="#3e4451",
            fg="#ffffff",
            activebackground="#4b5263",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            padx=10,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self._traits_btn.pack(side=tk.LEFT, padx=(0, 12))

        self._surrender_chk = tk.Checkbutton(
            top_frame,
            text="Early Surrender",
            variable=self._surrender_var,
            command=self._handle_surrender_toggle,
            bg="#21252b",
            fg="#dcdfe4",
            selectcolor="#181a1f",
            activebackground="#21252b",
            activeforeground="#ffffff",
            font=("Segoe UI", 9),
            cursor="hand2",
        )
        self._surrender_chk.pack(side=tk.LEFT)

        stats_frame = tk.Frame(top_frame, bg="#21252b")
        stats_frame.pack(side=tk.RIGHT)

        tk.Label(
            stats_frame,
            textvariable=self._status_var,
            bg="#21252b",
            fg="#abb2bf",
            font=("Segoe UI", 10),
        ).pack(side=tk.LEFT, padx=(0, 16))

        tk.Label(
            stats_frame,
            textvariable=self._games_var,
            bg="#21252b",
            fg="#e5c07b",
            font=("Segoe UI", 10, "bold"),
        ).pack(side=tk.LEFT)

        ttk.Separator(self.root, orient=tk.HORIZONTAL).pack(fill=tk.X)

        log_frame = tk.Frame(self.root, bg="#181a1f", padx=10, pady=10)
        log_frame.pack(fill=tk.BOTH, expand=True)

        self._log_text = scrolledtext.ScrolledText(
            log_frame,
            state=tk.DISABLED,
            wrap=tk.WORD,
            bg="#1e222a",
            fg="#dcdfe4",
            insertbackground="#dcdfe4",
            relief=tk.FLAT,
            font=("Consolas", 9),
        )
        self._log_text.pack(fill=tk.BOTH, expand=True)
        self._log_text.tag_configure("INFO", foreground="#98c379")
        self._log_text.tag_configure("WARNING", foreground="#e5c07b")
        self._log_text.tag_configure("ERROR", foreground="#e06c75")
        self._log_text.tag_configure("CRITICAL", foreground="#e06c75")
        self._log_text.tag_configure("DEBUG", foreground="#61afef")

    def _handle_pause(self):
        self._on_pause_toggle()

    def _handle_surrender_toggle(self):
        if self._on_surrender_toggle is not None:
            self._on_surrender_toggle(self._surrender_var.get())

    def _open_traits_dialog(self):  # pylint: disable=too-many-locals,too-many-statements
        dialog = tk.Toplevel(self.root)
        dialog.title("Select Traits")
        dialog.geometry("360x460")
        dialog.configure(bg="#181a1f")
        dialog.transient(self.root)
        dialog.grab_set()

        search_var = tk.StringVar()
        search_frame = tk.Frame(dialog, bg="#21252b", padx=10, pady=8)
        search_frame.pack(fill=tk.X)
        tk.Label(search_frame, text="Search:", bg="#21252b", fg="#abb2bf", font=("Segoe UI", 9)).pack(side=tk.LEFT)
        search_entry = tk.Entry(
            search_frame,
            textvariable=search_var,
            bg="#181a1f",
            fg="#dcdfe4",
            insertbackground="#dcdfe4",
            relief=tk.FLAT,
        )
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(8, 0))

        list_container = tk.Frame(dialog, bg="#181a1f")
        list_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)

        canvas = tk.Canvas(list_container, bg="#1e222a", highlightthickness=0)
        scrollbar = ttk.Scrollbar(list_container, orient=tk.VERTICAL, command=canvas.yview)
        inner_frame = tk.Frame(canvas, bg="#1e222a")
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
                bg="#282c34",
                fg="#e5c07b",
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
                    bg="#1e222a",
                    fg="#dcdfe4",
                    selectcolor="#181a1f",
                    activebackground="#1e222a",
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

        btn_frame = tk.Frame(dialog, bg="#21252b", padx=10, pady=8)
        btn_frame.pack(fill=tk.X)

        def clear_all():
            for var in trait_vars.values():
                var.set(False)

        def save_traits():
            chosen = [trait for trait, var in trait_vars.items() if var.get()]
            if self._on_traits_changed is not None:
                chosen = self._on_traits_changed(chosen)
            self._selected_traits = list(chosen)
            self._traits_btn.configure(text=f"Traits ({len(self._selected_traits)})")
            dialog.destroy()

        tk.Button(
            btn_frame,
            text="Clear",
            command=clear_all,
            bg="#3e4451",
            fg="#ffffff",
            relief=tk.FLAT,
            padx=10,
        ).pack(side=tk.LEFT)
        tk.Button(
            btn_frame,
            text="Cancel",
            command=dialog.destroy,
            bg="#3e4451",
            fg="#ffffff",
            relief=tk.FLAT,
            padx=10,
        ).pack(side=tk.RIGHT, padx=(6, 0))
        tk.Button(
            btn_frame,
            text="Save",
            command=save_traits,
            bg="#3b82f6",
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
        self._status_var.set("Status: Stopping...")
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
                    self._pause_btn.configure(text="Resume", bg="#10b981", activebackground="#059669")
                    self._status_var.set("Status: Paused")
                else:
                    self._pause_btn.configure(text="Pause", bg="#3b82f6", activebackground="#2563eb")
                    self._status_var.set("Status: Running")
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
