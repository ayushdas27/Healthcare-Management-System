"""Modal dialogs for creating, editing, and inspecting hospital records."""

from __future__ import annotations

import json
import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk
from typing import Any

from healthcare import operations as ops
from healthcare.database import DatabaseManager
from healthcare.gui.theme import FONT_FAMILY, PALETTE
from healthcare.validators import (
    VALID_APPT_STATUSES,
    VALID_BLOOD_GROUPS,
    VALID_GENDERS,
    VALID_PAYMENT_METHODS,
    VALID_PAYMENT_STATUSES,
    ValidationError,
)


def _build_modal_shell(parent: tk.Misc, title: str, width: int = 540, height: int = 540) -> tuple[tk.Toplevel, tk.Frame]:
    win = tk.Toplevel(parent)
    win.title(title)
    win.geometry(f"{width}x{height}")
    win.configure(bg=PALETTE["bg"])
    win.transient(parent)
    win.grab_set()
    card = tk.Frame(win, bg=PALETTE["card"], padx=22, pady=18, highlightbackground=PALETTE["border"], highlightthickness=1)
    card.pack(fill="both", expand=True, padx=14, pady=14)
    tk.Label(card, text=title, font=(FONT_FAMILY, 13, "bold"), bg=PALETTE["card"], fg=PALETTE["navy"]).pack(anchor="w", pady=(0, 12))
    return win, card


class DoctorModal:
    def __init__(self, parent: tk.Misc, db: DatabaseManager, actor: str, existing: dict[str, Any] | None = None, on_saved=None) -> None:
        self.db = db
        self.actor = actor
        self.existing = existing
        self.on_saved = on_saved
        title = f"Edit Doctor ({existing['Dr_ID']})" if existing else "Add New Doctor"
        self.win, card = _build_modal_shell(parent, title, 520, 560)

        form = tk.Frame(card, bg=PALETTE["card"])
        form.pack(fill="both", expand=True)
        form.columnconfigure(1, weight=1)

        def val(key: str, default: str = "") -> str:
            return str(existing.get(key, default) or default) if existing else default

        specs = [
            ("Doctor ID (blank = auto)", "dr_id", val("Dr_ID")),
            ("Doctor Name *", "dr_name", val("Dr_Name")),
            ("Primary Specialisation *", "specialisation", val("Specialisation")),
            ("Extra Specialisations", "extra_spec", val("Extra_Specialisations")),
            ("Qualification", "qualification", val("Qualification")),
            ("Department", "department", val("Department", "General Medicine")),
            ("Phone", "phone", val("Phone")),
            ("Email", "email", val("Email")),
            ("Consultation Fee (₹)", "fee", val("Consultation_Fee", "500")),
            ("Date of Joining (YYYY-MM-DD) *", "doj", val("DOJ", date.today().isoformat())),
        ]
        self.inputs: dict[str, tk.Widget] = {}
        for idx, (label, key, default_val) in enumerate(specs):
            tk.Label(form, text=label, bg=PALETTE["card"], fg=PALETTE["text"], font=(FONT_FAMILY, 9, "bold")).grid(row=idx, column=0, sticky="w", pady=5)
            ent = ttk.Entry(form)
            ent.insert(0, default_val)
            if existing and key == "dr_id":
                ent.configure(state="disabled")
            ent.grid(row=idx, column=1, sticky="ew", padx=(12, 0), pady=5)
            self.inputs[key] = ent

        avail_row = len(specs)
        tk.Label(form, text="Availability", bg=PALETTE["card"], fg=PALETTE["text"], font=(FONT_FAMILY, 9, "bold")).grid(row=avail_row, column=0, sticky="w", pady=5)
        self.avail_cb = ttk.Combobox(form, values=["Available", "On Leave", "Busy"], state="readonly")
        self.avail_cb.set(val("Availability", "Available"))
        self.avail_cb.grid(row=avail_row, column=1, sticky="ew", padx=(12, 0), pady=5)

        btns = tk.Frame(card, bg=PALETTE["card"])
        btns.pack(fill="x", pady=(14, 0))
        ttk.Button(btns, text="Save Doctor", style="Primary.TButton", command=self._save).pack(side="right")
        ttk.Button(btns, text="Cancel", style="Secondary.TButton", command=self.win.destroy).pack(side="right", padx=(0, 8))

    def _save(self) -> None:
        g = lambda k: self.inputs[k].get()  # type: ignore[attr-defined]
        try:
            if self.existing:
                ops.update_doctor(
                    self.db, self.existing["Dr_ID"], g("dr_name"), g("specialisation"), g("doj"),
                    extra_specialisations=g("extra_spec"), qualification=g("qualification"),
                    department=g("department"), phone=g("phone"), email=g("email"),
                    consultation_fee=g("fee"), availability=self.avail_cb.get(), actor=self.actor,
                )
            else:
                ops.add_doctor(
                    self.db, g("dr_id"), g("dr_name"), g("specialisation"), g("doj"),
                    extra_specialisations=g("extra_spec"), qualification=g("qualification"),
                    department=g("department"), phone=g("phone"), email=g("email"),
                    consultation_fee=g("fee"), availability=self.avail_cb.get(), actor=self.actor,
                )
        except ValidationError as exc:
            messagebox.showerror("Validation Error", str(exc), parent=self.win)
            return
        if self.on_saved:
            self.on_saved()
        self.win.destroy()


