"""Login dialog and database connection switcher for Ayush Healthcare Management System."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from healthcare.auth import UserSession, authenticate, ensure_default_admin
from healthcare.config import DatabaseConfig, load_config, save_config
from healthcare.database import DatabaseError, DatabaseManager
from healthcare.gui.theme import FONT_FAMILY, PALETTE, apply_styles


class DatabaseConfigDialog(tk.Toplevel):
    """Modal dialog to configure SQLite (built-in) or MySQL (HEALTHCARE) backend."""

    def __init__(self, parent: tk.Misc, config: DatabaseConfig) -> None:
        super().__init__(parent)
        self.title("Database Connection Settings")
        self.geometry("460x410")
        self.resizable(False, False)
        self.configure(bg=PALETTE["bg"])
        self.transient(parent)
        self.grab_set()
        self.result_config: DatabaseConfig | None = None

        frame = tk.Frame(self, bg=PALETTE["card"], padx=24, pady=20, highlightbackground=PALETTE["border"], highlightthickness=1)
        frame.pack(fill="both", expand=True, padx=16, pady=16)

        tk.Label(frame, text="Database Backend", font=(FONT_FAMILY, 13, "bold"), bg=PALETTE["card"], fg=PALETTE["navy"]).pack(anchor="w")
        tk.Label(
            frame,
            text="Use built-in SQLite for zero-setup local storage, or connect to your MySQL HEALTHCARE server.",
            font=(FONT_FAMILY, 9),
            bg=PALETTE["card"],
            fg=PALETTE["muted"],
            wraplength=390,
            justify="left",
        ).pack(anchor="w", pady=(2, 12))

        self.backend_var = tk.StringVar(value=config.backend)
        radio_row = tk.Frame(frame, bg=PALETTE["card"])
        radio_row.pack(fill="x", pady=(0, 10))
        ttk.Radiobutton(radio_row, text="Built-in SQLite (Recommended)", variable=self.backend_var, value="sqlite", command=self._toggle_fields).pack(side="left", padx=(0, 16))
        ttk.Radiobutton(radio_row, text="MySQL Server", variable=self.backend_var, value="mysql", command=self._toggle_fields).pack(side="left")

        self.mysql_frame = tk.Frame(frame, bg=PALETTE["card"])
        self.mysql_frame.pack(fill="x", pady=6)

        fields = [
            ("Host", "host", config.mysql_host),
            ("Port", "port", str(config.mysql_port)),
            ("Username", "user", config.mysql_user),
            ("Password", "password", config.mysql_password),
            ("Database", "database", config.mysql_database),
        ]
        self.entries: dict[str, tk.Entry] = {}
        for idx, (label, key, val) in enumerate(fields):
            tk.Label(self.mysql_frame, text=label, bg=PALETTE["card"], fg=PALETTE["text"], font=(FONT_FAMILY, 9, "bold")).grid(row=idx, column=0, sticky="w", pady=4)
            ent = ttk.Entry(self.mysql_frame, width=32, show="*" if key == "password" else "")
            ent.insert(0, val)
            ent.grid(row=idx, column=1, sticky="ew", padx=(12, 0), pady=4)
            self.entries[key] = ent
        self.mysql_frame.columnconfigure(1, weight=1)

        btn_row = tk.Frame(frame, bg=PALETTE["card"])
        btn_row.pack(fill="x", side="bottom", pady=(14, 0))
        ttk.Button(btn_row, text="Test & Save", style="Primary.TButton", command=self._save).pack(side="right")
        ttk.Button(btn_row, text="Cancel", style="Secondary.TButton", command=self.destroy).pack(side="right", padx=(0, 8))

        self._toggle_fields()

    def _toggle_fields(self) -> None:
        state = "normal" if self.backend_var.get() == "mysql" else "disabled"
        for ent in self.entries.values():
            ent.configure(state=state)

    def _save(self) -> None:
        cfg = load_config()
        cfg.backend = self.backend_var.get()
        if cfg.backend == "mysql":
            cfg.mysql_host = self.entries["host"].get().strip() or "localhost"
            try:
                cfg.mysql_port = int(self.entries["port"].get().strip() or "3306")
            except ValueError:
                messagebox.showerror("Invalid Port", "MySQL port must be a number.", parent=self)
                return
            cfg.mysql_user = self.entries["user"].get().strip() or "root"
            cfg.mysql_password = self.entries["password"].get()
            cfg.mysql_database = self.entries["database"].get().strip() or "HEALTHCARE"

        test_db = DatabaseManager(cfg)
        try:
            test_db.connect()
            ensure_default_admin(test_db)
            test_db.close()
        except DatabaseError as exc:
            messagebox.showerror("Connection Failed", str(exc), parent=self)
            return

        save_config(cfg)
        self.result_config = cfg
        messagebox.showinfo("Connected", f"Successfully connected to {cfg.backend.upper()} database.", parent=self)
        self.destroy()


class LoginWindow(tk.Toplevel):
    """Hospital staff authentication window."""

    def __init__(self, master: tk.Tk, db: DatabaseManager) -> None:
        super().__init__(master)
        self.db = db
        self.session: UserSession | None = None
        self.title("Ayush Healthcare Management System — Sign In")
        self.geometry("440x500")
        self.resizable(False, False)
        self.configure(bg=PALETTE["navy"])
        apply_styles(self)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # Header banner
        banner = tk.Frame(self, bg=PALETTE["navy"], pady=24)
        banner.pack(fill="x")
        tk.Label(banner, text="✚  AYUSH HEALTHCARE", font=(FONT_FAMILY, 18, "bold"), bg=PALETTE["navy"], fg="white").pack()
        tk.Label(banner, text="Smart Healthcare. Better Management. Better Care.", font=(FONT_FAMILY, 9), bg=PALETTE["navy"], fg="#93C5FD").pack(pady=(4, 0))

        # Card
        card = tk.Frame(self, bg=PALETTE["card"], padx=28, pady=24)
        card.pack(fill="both", expand=True)

        tk.Label(card, text="Staff Sign In", font=(FONT_FAMILY, 14, "bold"), bg=PALETTE["card"], fg=PALETTE["navy"]).pack(anchor="w")
        tk.Label(card, text="Default admin login: admin / admin123", font=(FONT_FAMILY, 9), bg=PALETTE["card"], fg=PALETTE["muted"]).pack(anchor="w", pady=(2, 16))

        tk.Label(card, text="Username", font=(FONT_FAMILY, 9, "bold"), bg=PALETTE["card"], fg=PALETTE["text"]).pack(anchor="w")
        self.user_entry = ttk.Entry(card, font=(FONT_FAMILY, 11))
        self.user_entry.pack(fill="x", pady=(4, 12), ipady=4)
        self.user_entry.insert(0, "admin")

        tk.Label(card, text="Password", font=(FONT_FAMILY, 9, "bold"), bg=PALETTE["card"], fg=PALETTE["text"]).pack(anchor="w")
        self.pass_entry = ttk.Entry(card, font=(FONT_FAMILY, 11), show="•")
        self.pass_entry.pack(fill="x", pady=(4, 18), ipady=4)
        self.pass_entry.bind("<Return>", lambda _e: self._login())

        ttk.Button(card, text="Sign In", style="Primary.TButton", command=self._login).pack(fill="x", ipady=4)

        self.db_label = tk.Label(
            card,
            text=f"Database: {self.db.backend.upper()}",
            font=(FONT_FAMILY, 9),
            bg=PALETTE["card"],
            fg=PALETTE["muted"],
        )
        self.db_label.pack(pady=(16, 4))
        ttk.Button(card, text="Database Settings (SQLite / MySQL)", style="Secondary.TButton", command=self._open_db_settings).pack()

        self.pass_entry.focus_set()

    def _login(self) -> None:
        username = self.user_entry.get().strip()
        password = self.pass_entry.get()
        try:
            session = authenticate(self.db, username, password)
        except Exception as exc:
            messagebox.showerror("Authentication Error", str(exc), parent=self)
            return
        if not session:
            messagebox.showerror("Sign In Failed", "Invalid username or password, or account is disabled.", parent=self)
            return
        self.session = session
        self.destroy()

    def _open_db_settings(self) -> None:
        dlg = DatabaseConfigDialog(self, self.db.config)
        self.wait_window(dlg)
        if dlg.result_config is not None:
            self.db.close()
            self.db.config = dlg.result_config
            self.db.connect()
            ensure_default_admin(self.db)
            self.db_label.config(text=f"Database: {self.db.backend.upper()}")

    def _on_close(self) -> None:
        self.session = None
        self.destroy()
