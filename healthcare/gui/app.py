"""Main Tkinter Desktop Application for Ayush Healthcare Management System."""

from __future__ import annotations

import json
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Any

from healthcare import auth, operations as ops
from healthcare.config import DatabaseConfig, save_config
from healthcare.database import DatabaseError, DatabaseManager
from healthcare.gui.login_window import DatabaseConfigDialog, LoginWindow
from healthcare.gui.modals import (
    AppointmentModal,
    BillingModal,
    DoctorModal,
    PatientModal,
    PrescriptionModal,
    show_patient_profile_modal,
)
from healthcare.gui.theme import FONT_FAMILY, PALETTE, PaginatedTable, apply_styles
from healthcare.validators import VALID_APPT_STATUSES, VALID_GENDERS, VALID_PAYMENT_STATUSES, VALID_ROLES, ValidationError


class HealthcareApp:
    """Main desktop application controller."""

    def __init__(self, db: DatabaseManager, session: auth.UserSession) -> None:
        self.db = db
        self.session = session
        self.root = tk.Tk()
        self.root.title(f"{db.config.hospital_name} — {session.full_name} ({session.role})")
        self.root.geometry("1280x780")
        self.root.minsize(1060, 680)
        self.root.configure(bg=PALETTE["bg"])
        apply_styles(self.root)

        self.nav_buttons: dict[str, tk.Button] = {}
        self.current_view = ""
        self._build_shell()
        self.show_view("dashboard")

    def run(self) -> None:
        self.root.mainloop()

    # ------------------------------------------------------------------
    # Shell Layout (Sidebar + Header + Content Area)
    # ------------------------------------------------------------------
    def _build_shell(self) -> None:
        sidebar = tk.Frame(self.root, bg=PALETTE["navy"], width=230)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=PALETTE["navy"], pady=22, padx=18)
        brand.pack(fill="x")
        tk.Label(brand, text="✚  AYUSH HMS", font=(FONT_FAMILY, 15, "bold"), bg=PALETTE["navy"], fg="white").pack(anchor="w")
        tk.Label(brand, text="Healthcare Suite", font=(FONT_FAMILY, 9), bg=PALETTE["navy"], fg="#93C5FD").pack(anchor="w")

        nav_items = [
            ("dashboard", "🏠  Dashboard"),
            ("patients", "🧑  Patients"),
            ("appointments", "📅  Appointments"),
            ("doctors", "🩺  Doctors"),
            ("prescriptions", "💊  Prescriptions"),
            ("billing", "💳  Billing & Invoices"),
            ("settings", "⚙  Settings & Admin"),
        ]
        for key, label in nav_items:
            btn = tk.Button(
                sidebar,
                text=label,
                anchor="w",
                padx=20,
                pady=12,
                font=(FONT_FAMILY, 10, "bold"),
                bg=PALETTE["navy"],
                fg="#CBD5E1",
                activebackground=PALETTE["navy_hover"],
                activeforeground="white",
                bd=0,
                cursor="hand2",
                command=lambda k=key: self.show_view(k),
            )
            btn.pack(fill="x", padx=8, pady=2)
            self.nav_buttons[key] = btn

        # Footer user info
        foot = tk.Frame(sidebar, bg="#071B2F", padx=16, pady=12)
        foot.pack(side="bottom", fill="x")
        tk.Label(foot, text=self.session.full_name, font=(FONT_FAMILY, 9, "bold"), bg="#071B2F", fg="white").pack(anchor="w")
        tk.Label(
            foot,
            text=f"{self.session.role} • {self.db.backend.upper()}",
            font=(FONT_FAMILY, 8),
            bg="#071B2F",
            fg="#93C5FD",
        ).pack(anchor="w")

        # Main right area
        right = tk.Frame(self.root, bg=PALETTE["bg"])
        right.pack(side="left", fill="both", expand=True)

        header = tk.Frame(right, bg=PALETTE["card"], height=58, highlightbackground=PALETTE["border"], highlightthickness=1)
        header.pack(fill="x")
        header.pack_propagate(False)
        self.header_title = tk.Label(header, text="Dashboard", font=(FONT_FAMILY, 15, "bold"), bg=PALETTE["card"], fg=PALETTE["navy"])
        self.header_title.pack(side="left", padx=22)

        ttk.Button(header, text="Refresh", style="Secondary.TButton", command=lambda: self.show_view(self.current_view)).pack(side="right", padx=(6, 18), pady=10)
        ttk.Button(header, text="Change Password", style="Secondary.TButton", command=self._change_my_password).pack(side="right", padx=6, pady=10)

        self.content = tk.Frame(right, bg=PALETTE["bg"])
        self.content.pack(fill="both", expand=True, padx=20, pady=18)

    def _clear_content(self) -> None:
        for w in self.content.winfo_children():
            w.destroy()

    def show_view(self, name: str) -> None:
        self.current_view = name
        for k, btn in self.nav_buttons.items():
            if k == name:
                btn.configure(bg=PALETTE["navy_active"], fg="white")
            else:
                btn.configure(bg=PALETTE["navy"], fg="#CBD5E1")

        self._clear_content()
        titles = {
            "dashboard": "Hospital Dashboard",
            "patients": "Patient Records",
            "appointments": "Appointment Scheduling",
            "doctors": "Doctor Directory",
            "prescriptions": "Digital Prescriptions",
            "billing": "Billing & Revenue",
            "settings": "Settings & Administration",
        }
        self.header_title.config(text=titles.get(name, "Dashboard"))

        builders = {
            "dashboard": self._build_dashboard,
            "patients": self._build_patients,
            "appointments": self._build_appointments,
            "doctors": self._build_doctors,
            "prescriptions": self._build_prescriptions,
            "billing": self._build_billing,
            "settings": self._build_settings,
        }
        builders[name]()

    # ------------------------------------------------------------------
    # 1. Dashboard View
    # ------------------------------------------------------------------
    def _build_dashboard(self) -> None:
        metrics = ops.get_dashboard_metrics(self.db)
        cur = self.db.config.currency_symbol

        kpi_row = tk.Frame(self.content, bg=PALETTE["bg"])
        kpi_row.pack(fill="x", pady=(0, 16))
        for i in range(4):
            kpi_row.columnconfigure(i, weight=1, uniform="kpi")

        cards = [
            ("Total Patients", f"{metrics['total_patients']:,}", "Registered in hospital", "#1D6FE8"),
            ("Today's Appointments", f"{metrics['todays_appointments']:,}", "Scheduled for today", "#0EA5E9"),
            ("Total Doctors", f"{metrics['total_doctors']:,}", "Active specialists", "#6366F1"),
            ("Total Revenue", f"{cur} {metrics['total_revenue']:,.2f}", f"Pending: {cur} {metrics['pending_revenue']:,.2f}", "#10B981"),
        ]
        for idx, (title, value, sub, accent) in enumerate(cards):
            card = tk.Frame(kpi_row, bg=PALETTE["card"], padx=18, pady=16, highlightbackground=PALETTE["border"], highlightthickness=1)
            card.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 8, 0 if idx == 3 else 8))
            tk.Frame(card, bg=accent, height=4).pack(fill="x", pady=(0, 10))
            tk.Label(card, text=title, font=(FONT_FAMILY, 10, "bold"), bg=PALETTE["card"], fg=PALETTE["muted"]).pack(anchor="w")
            tk.Label(card, text=value, font=(FONT_FAMILY, 22, "bold"), bg=PALETTE["card"], fg=PALETTE["navy"]).pack(anchor="w", pady=(4, 2))
            tk.Label(card, text=sub, font=(FONT_FAMILY, 9), bg=PALETTE["card"], fg=PALETTE["muted"]).pack(anchor="w")

        # Bottom split: Upcoming Appointments + Patient Overview Chart
        split = tk.Frame(self.content, bg=PALETTE["bg"])
        split.pack(fill="both", expand=True)
        split.columnconfigure(0, weight=3)
        split.columnconfigure(1, weight=2)
        split.rowconfigure(0, weight=1)

        # Upcoming Appointments
        up_card = tk.Frame(split, bg=PALETTE["card"], padx=16, pady=14, highlightbackground=PALETTE["border"], highlightthickness=1)
        up_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(up_card, text="Upcoming Appointments", font=(FONT_FAMILY, 12, "bold"), bg=PALETTE["card"], fg=PALETTE["navy"]).pack(anchor="w", pady=(0, 10))

        cols = ("Appt_Date", "Appt_Time", "Pt_Name", "Dr_Name", "Appt_Status")
        tree = ttk.Treeview(up_card, columns=cols, show="headings")
        for col, heading, w in [("Appt_Date", "Date", 100), ("Appt_Time", "Time", 90), ("Pt_Name", "Patient", 150), ("Dr_Name", "Doctor", 150), ("Appt_Status", "Status", 95)]:
            tree.heading(col, text=heading)
            tree.column(col, width=w)
        for row in metrics["upcoming_appointments"]:
            tree.insert("", "end", values=[row.get(c, "") for c in cols])
        tree.pack(fill="both", expand=True)

        # Patient Overview 7-Day Trend Chart
        chart_card = tk.Frame(split, bg=PALETTE["card"], padx=16, pady=14, highlightbackground=PALETTE["border"], highlightthickness=1)
        chart_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        tk.Label(chart_card, text="Patient Overview (7-Day Appointments)", font=(FONT_FAMILY, 12, "bold"), bg=PALETTE["card"], fg=PALETTE["navy"]).pack(anchor="w", pady=(0, 10))

        canvas = tk.Canvas(chart_card, bg=PALETTE["card"], highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        canvas.bind("<Configure>", lambda _e: self._draw_trend_chart(canvas, metrics["weekly_trend"]))

        # Quick welcome footer
        banner = tk.Frame(self.content, bg="#EFF6FF", padx=16, pady=12, highlightbackground="#BFDBFE", highlightthickness=1)
        banner.pack(fill="x", pady=(14, 0))
        tk.Label(
            banner,
            text=f"Welcome to {self.db.config.hospital_name}. Manage massive patient, doctor, appointment, prescription & billing records effortlessly.",
            font=(FONT_FAMILY, 10),
            bg="#EFF6FF",
            fg=PALETTE["navy"],
        ).pack(side="left")
        ttk.Button(banner, text="+ Quick Book Appointment", style="Primary.TButton", command=lambda: AppointmentModal(self.root, self.db, self.session.username, on_saved=lambda: self.show_view("dashboard"))).pack(side="right")

    def _draw_trend_chart(self, canvas: tk.Canvas, trend: list[tuple[str, int]]) -> None:
        canvas.delete("all")
        w = max(220, canvas.winfo_width())
        h = max(180, canvas.winfo_height())
        pad_l, pad_r, pad_t, pad_b = 36, 20, 20, 34
        plot_w = w - pad_l - pad_r
        plot_h = h - pad_t - pad_b
        max_v = max([v for _, v in trend] + [5])

        # Gridlines
        for step in range(5):
            y = pad_t + (plot_h * step / 4)
            canvas.create_line(pad_l, y, w - pad_r, y, fill="#E2E8F0", dash=(3, 3))
            val = int(round(max_v * (4 - step) / 4))
            canvas.create_text(pad_l - 8, y, text=str(val), anchor="e", fill=PALETTE["muted"], font=(FONT_FAMILY, 8))

        pts: list[tuple[float, float]] = []
        n = max(1, len(trend) - 1)
        for idx, (label, val) in enumerate(trend):
            x = pad_l + (plot_w * idx / n)
            y = pad_t + plot_h - (plot_h * val / max_v)
            pts.append((x, y))
            canvas.create_text(x, h - 14, text=label, fill=PALETTE["muted"], font=(FONT_FAMILY, 9))

        if len(pts) >= 2:
            poly = [(pts[0][0], pad_t + plot_h), *pts, (pts[-1][0], pad_t + plot_h)]
            flat_poly = [coord for p in poly for coord in p]
            canvas.create_polygon(flat_poly, fill="#DBEAFE", outline="")
            flat_line = [coord for p in pts for coord in p]
            canvas.create_line(flat_line, fill=PALETTE["primary"], width=3, smooth=True)

        for (x, y), (_, val) in zip(pts, trend):
            canvas.create_oval(x - 4, y - 4, x + 4, y + 4, fill=PALETTE["primary"], outline="white", width=2)
            canvas.create_text(x, y - 12, text=str(val), fill=PALETTE["navy"], font=(FONT_FAMILY, 8, "bold"))

    # ------------------------------------------------------------------
    # 2. Patients View
    # ------------------------------------------------------------------
    def _build_patients(self) -> None:
        bar = tk.Frame(self.content, bg=PALETTE["bg"])
        bar.pack(fill="x", pady=(0, 10))

        search_var = tk.StringVar()
        gender_var = tk.StringVar(value="All")
        ttk.Entry(bar, textvariable=search_var, width=32).pack(side="left", padx=(0, 8), ipady=3)
        ttk.Combobox(bar, textvariable=gender_var, values=["All", *VALID_GENDERS], state="readonly", width=12).pack(side="left", padx=(0, 8))

        table = PaginatedTable(
            self.content,
            [
                ("Pt_Code", "Patient Code", 105),
                ("Pt_Name", "Patient Name", 170),
                ("Health_Issue", "Health Issue", 160),
                ("Gender", "Gender", 80),
                ("Age", "Age", 55),
                ("Blood_Group", "Blood", 65),
                ("Phone", "Phone", 125),
                ("City", "City", 110),
            ],
            page_size=50,
            on_double_click=lambda row: show_patient_profile_modal(self.root, self.db, row["Pt_Code"]),
        )

        def load_page(limit: int = 50, offset: int = 0) -> None:
            rows, total = ops.list_patients(self.db, search=search_var.get(), gender=gender_var.get(), limit=limit, offset=offset)
            table.set_data(rows, total)

        def reset_and_load(*_args: Any) -> None:
            table.reset_page()
            load_page(table.page_size, 0)

        table.set_page_callback(load_page)
        ttk.Button(bar, text="Search", style="Secondary.TButton", command=reset_and_load).pack(side="left")

        ttk.Button(bar, text="+ Add Patient", style="Primary.TButton", command=lambda: PatientModal(self.root, self.db, self.session.username, on_saved=reset_and_load)).pack(side="right")
        ttk.Button(bar, text="Export CSV", style="Secondary.TButton", command=lambda: self._export_csv(ops.list_patients(self.db, search=search_var.get(), gender=gender_var.get(), limit=100000, offset=0)[0], "patients.csv")).pack(side="right", padx=6)
        ttk.Button(bar, text="Delete", style="Danger.TButton", command=lambda: self._delete_selected(table, "Pt_Code", ops.delete_patient, reset_and_load)).pack(side="right", padx=6)
        ttk.Button(bar, text="Edit", style="Secondary.TButton", command=lambda: self._edit_patient(table, reset_and_load)).pack(side="right", padx=6)
        ttk.Button(bar, text="View Profile", style="Secondary.TButton", command=lambda: self._view_patient(table)).pack(side="right", padx=6)

        table.pack(fill="both", expand=True)
        load_page(50, 0)

    def _edit_patient(self, table: PaginatedTable, reload_cb) -> None:
        row = table.selected_row()
        if not row:
            messagebox.showinfo("Select Patient", "Please select a patient row first.", parent=self.root)
            return
        PatientModal(self.root, self.db, self.session.username, existing=row, on_saved=reload_cb)

    def _view_patient(self, table: PaginatedTable) -> None:
        row = table.selected_row()
        if not row:
            messagebox.showinfo("Select Patient", "Please select a patient row first.", parent=self.root)
            return
        show_patient_profile_modal(self.root, self.db, row["Pt_Code"])

    # ------------------------------------------------------------------
    # 3. Doctors View
    # ------------------------------------------------------------------
    def _build_doctors(self) -> None:
        bar = tk.Frame(self.content, bg=PALETTE["bg"])
        bar.pack(fill="x", pady=(0, 10))
        search_var = tk.StringVar()
        ttk.Entry(bar, textvariable=search_var, width=32).pack(side="left", padx=(0, 8), ipady=3)

        table = PaginatedTable(
            self.content,
            [
                ("Dr_ID", "Doctor ID", 95),
                ("Dr_Name", "Doctor Name", 180),
                ("Specialisation", "Specialisation", 140),
                ("Department", "Department", 130),
                ("Qualification", "Qualification", 130),
                ("Phone", "Phone", 125),
                ("Consultation_Fee", "Fee (₹)", 80),
                ("Availability", "Status", 95),
                ("DOJ", "DOJ", 95),
            ],
            page_size=50,
        )

        def load_page(limit: int = 50, offset: int = 0) -> None:
            rows, total = ops.list_doctors(self.db, search=search_var.get(), limit=limit, offset=offset)
            table.set_data(rows, total)

        def reset_and_load() -> None:
            table.reset_page()
            load_page(table.page_size, 0)

        table.set_page_callback(load_page)
        ttk.Button(bar, text="Search", style="Secondary.TButton", command=reset_and_load).pack(side="left")
        ttk.Button(bar, text="+ Add Doctor", style="Primary.TButton", command=lambda: DoctorModal(self.root, self.db, self.session.username, on_saved=reset_and_load)).pack(side="right")
        ttk.Button(bar, text="Export CSV", style="Secondary.TButton", command=lambda: self._export_csv(ops.list_doctors(self.db, search=search_var.get(), limit=100000, offset=0)[0], "doctors.csv")).pack(side="right", padx=6)
        ttk.Button(bar, text="Delete", style="Danger.TButton", command=lambda: self._delete_selected(table, "Dr_ID", ops.delete_doctor, reset_and_load)).pack(side="right", padx=6)
        ttk.Button(bar, text="Edit", style="Secondary.TButton", command=lambda: self._edit_doctor(table, reset_and_load)).pack(side="right", padx=6)

        table.pack(fill="both", expand=True)
        load_page(50, 0)

    def _edit_doctor(self, table: PaginatedTable, reload_cb) -> None:
        row = table.selected_row()
        if not row:
            messagebox.showinfo("Select Doctor", "Please select a doctor row first.", parent=self.root)
            return
        DoctorModal(self.root, self.db, self.session.username, existing=row, on_saved=reload_cb)

    # ------------------------------------------------------------------
    # 4. Appointments View
    # ------------------------------------------------------------------
    def _build_appointments(self) -> None:
        bar = tk.Frame(self.content, bg=PALETTE["bg"])
        bar.pack(fill="x", pady=(0, 10))
        search_var = tk.StringVar()
        status_var = tk.StringVar(value="All")
        ttk.Entry(bar, textvariable=search_var, width=28).pack(side="left", padx=(0, 8), ipady=3)
        ttk.Combobox(bar, textvariable=status_var, values=["All", *VALID_APPT_STATUSES], state="readonly", width=13).pack(side="left", padx=(0, 8))

        table = PaginatedTable(
            self.content,
            [
                ("Appt_ID", "Appt ID", 95),
                ("Appt_Date", "Date", 100),
                ("Appt_Time", "Time", 90),
                ("Pt_Code", "Patient ID", 95),
                ("Pt_Name", "Patient Name", 160),
                ("Dr_Name", "Doctor Name", 160),
                ("Specialisation", "Specialisation", 130),
                ("Appt_Status", "Status", 95),
                ("Reason", "Reason", 160),
            ],
            page_size=50,
        )

        def load_page(limit: int = 50, offset: int = 0) -> None:
            rows, total = ops.list_appointments(self.db, search=search_var.get(), status=status_var.get(), limit=limit, offset=offset)
            table.set_data(rows, total)

        def reset_and_load() -> None:
            table.reset_page()
            load_page(table.page_size, 0)

        table.set_page_callback(load_page)
        ttk.Button(bar, text="Search", style="Secondary.TButton", command=reset_and_load).pack(side="left")
        ttk.Button(bar, text="+ Book Appointment", style="Primary.TButton", command=lambda: AppointmentModal(self.root, self.db, self.session.username, on_saved=reset_and_load)).pack(side="right")
        ttk.Button(bar, text="Export CSV", style="Secondary.TButton", command=lambda: self._export_csv(ops.list_appointments(self.db, search=search_var.get(), status=status_var.get(), limit=100000, offset=0)[0], "appointments.csv")).pack(side="right", padx=6)
        ttk.Button(bar, text="Delete", style="Danger.TButton", command=lambda: self._delete_selected(table, "Appt_ID", ops.delete_appointment, reset_and_load)).pack(side="right", padx=6)
        ttk.Button(bar, text="Update Status", style="Secondary.TButton", command=lambda: self._update_appt_status(table, reset_and_load)).pack(side="right", padx=6)

        table.pack(fill="both", expand=True)
        load_page(50, 0)

    def _update_appt_status(self, table: PaginatedTable, reload_cb) -> None:
        row = table.selected_row()
        if not row:
            messagebox.showinfo("Select Appointment", "Please select an appointment row first.", parent=self.root)
            return
        new_status = simpledialog.askstring(
            "Update Status",
            f"Enter new status for {row['Appt_ID']} ({', '.join(VALID_APPT_STATUSES)}):",
            initialvalue=row["Appt_Status"],
            parent=self.root,
        )
        if not new_status:
            return
        try:
            ops.update_appointment_status(self.db, row["Appt_ID"], new_status, actor=self.session.username)
        except ValidationError as exc:
            messagebox.showerror("Invalid Status", str(exc), parent=self.root)
            return
        reload_cb()

    # ------------------------------------------------------------------
    # 5. Prescriptions View
    # ------------------------------------------------------------------
    def _build_prescriptions(self) -> None:
        bar = tk.Frame(self.content, bg=PALETTE["bg"])
        bar.pack(fill="x", pady=(0, 10))
        search_var = tk.StringVar()
        ttk.Entry(bar, textvariable=search_var, width=32).pack(side="left", padx=(0, 8), ipady=3)

        table = PaginatedTable(
            self.content,
            [
                ("Rx_ID", "Rx ID", 95),
                ("Rx_Date", "Date", 100),
                ("Pt_Code", "Patient ID", 95),
                ("Pt_Name", "Patient Name", 170),
                ("Dr_Name", "Doctor Name", 170),
                ("Diagnosis", "Diagnosis", 220),
                ("Follow_Up_Date", "Follow-Up", 105),
            ],
            page_size=50,
            on_double_click=self._view_rx,
        )

        def load_page(limit: int = 50, offset: int = 0) -> None:
            rows, total = ops.list_prescriptions(self.db, search=search_var.get(), limit=limit, offset=offset)
            table.set_data(rows, total)

        def reset_and_load() -> None:
            table.reset_page()
            load_page(table.page_size, 0)

        table.set_page_callback(load_page)
        ttk.Button(bar, text="Search", style="Secondary.TButton", command=reset_and_load).pack(side="left")
        ttk.Button(bar, text="+ New Prescription", style="Primary.TButton", command=lambda: PrescriptionModal(self.root, self.db, self.session.username, on_saved=reset_and_load)).pack(side="right")
        ttk.Button(bar, text="View Details", style="Secondary.TButton", command=lambda: self._view_rx(table.selected_row())).pack(side="right", padx=6)

        table.pack(fill="both", expand=True)
        load_page(50, 0)

    def _view_rx(self, row: dict[str, Any] | None) -> None:
        if not row:
            messagebox.showinfo("Select Prescription", "Please select a prescription first.", parent=self.root)
            return
        try:
            meds = json.loads(row.get("Medicines_JSON") or "[]")
        except Exception:
            meds = []
        med_lines = "\n".join(f"• {m.get('name')} — {m.get('dosage')} ({m.get('duration')})" for m in meds) or "None"
        messagebox.showinfo(
            f"Prescription {row['Rx_ID']}",
            f"Patient: {row['Pt_Name']} ({row['Pt_Code']})\n"
            f"Doctor: {row['Dr_Name']}\n"
            f"Date: {row['Rx_Date']}  |  Follow-Up: {row.get('Follow_Up_Date') or 'N/A'}\n"
            f"Diagnosis: {row['Diagnosis']}\n\nMedicines:\n{med_lines}\n\n"
            f"Instructions: {row.get('Instructions') or 'None'}",
            parent=self.root,
        )

    # ------------------------------------------------------------------
    # 6. Billing View
    # ------------------------------------------------------------------
    def _build_billing(self) -> None:
        bar = tk.Frame(self.content, bg=PALETTE["bg"])
        bar.pack(fill="x", pady=(0, 10))
        search_var = tk.StringVar()
        status_var = tk.StringVar(value="All")
        ttk.Entry(bar, textvariable=search_var, width=28).pack(side="left", padx=(0, 8), ipady=3)
        ttk.Combobox(bar, textvariable=status_var, values=["All", *VALID_PAYMENT_STATUSES], state="readonly", width=13).pack(side="left", padx=(0, 8))

        table = PaginatedTable(
            self.content,
            [
                ("Bill_ID", "Invoice ID", 95),
                ("Bill_Date", "Date", 100),
                ("Pt_Code", "Patient ID", 95),
                ("Pt_Name", "Patient Name", 170),
                ("Consultation_Fee", "Consult (₹)", 95),
                ("Medicine_Cost", "Medicine (₹)", 95),
                ("Lab_Cost", "Lab (₹)", 85),
                ("Total_Amount", "Total (₹)", 100),
                ("Payment_Status", "Status", 90),
                ("Payment_Method", "Method", 95),
            ],
            page_size=50,
        )

        def load_page(limit: int = 50, offset: int = 0) -> None:
            rows, total = ops.list_bills(self.db, search=search_var.get(), payment_status=status_var.get(), limit=limit, offset=offset)
            table.set_data(rows, total)

        def reset_and_load() -> None:
            table.reset_page()
            load_page(table.page_size, 0)

        table.set_page_callback(load_page)
        ttk.Button(bar, text="Search", style="Secondary.TButton", command=reset_and_load).pack(side="left")
        ttk.Button(bar, text="+ New Invoice", style="Primary.TButton", command=lambda: BillingModal(self.root, self.db, self.session.username, on_saved=reset_and_load)).pack(side="right")
        ttk.Button(bar, text="Export PDF Invoice", style="Secondary.TButton", command=lambda: self._export_pdf(table)).pack(side="right", padx=6)
        ttk.Button(bar, text="Mark Paid", style="Secondary.TButton", command=lambda: self._mark_bill_paid(table, reset_and_load)).pack(side="right", padx=6)

        table.pack(fill="both", expand=True)
        load_page(50, 0)

    def _mark_bill_paid(self, table: PaginatedTable, reload_cb) -> None:
        row = table.selected_row()
        if not row:
            messagebox.showinfo("Select Invoice", "Please select an invoice row first.", parent=self.root)
            return
        ops.update_bill_status(self.db, row["Bill_ID"], "Paid", row.get("Payment_Method") or "Cash", actor=self.session.username)
        reload_cb()

    def _export_pdf(self, table: PaginatedTable) -> None:
        row = table.selected_row()
        if not row:
            messagebox.showinfo("Select Invoice", "Please select an invoice row first.", parent=self.root)
            return
        dest = filedialog.asksaveasfilename(
            title="Save Invoice",
            initialfile=f"{row['Bill_ID']}.pdf",
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
        )
        if not dest:
            return
        out = ops.export_invoice_pdf(self.db, row["Bill_ID"], dest, self.db.config.hospital_name)
        messagebox.showinfo("Exported", f"Invoice saved to:\n{out}", parent=self.root)

    # ------------------------------------------------------------------
    # 7. Settings & Admin View
    # ------------------------------------------------------------------
    def _build_settings(self) -> None:
        grid = tk.Frame(self.content, bg=PALETTE["bg"])
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        # Left card: Database & Backup
        left = tk.Frame(grid, bg=PALETTE["card"], padx=20, pady=18, highlightbackground=PALETTE["border"], highlightthickness=1)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        tk.Label(left, text="Database & Maintenance", font=(FONT_FAMILY, 13, "bold"), bg=PALETTE["card"], fg=PALETTE["navy"]).pack(anchor="w", pady=(0, 8))
        tk.Label(left, text=f"Active Backend: {self.db.backend.upper()}", font=(FONT_FAMILY, 10), bg=PALETTE["card"], fg=PALETTE["muted"]).pack(anchor="w", pady=(0, 12))

        ttk.Button(left, text="Configure SQLite / MySQL Connection", style="Primary.TButton", command=self._configure_db).pack(fill="x", pady=4)
        ttk.Button(left, text="Backup Database (SQLite)", style="Secondary.TButton", command=self._backup_db).pack(fill="x", pady=4)
        ttk.Button(left, text="Restore Database (SQLite)", style="Secondary.TButton", command=self._restore_db).pack(fill="x", pady=4)
        ttk.Button(left, text="Seed 120 Sample Hospital Records", style="Secondary.TButton", command=lambda: self._seed_data(120)).pack(fill="x", pady=(14, 4))
        ttk.Button(left, text="Stress Test: Seed 1,000 Patient Records", style="Secondary.TButton", command=lambda: self._seed_data(1000)).pack(fill="x", pady=4)

        # Right card: Staff Users
        right = tk.Frame(grid, bg=PALETTE["card"], padx=20, pady=18, highlightbackground=PALETTE["border"], highlightthickness=1)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        tk.Label(right, text="Staff Accounts & Access Control", font=(FONT_FAMILY, 13, "bold"), bg=PALETTE["card"], fg=PALETTE["navy"]).pack(anchor="w", pady=(0, 8))

        cols = ("User_ID", "Username", "Full_Name", "Role", "Is_Active")
        user_tree = ttk.Treeview(right, columns=cols, show="headings", height=10)
        for c in cols:
            user_tree.heading(c, text=c)
            user_tree.column(c, width=100)
        for u in auth.list_users(self.db):
            user_tree.insert("", "end", values=[u["User_ID"], u["Username"], u["Full_Name"], u["Role"], "Active" if u["Is_Active"] else "Disabled"])
        user_tree.pack(fill="both", expand=True, pady=(0, 10))

        if self.session.role == "Admin":
            ttk.Button(right, text="+ Create Staff User", style="Primary.TButton", command=self._create_staff_user).pack(side="right")

    def _configure_db(self) -> None:
        dlg = DatabaseConfigDialog(self.root, self.db.config)
        self.root.wait_window(dlg)
        if dlg.result_config is not None:
            self.db.close()
            self.db.config = dlg.result_config
            self.db.connect()
            auth.ensure_default_admin(self.db)
            self.show_view("settings")

    def _backup_db(self) -> None:
        dest = filedialog.asksaveasfilename(title="Backup SQLite Database", initialfile="healthcare_backup.db", defaultextension=".db")
        if not dest:
            return
        try:
            out = self.db.backup_sqlite(dest)
            messagebox.showinfo("Backup Complete", f"Database backed up to:\n{out}", parent=self.root)
        except DatabaseError as exc:
            messagebox.showerror("Backup Error", str(exc), parent=self.root)

    def _restore_db(self) -> None:
        src = filedialog.askopenfilename(title="Select SQLite Backup File", filetypes=[("SQLite DB", "*.db"), ("All files", "*.*")])
        if not src:
            return
        if not messagebox.askyesno("Confirm Restore", "This will replace the current SQLite database. Continue?", parent=self.root):
            return
        try:
            self.db.restore_sqlite(src)
            messagebox.showinfo("Restored", "Database restored successfully.", parent=self.root)
            self.show_view("dashboard")
        except DatabaseError as exc:
            messagebox.showerror("Restore Error", str(exc), parent=self.root)

    def _seed_data(self, count: int) -> None:
        res = ops.seed_sample_data(self.db, num_patients=count, actor=self.session.username)
        messagebox.showinfo(
            "Sample Data Added",
            f"Added {res['doctors']} doctors, {res['patients']} patients, {res['appointments']} appointments, {res['bills']} bills.",
            parent=self.root,
        )
        self.show_view("dashboard")

    def _create_staff_user(self) -> None:
        uname = simpledialog.askstring("New Staff User", "Username:", parent=self.root)
        if not uname:
            return
        fname = simpledialog.askstring("New Staff User", "Full Name:", parent=self.root)
        if not fname:
            return
        role = simpledialog.askstring("New Staff User", f"Role ({', '.join(VALID_ROLES)}):", initialvalue="Receptionist", parent=self.root)
        if not role:
            return
        pw = simpledialog.askstring("New Staff User", "Password (min 4 chars):", show="*", parent=self.root)
        if not pw:
            return
        try:
            auth.create_user(self.db, uname, fname, role, pw, actor=self.session.username)
            self.show_view("settings")
        except ValidationError as exc:
            messagebox.showerror("Error", str(exc), parent=self.root)

    def _change_my_password(self) -> None:
        pw = simpledialog.askstring("Change Password", "Enter new password (min 4 chars):", show="*", parent=self.root)
        if not pw:
            return
        try:
            auth.change_password(self.db, self.session.username, pw, actor=self.session.username)
            messagebox.showinfo("Updated", "Your password has been updated.", parent=self.root)
        except ValidationError as exc:
            messagebox.showerror("Error", str(exc), parent=self.root)

    # ------------------------------------------------------------------
    # Shared Helpers
    # ------------------------------------------------------------------
    def _delete_selected(self, table: PaginatedTable, id_key: str, del_fn, reload_cb) -> None:
        row = table.selected_row()
        if not row:
            messagebox.showinfo("Select Record", "Please select a row to delete.", parent=self.root)
            return
        rec_id = row[id_key]
        if not messagebox.askyesno("Confirm Delete", f"Delete record '{rec_id}'?", parent=self.root):
            return
        del_fn(self.db, rec_id, actor=self.session.username)
        reload_cb()

    def _export_csv(self, rows: list[dict[str, Any]], default_name: str) -> None:
        dest = filedialog.asksaveasfilename(title="Export CSV", initialfile=default_name, defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if not dest:
            return
        out = ops.export_rows_to_csv(rows, dest)
        messagebox.showinfo("Exported", f"Exported {len(rows):,} records to:\n{out}", parent=self.root)


def launch_gui() -> None:
    """Entry point to launch the desktop GUI application."""
    db = DatabaseManager()
    try:
        db.connect()
        auth.ensure_default_admin(db)
    except DatabaseError as exc:
        # Fall back to SQLite if MySQL isn't running so the app never crashes on startup
        cfg = db.config
        cfg.backend = "sqlite"
        save_config(cfg)
        db = DatabaseManager(cfg)
        db.connect()
        auth.ensure_default_admin(db)
        tmp = tk.Tk()
        tmp.withdraw()
        messagebox.showwarning("Database Fallback", f"MySQL unavailable ({exc}).\nSwitched to built-in SQLite.")
        tmp.destroy()

    root = tk.Tk()
    root.withdraw()
    login = LoginWindow(root, db)
    root.wait_window(login)
    session = login.session
    root.destroy()

    if session is None:
        db.close()
        return

    app = HealthcareApp(db, session)
    app.run()
    db.close()