class PatientModal:
    def __init__(self, parent: tk.Misc, db: DatabaseManager, actor: str, existing: dict[str, Any] | None = None, on_saved=None) -> None:
        self.db = db
        self.actor = actor
        self.existing = existing
        self.on_saved = on_saved
        title = f"Edit Patient ({existing['Pt_Code']})" if existing else "Register New Patient"
        self.win, card = _build_modal_shell(parent, title, 560, 650)

        form = tk.Frame(card, bg=PALETTE["card"])
        form.pack(fill="both", expand=True)
        form.columnconfigure(1, weight=1)

        def val(key: str, default: str = "") -> str:
            return str(existing.get(key, default) or default) if existing else default

        self.inputs: dict[str, ttk.Entry] = {}
        rows = [
            ("Patient Code (blank = auto)", "pt_code", val("Pt_Code")),
            ("Full Name *", "pt_name", val("Pt_Name")),
            ("Primary Health Issue *", "health_issue", val("Health_Issue")),
            ("Age *", "age", val("Age")),
            ("City *", "city", val("City")),
            ("Phone", "phone", val("Phone")),
            ("Emergency Contact", "emergency", val("Emergency_Contact")),
            ("Date of Birth (YYYY-MM-DD)", "dob", val("DOB")),
            ("Allergies", "allergies", val("Allergies")),
            ("Medical History", "history", val("Medical_History")),
            ("Address", "address", val("Address")),
        ]
        for idx, (label, key, dval) in enumerate(rows):
            tk.Label(form, text=label, bg=PALETTE["card"], fg=PALETTE["text"], font=(FONT_FAMILY, 9, "bold")).grid(row=idx, column=0, sticky="w", pady=4)
            ent = ttk.Entry(form)
            ent.insert(0, dval)
            if existing and key == "pt_code":
                ent.configure(state="disabled")
            ent.grid(row=idx, column=1, sticky="ew", padx=(12, 0), pady=4)
            self.inputs[key] = ent

        r_idx = len(rows)
        tk.Label(form, text="Gender *", bg=PALETTE["card"], fg=PALETTE["text"], font=(FONT_FAMILY, 9, "bold")).grid(row=r_idx, column=0, sticky="w", pady=4)
        self.gender_cb = ttk.Combobox(form, values=list(VALID_GENDERS), state="readonly")
        self.gender_cb.set(val("Gender", "Male"))
        self.gender_cb.grid(row=r_idx, column=1, sticky="ew", padx=(12, 0), pady=4)

        tk.Label(form, text="Blood Group", bg=PALETTE["card"], fg=PALETTE["text"], font=(FONT_FAMILY, 9, "bold")).grid(row=r_idx + 1, column=0, sticky="w", pady=4)
        self.bg_cb = ttk.Combobox(form, values=list(VALID_BLOOD_GROUPS), state="readonly")
        self.bg_cb.set(val("Blood_Group", "Unknown"))
        self.bg_cb.grid(row=r_idx + 1, column=1, sticky="ew", padx=(12, 0), pady=4)

        btns = tk.Frame(card, bg=PALETTE["card"])
        btns.pack(fill="x", pady=(14, 0))
        ttk.Button(btns, text="Save Patient", style="Primary.TButton", command=self._save).pack(side="right")
        ttk.Button(btns, text="Cancel", style="Secondary.TButton", command=self.win.destroy).pack(side="right", padx=(0, 8))

    def _save(self) -> None:
        g = lambda k: self.inputs[k].get()
        try:
            if self.existing:
                ops.update_patient(
                    self.db, self.existing["Pt_Code"], g("pt_name"), g("health_issue"),
                    self.gender_cb.get(), g("age"), g("city"),
                    medical_history=g("history"), allergies=g("allergies"), dob=g("dob"),
                    blood_group=self.bg_cb.get(), phone=g("phone"),
                    emergency_contact=g("emergency"), address=g("address"), actor=self.actor,
                )
            else:
                ops.add_patient(
                    self.db, g("pt_code"), g("pt_name"), g("health_issue"),
                    self.gender_cb.get(), g("age"), g("city"),
                    medical_history=g("history"), allergies=g("allergies"), dob=g("dob"),
                    blood_group=self.bg_cb.get(), phone=g("phone"),
                    emergency_contact=g("emergency"), address=g("address"), actor=self.actor,
                )
        except ValidationError as exc:
            messagebox.showerror("Validation Error", str(exc), parent=self.win)
            return
        if self.on_saved:
            self.on_saved()
        self.win.destroy()


