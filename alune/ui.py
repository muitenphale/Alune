"""
Simple Tkinter UI for controlling Alune and viewing live logs and game count.
"""

from collections.abc import Callable
import queue
from tkinter import scrolledtext
from tkinter import ttk
import tkinter as tk


class AluneUI:  # pylint: disable=too-many-instance-attributes
    """
    Lightweight desktop window with Pause/Resume, Stop, game counter, and live log viewer.
    """

    def __init__(
        self,
        on_pause_toggle: Callable[[], None],
        on_stop: Callable[[], None],
    ):
        self._on_pause_toggle = on_pause_toggle
        self._on_stop = on_stop
        self._queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self._stopping = False

        self.root = tk.Tk()
        self.root.title("Alune")
        self.root.geometry("760x480")
        self.root.minsize(600, 360)
        self.root.configure(bg="#181a1f")
        self.root.protocol("WM_DELETE_WINDOW", self._handle_stop)

        self._status_var = tk.StringVar(value="Status: Running")
        self._games_var = tk.StringVar(value="Games Played: 0")

        self._build_layout()
        self.root.after(100, self._process_queue)

    def _build_layout(self):
        top_frame = tk.Frame(self.root, bg="#21252b", padx=12, pady=10)
        top_frame.pack(fill=tk.X)

        self._pause_btn = tk.Button(
            top_frame,
            text="Pause",
            width=12,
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
            width=12,
            command=self._handle_stop,
            bg="#ef4444",
            fg="#ffffff",
            activebackground="#dc2626",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )
        self._stop_btn.pack(side=tk.LEFT)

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