def show_patient_profile_modal(parent: tk.Misc, db: DatabaseManager, pt_code: str) -> None:
    try:
        profile = ops.get_patient_profile(db, pt_code)
    except ValidationError as exc:
        messagebox.showerror("Error", str(exc), parent=parent)
        return
    p = profile["patient"]
    win, card = _build_modal_shell(parent, f"Patient Record — {p['Pt_Name']} ({p['Pt_Code']})", 680, 560)

    info = (
        f"Age/Gender: {p['Age']} yrs / {p['Gender']}   |   Blood Group: {p.get('Blood_Group', 'Unknown')}\n"
        f"City: {p['City']}   |   Phone: {p.get('Phone', '-') or '-'}   |   Emergency: {p.get('Emergency_Contact', '-') or '-'}\n"
        f"Primary Issue: {p['Health_Issue']}   |   Allergies: {p.get('Allergies', 'None') or 'None'}\n"
        f"Medical History: {p.get('Medical_History', 'None') or 'None'}"
    )
    tk.Label(card, text=info, justify="left", anchor="w", bg="#EFF6FF", fg=PALETTE["navy"], padx=12, pady=10, font=(FONT_FAMILY, 9)).pack(fill="x", pady=(0, 10))

    nb = ttk.Notebook(card)
    nb.pack(fill="both", expand=True)

    for tab_title, cols, rows in [
        (
            f"Appointments ({len(profile['appointments'])})",
            ("Appt_ID", "Appt_Date", "Appt_Time", "Dr_Name", "Appt_Status"),
            profile["appointments"],
        ),
        (
            f"Prescriptions ({len(profile['prescriptions'])})",
            ("Rx_ID", "Rx_Date", "Dr_Name", "Diagnosis"),
            profile["prescriptions"],
        ),
        (
            f"Bills ({len(profile['bills'])})",
            ("Bill_ID", "Bill_Date", "Total_Amount", "Payment_Status", "Payment_Method"),
            profile["bills"],
        ),
    ]:
        tab = tk.Frame(nb, bg=PALETTE["card"])
        nb.add(tab, text=tab_title)
        tree = ttk.Treeview(tab, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=120)
        for r in rows:
            tree.insert("", "end", values=[r.get(c, "") for c in cols])
        tree.pack(fill="both", expand=True, padx=4, pady=4)

    ttk.Button(card, text="Close", style="Secondary.TButton", command=win.destroy).pack(anchor="e", pady=(10, 0))


class AppointmentModal:
    def __init__(self, parent: tk.Misc, db: DatabaseManager, actor: str, on_saved=None) -> None:
        self.db = db
        self.actor = actor
        self.on_saved = on_saved
        self.win, card = _build_modal_shell(parent, "Book New Appointment", 520, 480)

        patients, _ = ops.list_patients(db, limit=200, offset=0)
        doctors, _ = ops.list_doctors(db, limit=200, offset=0)
        pt_options = [f"{p['Pt_Code']} — {p['Pt_Name']}" for p in patients]
        dr_options = [f"{d['Dr_ID']} — {d['Dr_Name']} ({d['Specialisation']})" for d in doctors]

        form = tk.Frame(card, bg=PALETTE["card"])
        form.pack(fill="both", expand=True)
        form.columnconfigure(1, weight=1)

        tk.Label(form, text="Patient *", bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=0, column=0, sticky="w", pady=6)
        self.pt_cb = ttk.Combobox(form, values=pt_options)
        if pt_options:
            self.pt_cb.set(pt_options[0])
        self.pt_cb.grid(row=0, column=1, sticky="ew", padx=(12, 0), pady=6)

        tk.Label(form, text="Doctor *", bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=1, column=0, sticky="w", pady=6)
        self.dr_cb = ttk.Combobox(form, values=dr_options)
        if dr_options:
            self.dr_cb.set(dr_options[0])
        self.dr_cb.grid(row=1, column=1, sticky="ew", padx=(12, 0), pady=6)

        tk.Label(form, text="Date (YYYY-MM-DD) *", bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=2, column=0, sticky="w", pady=6)
        self.date_ent = ttk.Entry(form)
        self.date_ent.insert(0, date.today().isoformat())
        self.date_ent.grid(row=2, column=1, sticky="ew", padx=(12, 0), pady=6)

        tk.Label(form, text="Time (e.g. 10:30 AM) *", bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=3, column=0, sticky="w", pady=6)
        self.time_cb = ttk.Combobox(form, values=["09:30 AM", "10:00 AM", "10:30 AM", "11:30 AM", "01:00 PM", "02:30 PM", "04:00 PM", "05:00 PM"])
        self.time_cb.set("10:00 AM")
        self.time_cb.grid(row=3, column=1, sticky="ew", padx=(12, 0), pady=6)

        tk.Label(form, text="Status", bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=4, column=0, sticky="w", pady=6)
        self.status_cb = ttk.Combobox(form, values=list(VALID_APPT_STATUSES), state="readonly")
        self.status_cb.set("Confirmed")
        self.status_cb.grid(row=4, column=1, sticky="ew", padx=(12, 0), pady=6)

        tk.Label(form, text="Reason / Visit Purpose", bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=5, column=0, sticky="w", pady=6)
        self.reason_ent = ttk.Entry(form)
        self.reason_ent.grid(row=5, column=1, sticky="ew", padx=(12, 0), pady=6)

        tk.Label(form, text="Notes", bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=6, column=0, sticky="w", pady=6)
        self.notes_ent = ttk.Entry(form)
        self.notes_ent.grid(row=6, column=1, sticky="ew", padx=(12, 0), pady=6)

        btns = tk.Frame(card, bg=PALETTE["card"])
        btns.pack(fill="x", pady=(14, 0))
        ttk.Button(btns, text="Book Appointment", style="Primary.TButton", command=self._save).pack(side="right")
        ttk.Button(btns, text="Cancel", style="Secondary.TButton", command=self.win.destroy).pack(side="right", padx=(0, 8))

    def _save(self) -> None:
        pt_code = self.pt_cb.get().split("—")[0].strip()
        dr_id = self.dr_cb.get().split("—")[0].strip()
        try:
            ops.book_appointment(
                self.db, pt_code, dr_id, self.date_ent.get(), self.time_cb.get(),
                appt_status=self.status_cb.get(), reason=self.reason_ent.get(),
                notes=self.notes_ent.get(), actor=self.actor,
            )
        except ValidationError as exc:
            messagebox.showerror("Booking Error", str(exc), parent=self.win)
            return
        if self.on_saved:
            self.on_saved()
        self.win.destroy()


class PrescriptionModal:
    def __init__(self, parent: tk.Misc, db: DatabaseManager, actor: str, on_saved=None) -> None:
        self.db = db
        self.actor = actor
        self.on_saved = on_saved
        self.win, card = _build_modal_shell(parent, "Create Digital Prescription", 620, 580)

        patients, _ = ops.list_patients(db, limit=200, offset=0)
        doctors, _ = ops.list_doctors(db, limit=200, offset=0)
        pt_options = [f"{p['Pt_Code']} — {p['Pt_Name']}" for p in patients]
        dr_options = [f"{d['Dr_ID']} — {d['Dr_Name']}" for d in doctors]

        top = tk.Frame(card, bg=PALETTE["card"])
        top.pack(fill="x")
        top.columnconfigure(1, weight=1)

        tk.Label(top, text="Patient *", bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=0, column=0, sticky="w", pady=4)
        self.pt_cb = ttk.Combobox(top, values=pt_options)
        if pt_options:
            self.pt_cb.set(pt_options[0])
        self.pt_cb.grid(row=0, column=1, sticky="ew", padx=(10, 0), pady=4)

        tk.Label(top, text="Doctor *", bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=1, column=0, sticky="w", pady=4)
        self.dr_cb = ttk.Combobox(top, values=dr_options)
        if dr_options:
            self.dr_cb.set(dr_options[0])
        self.dr_cb.grid(row=1, column=1, sticky="ew", padx=(10, 0), pady=4)

        tk.Label(top, text="Diagnosis *", bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=2, column=0, sticky="w", pady=4)
        self.diag_ent = ttk.Entry(top)
        self.diag_ent.grid(row=2, column=1, sticky="ew", padx=(10, 0), pady=4)

        tk.Label(top, text="Follow-Up (YYYY-MM-DD)", bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=3, column=0, sticky="w", pady=4)
        self.follow_ent = ttk.Entry(top)
        self.follow_ent.grid(row=3, column=1, sticky="ew", padx=(10, 0), pady=4)

        tk.Label(top, text="Instructions", bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=4, column=0, sticky="w", pady=4)
        self.inst_ent = ttk.Entry(top)
        self.inst_ent.grid(row=4, column=1, sticky="ew", padx=(10, 0), pady=4)

        # Medicines section
        med_hdr = tk.Frame(card, bg=PALETTE["card"])
        med_hdr.pack(fill="x", pady=(12, 4))
        tk.Label(med_hdr, text="Medicines", font=(FONT_FAMILY, 10, "bold"), bg=PALETTE["card"], fg=PALETTE["navy"]).pack(side="left")
        ttk.Button(med_hdr, text="+ Add Medicine", style="Secondary.TButton", command=self._add_med_row).pack(side="right")

        self.med_container = tk.Frame(card, bg="#F8FAFC", padx=8, pady=8)
        self.med_container.pack(fill="both", expand=True)
        self.med_rows: list[tuple[ttk.Entry, ttk.Entry, ttk.Entry]] = []
        self._add_med_row()

        btns = tk.Frame(card, bg=PALETTE["card"])
        btns.pack(fill="x", pady=(12, 0))
        ttk.Button(btns, text="Save Prescription", style="Primary.TButton", command=self._save).pack(side="right")
        ttk.Button(btns, text="Cancel", style="Secondary.TButton", command=self.win.destroy).pack(side="right", padx=(0, 8))

    def _add_med_row(self) -> None:
        row = tk.Frame(self.med_container, bg="#F8FAFC")
        row.pack(fill="x", pady=3)
        name_e = ttk.Entry(row, width=24)
        name_e.insert(0, "Medicine Name")
        name_e.pack(side="left", padx=(0, 6), fill="x", expand=True)
        dosage_e = ttk.Entry(row, width=14)
        dosage_e.insert(0, "500mg 1-0-1")
        dosage_e.pack(side="left", padx=(0, 6))
        dur_e = ttk.Entry(row, width=12)
        dur_e.insert(0, "5 days")
        dur_e.pack(side="left")
        self.med_rows.append((name_e, dosage_e, dur_e))

    def _save(self) -> None:
        pt_code = self.pt_cb.get().split("—")[0].strip()
        dr_id = self.dr_cb.get().split("—")[0].strip()
        meds = []
        for n, d, dur in self.med_rows:
            if n.get().strip() and n.get().strip() != "Medicine Name":
                meds.append({"name": n.get().strip(), "dosage": d.get().strip(), "duration": dur.get().strip()})
        try:
            ops.create_prescription(
                self.db, pt_code, dr_id, self.diag_ent.get(), meds,
                instructions=self.inst_ent.get(), follow_up_date=self.follow_ent.get(), actor=self.actor,
            )
        except ValidationError as exc:
            messagebox.showerror("Validation Error", str(exc), parent=self.win)
            return
        if self.on_saved:
            self.on_saved()
        self.win.destroy()


class BillingModal:
    def __init__(self, parent: tk.Misc, db: DatabaseManager, actor: str, on_saved=None) -> None:
        self.db = db
        self.actor = actor
        self.on_saved = on_saved
        self.win, card = _build_modal_shell(parent, "Create Hospital Invoice", 500, 480)

        patients, _ = ops.list_patients(db, limit=200, offset=0)
        pt_options = [f"{p['Pt_Code']} — {p['Pt_Name']}" for p in patients]

        form = tk.Frame(card, bg=PALETTE["card"])
        form.pack(fill="both", expand=True)
        form.columnconfigure(1, weight=1)

        tk.Label(form, text="Patient *", bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=0, column=0, sticky="w", pady=5)
        self.pt_cb = ttk.Combobox(form, values=pt_options)
        if pt_options:
            self.pt_cb.set(pt_options[0])
        self.pt_cb.grid(row=0, column=1, sticky="ew", padx=(10, 0), pady=5)

        self.fee_ent = self._num_row(form, "Consultation Fee (₹)", 1, "500")
        self.med_ent = self._num_row(form, "Medicine Cost (₹)", 2, "0")
        self.lab_ent = self._num_row(form, "Lab / Diagnostics (₹)", 3, "0")
        self.disc_ent = self._num_row(form, "Discount (₹)", 4, "0")

        tk.Label(form, text="Payment Status", bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=5, column=0, sticky="w", pady=5)
        self.status_cb = ttk.Combobox(form, values=list(VALID_PAYMENT_STATUSES), state="readonly")
        self.status_cb.set("Paid")
        self.status_cb.grid(row=5, column=1, sticky="ew", padx=(10, 0), pady=5)

        tk.Label(form, text="Payment Method", bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=6, column=0, sticky="w", pady=5)
        self.method_cb = ttk.Combobox(form, values=list(VALID_PAYMENT_METHODS), state="readonly")
        self.method_cb.set("UPI")
        self.method_cb.grid(row=6, column=1, sticky="ew", padx=(10, 0), pady=5)

        btns = tk.Frame(card, bg=PALETTE["card"])
        btns.pack(fill="x", pady=(16, 0))
        ttk.Button(btns, text="Generate Invoice", style="Primary.TButton", command=self._save).pack(side="right")
        ttk.Button(btns, text="Cancel", style="Secondary.TButton", command=self.win.destroy).pack(side="right", padx=(0, 8))

    def _num_row(self, parent: tk.Frame, label: str, row: int, default: str) -> ttk.Entry:
        tk.Label(parent, text=label, bg=PALETTE["card"], font=(FONT_FAMILY, 9, "bold")).grid(row=row, column=0, sticky="w", pady=5)
        ent = ttk.Entry(parent)
        ent.insert(0, default)
        ent.grid(row=row, column=1, sticky="ew", padx=(10, 0), pady=5)
        return ent

    def _save(self) -> None:
        pt_code = self.pt_cb.get().split("—")[0].strip()
        try:
            ops.create_bill(
                self.db, pt_code, consultation_fee=self.fee_ent.get(),
                medicine_cost=self.med_ent.get(), lab_cost=self.lab_ent.get(),
                discount=self.disc_ent.get(), payment_status=self.status_cb.get(),
                payment_method=self.method_cb.get(), actor=self.actor,
            )
        except ValidationError as exc:
            messagebox.showerror("Billing Error", str(exc), parent=self.win)
            return
        if self.on_saved:
            self.on_saved()
        self.win.destroy()
