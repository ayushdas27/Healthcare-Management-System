"""Core hospital operations: Doctors, Patients, Appointments, Prescriptions, Billing, Analytics & Exports."""

from __future__ import annotations

import csv
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from healthcare.auth import log_audit
from healthcare.database import DatabaseManager
from healthcare.validators import (
    VALID_APPT_STATUSES,
    VALID_BLOOD_GROUPS,
    VALID_GENDERS,
    VALID_PAYMENT_METHODS,
    VALID_PAYMENT_STATUSES,
    ValidationError,
    require_non_empty,
    validate_age,
    validate_choice,
    validate_date,
    validate_email,
    validate_non_negative_float,
    validate_phone,
    validate_time,
)

try:
    from reportlab.lib import colors as rl_colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    HAS_REPORTLAB = True
except ImportError:  # pragma: no cover
    HAS_REPORTLAB = False


def _next_serial(db: DatabaseManager, table: str) -> int:
    val = db.fetch_scalar(f"SELECT COALESCE(MAX(Sl_NO), 0) + 1 FROM {table}", default=1)
    return int(val or 1)


def _generate_id(db: DatabaseManager, table: str, col: str, prefix: str) -> str:
    """Generate a unique readable ID such as DR-0001, PT-0001, APT-0001, RX-0001, INV-0001."""
    seq = _next_serial(db, table)
    while True:
        candidate = f"{prefix}-{seq:04d}"
        if not db.fetch_one(f"SELECT 1 FROM {table} WHERE {col} = ?", (candidate,)):
            return candidate
        seq += 1


# ==============================================================================
# Doctor Operations (DOCTOR2)
# ==============================================================================

def add_doctor(
    db: DatabaseManager,
    dr_id: str,
    dr_name: str,
    specialisation: str,
    doj: str,
    extra_specialisations: str = "",
    qualification: str = "",
    department: str = "General Medicine",
    phone: str = "",
    email: str = "",
    consultation_fee: float | str = 500.0,
    availability: str = "Available",
    sl_no: int | None = None,
    actor: str = "system",
) -> str:
    doc_id = (dr_id or "").strip().upper() or _generate_id(db, "DOCTOR2", "Dr_ID", "DR")
    name = require_non_empty(dr_name, "Doctor Name", 80)
    spec = require_non_empty(specialisation, "Specialisation", 60)
    join_date = validate_date(doj, "Date of Joining")
    valid_phone = validate_phone(phone)
    valid_email = validate_email(email)
    fee = validate_non_negative_float(consultation_fee, "Consultation Fee")
    dept = (department or "General Medicine").strip() or "General Medicine"
    avail = (availability or "Available").strip() or "Available"

    if db.fetch_one("SELECT 1 FROM DOCTOR2 WHERE Dr_ID = ?", (doc_id,)):
        raise ValidationError(f"Doctor ID '{doc_id}' already exists.")

    serial = sl_no if sl_no is not None else _next_serial(db, "DOCTOR2")
    db.execute(
        """
        INSERT INTO DOCTOR2 (
            Sl_NO, Dr_ID, Dr_Name, Specialisation, Extra_Specialisations,
            Qualification, Department, Phone, Email, Consultation_Fee, Availability, DOJ
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            serial, doc_id, name, spec, (extra_specialisations or "").strip(),
            (qualification or "").strip(), dept, valid_phone, valid_email, fee, avail, join_date,
        ),
        commit=True,
    )
    log_audit(db, actor, "ADD_DOCTOR", "DOCTOR2", doc_id, f"{name} ({spec})")
    return doc_id


def update_doctor(
    db: DatabaseManager,
    dr_id: str,
    dr_name: str,
    specialisation: str,
    doj: str,
    extra_specialisations: str = "",
    qualification: str = "",
    department: str = "General Medicine",
    phone: str = "",
    email: str = "",
    consultation_fee: float | str = 500.0,
    availability: str = "Available",
    actor: str = "system",
) -> None:
    doc_id = require_non_empty(dr_id, "Doctor ID", 20)
    if not db.fetch_one("SELECT 1 FROM DOCTOR2 WHERE Dr_ID = ?", (doc_id,)):
        raise ValidationError(f"Doctor '{doc_id}' not found.")
    name = require_non_empty(dr_name, "Doctor Name", 80)
    spec = require_non_empty(specialisation, "Specialisation", 60)
    join_date = validate_date(doj, "Date of Joining")
    valid_phone = validate_phone(phone)
    valid_email = validate_email(email)
    fee = validate_non_negative_float(consultation_fee, "Consultation Fee")

    db.execute(
        """
        UPDATE DOCTOR2
        SET Dr_Name = ?, Specialisation = ?, Extra_Specialisations = ?,
            Qualification = ?, Department = ?, Phone = ?, Email = ?,
            Consultation_Fee = ?, Availability = ?, DOJ = ?
        WHERE Dr_ID = ?
        """,
        (
            name, spec, (extra_specialisations or "").strip(),
            (qualification or "").strip(), (department or "General Medicine").strip(),
            valid_phone, valid_email, fee, (availability or "Available").strip(), join_date, doc_id,
        ),
        commit=True,
    )
    log_audit(db, actor, "UPDATE_DOCTOR", "DOCTOR2", doc_id, f"Updated {name}")


def delete_doctor(db: DatabaseManager, dr_id: str, actor: str = "system") -> int:
    doc_id = require_non_empty(dr_id, "Doctor ID")
    count = db.execute("DELETE FROM DOCTOR2 WHERE Dr_ID = ?", (doc_id,), commit=True)
    if count:
        log_audit(db, actor, "DELETE_DOCTOR", "DOCTOR2", doc_id, "Deleted doctor record")
    return count


def list_doctors(
    db: DatabaseManager,
    search: str = "",
    specialisation: str = "",
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    clauses: list[str] = []
    params: list[Any] = []
    if search.strip():
        like = f"%{search.strip()}%"
        clauses.append("(Dr_ID LIKE ? OR Dr_Name LIKE ? OR Specialisation LIKE ? OR Department LIKE ? OR Phone LIKE ?)")
        params.extend([like, like, like, like, like])
    if specialisation.strip() and specialisation.strip().lower() != "all":
        clauses.append("(Specialisation = ? OR Extra_Specialisations LIKE ?)")
        params.extend([specialisation.strip(), f"%{specialisation.strip()}%"])

    where_sql = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    total = int(db.fetch_scalar(f"SELECT COUNT(*) FROM DOCTOR2{where_sql}", tuple(params), default=0))
    rows = db.fetch_all(
        f"""
        SELECT Sl_NO, Dr_ID, Dr_Name, Specialisation, Extra_Specialisations,
               Qualification, Department, Phone, Email, Consultation_Fee, Availability, DOJ
        FROM DOCTOR2{where_sql}
        ORDER BY Sl_NO DESC, Dr_ID DESC
        LIMIT ? OFFSET ?
        """,
        tuple(params) + (limit, offset),
    )
    return rows, total


# ==============================================================================
# Patient Operations (PATIENT1)
# ==============================================================================

def add_patient(
    db: DatabaseManager,
    pt_code: str,
    pt_name: str,
    health_issue: str,
    gender: str,
    age: int | str,
    city: str,
    medical_history: str = "",
    allergies: str = "",
    dob: str = "",
    blood_group: str = "Unknown",
    phone: str = "",
    emergency_contact: str = "",
    address: str = "",
    sl_no: int | None = None,
    actor: str = "system",
) -> str:
    code = (pt_code or "").strip().upper() or _generate_id(db, "PATIENT1", "Pt_Code", "PT")
    name = require_non_empty(pt_name, "Patient Name", 80)
    issue = require_non_empty(health_issue, "Health Issue", 120)
    valid_gender = validate_choice(gender, VALID_GENDERS, "Gender")
    valid_age = validate_age(age)
    valid_city = require_non_empty(city, "City", 60)
    valid_bg = validate_choice(blood_group or "Unknown", VALID_BLOOD_GROUPS, "Blood Group")
    valid_phone = validate_phone(phone)
    valid_emerg = validate_phone(emergency_contact, field_name="Emergency Contact")
    valid_dob = validate_date(dob, "Date of Birth") if (dob or "").strip() else ""

    if db.fetch_one("SELECT 1 FROM PATIENT1 WHERE Pt_Code = ?", (code,)):
        raise ValidationError(f"Patient Code '{code}' already exists.")

    serial = sl_no if sl_no is not None else _next_serial(db, "PATIENT1")
    db.execute(
        """
        INSERT INTO PATIENT1 (
            Sl_NO, Pt_Code, Pt_Name, Health_Issue, Medical_History, Allergies,
            Gender, Age, DOB, Blood_Group, Phone, Emergency_Contact, Address, City
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            serial, code, name, issue, (medical_history or "").strip(),
            (allergies or "").strip(), valid_gender, valid_age, valid_dob,
            valid_bg, valid_phone, valid_emerg, (address or "").strip(), valid_city,
        ),
        commit=True,
    )
    log_audit(db, actor, "ADD_PATIENT", "PATIENT1", code, f"{name} ({valid_city})")
    return code


def update_patient(
    db: DatabaseManager,
    pt_code: str,
    pt_name: str,
    health_issue: str,
    gender: str,
    age: int | str,
    city: str,
    medical_history: str = "",
    allergies: str = "",
    dob: str = "",
    blood_group: str = "Unknown",
    phone: str = "",
    emergency_contact: str = "",
    address: str = "",
    actor: str = "system",
) -> None:
    code = require_non_empty(pt_code, "Patient Code", 20)
    if not db.fetch_one("SELECT 1 FROM PATIENT1 WHERE Pt_Code = ?", (code,)):
        raise ValidationError(f"Patient '{code}' not found.")
    name = require_non_empty(pt_name, "Patient Name", 80)
    issue = require_non_empty(health_issue, "Health Issue", 120)
    valid_gender = validate_choice(gender, VALID_GENDERS, "Gender")
    valid_age = validate_age(age)
    valid_city = require_non_empty(city, "City", 60)
    valid_bg = validate_choice(blood_group or "Unknown", VALID_BLOOD_GROUPS, "Blood Group")
    valid_phone = validate_phone(phone)
    valid_emerg = validate_phone(emergency_contact, field_name="Emergency Contact")
    valid_dob = validate_date(dob, "Date of Birth") if (dob or "").strip() else ""

    db.execute(
        """
        UPDATE PATIENT1
        SET Pt_Name = ?, Health_Issue = ?, Medical_History = ?, Allergies = ?,
            Gender = ?, Age = ?, DOB = ?, Blood_Group = ?, Phone = ?,
            Emergency_Contact = ?, Address = ?, City = ?
        WHERE Pt_Code = ?
        """,
        (
            name, issue, (medical_history or "").strip(), (allergies or "").strip(),
            valid_gender, valid_age, valid_dob, valid_bg, valid_phone,
            valid_emerg, (address or "").strip(), valid_city, code,
        ),
        commit=True,
    )
    log_audit(db, actor, "UPDATE_PATIENT", "PATIENT1", code, f"Updated {name}")


def delete_patient(db: DatabaseManager, pt_code: str, actor: str = "system") -> int:
    code = require_non_empty(pt_code, "Patient Code")
    count = db.execute("DELETE FROM PATIENT1 WHERE Pt_Code = ?", (code,), commit=True)
    if count:
        log_audit(db, actor, "DELETE_PATIENT", "PATIENT1", code, "Deleted patient record")
    return count


def list_patients(
    db: DatabaseManager,
    search: str = "",
    gender: str = "",
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    clauses: list[str] = []
    params: list[Any] = []
    if search.strip():
        like = f"%{search.strip()}%"
        clauses.append("(Pt_Code LIKE ? OR Pt_Name LIKE ? OR Health_Issue LIKE ? OR City LIKE ? OR Phone LIKE ?)")
        params.extend([like, like, like, like, like])
    if gender.strip() and gender.strip().lower() != "all":
        clauses.append("Gender = ?")
        params.append(gender.strip())

    where_sql = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    total = int(db.fetch_scalar(f"SELECT COUNT(*) FROM PATIENT1{where_sql}", tuple(params), default=0))
    rows = db.fetch_all(
        f"""
        SELECT Sl_NO, Pt_Code, Pt_Name, Health_Issue, Medical_History, Allergies,
               Gender, Age, DOB, Blood_Group, Phone, Emergency_Contact, Address, City, Registered_At
        FROM PATIENT1{where_sql}
        ORDER BY Sl_NO DESC, Pt_Code DESC
        LIMIT ? OFFSET ?
        """,
        tuple(params) + (limit, offset),
    )
    return rows, total


def get_patient_profile(db: DatabaseManager, pt_code: str) -> dict[str, Any]:
    patient = db.fetch_one("SELECT * FROM PATIENT1 WHERE Pt_Code = ?", (pt_code,))
    if not patient:
        raise ValidationError(f"Patient '{pt_code}' not found.")
    appointments = db.fetch_all(
        """
        SELECT a.*, d.Dr_Name, d.Specialisation
        FROM APPOINTMENT2 a
        LEFT JOIN DOCTOR2 d ON a.Dr_ID = d.Dr_ID
        WHERE a.Pt_Code = ?
        ORDER BY a.Appt_Date DESC, a.Appt_Time DESC
        """,
        (pt_code,),
    )
    prescriptions = db.fetch_all(
        """
        SELECT r.*, d.Dr_Name
        FROM PRESCRIPTION1 r
        LEFT JOIN DOCTOR2 d ON r.Dr_ID = d.Dr_ID
        WHERE r.Pt_Code = ?
        ORDER BY r.Rx_Date DESC
        """,
        (pt_code,),
    )
    bills = db.fetch_all(
        "SELECT * FROM BILLING1 WHERE Pt_Code = ? ORDER BY Bill_Date DESC",
        (pt_code,),
    )
    return {
        "patient": patient,
        "appointments": appointments,
        "prescriptions": prescriptions,
        "bills": bills,
    }


# ==============================================================================
# Appointment Operations (APPOINTMENT2)
# ==============================================================================

def book_appointment(
    db: DatabaseManager,
    pt_code: str,
    dr_id: str,
    appt_date: str,
    appt_time: str,
    appt_status: str = "Confirmed",
    reason: str = "",
    notes: str = "",
    appt_id: str = "",
    actor: str = "system",
) -> str:
    pcode = require_non_empty(pt_code, "Patient Code")
    doc_id = require_non_empty(dr_id, "Doctor ID")
    v_date = validate_date(appt_date, "Appointment Date")
    v_time = validate_time(appt_time, "Appointment Time")
    v_status = validate_choice(appt_status, VALID_APPT_STATUSES, "Appointment Status")

    if not db.fetch_one("SELECT 1 FROM PATIENT1 WHERE Pt_Code = ?", (pcode,)):
        raise ValidationError(f"Patient '{pcode}' does not exist.")
    if not db.fetch_one("SELECT 1 FROM DOCTOR2 WHERE Dr_ID = ?", (doc_id,)):
        raise ValidationError(f"Doctor '{doc_id}' does not exist.")

    # Double-booking prevention
    conflict = db.fetch_one(
        """
        SELECT Appt_ID FROM APPOINTMENT2
        WHERE Dr_ID = ? AND Appt_Date = ? AND Appt_Time = ? AND Appt_Status != 'Cancelled'
        """,
        (doc_id, v_date, v_time),
    )
    if conflict:
        raise ValidationError(
            f"Doctor {doc_id} already has an active appointment on {v_date} at {v_time}."
        )

    aid = (appt_id or "").strip().upper() or _generate_id(db, "APPOINTMENT2", "Appt_ID", "APT")
    serial = _next_serial(db, "APPOINTMENT2")
    db.execute(
        """
        INSERT INTO APPOINTMENT2 (Sl_NO, Appt_ID, Pt_Code, Dr_ID, Appt_Time, Appt_Date, Appt_Status, Reason, Notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (serial, aid, pcode, doc_id, v_time, v_date, v_status, (reason or "").strip(), (notes or "").strip()),
        commit=True,
    )
    log_audit(db, actor, "BOOK_APPOINTMENT", "APPOINTMENT2", aid, f"{pcode} -> {doc_id} on {v_date} {v_time}")
    return aid


def update_appointment_status(
    db: DatabaseManager,
    appt_id: str,
    new_status: str,
    notes: str | None = None,
    actor: str = "system",
) -> None:
    aid = require_non_empty(appt_id, "Appointment ID")
    v_status = validate_choice(new_status, VALID_APPT_STATUSES, "Appointment Status")
    if notes is None:
        db.execute("UPDATE APPOINTMENT2 SET Appt_Status = ? WHERE Appt_ID = ?", (v_status, aid), commit=True)
    else:
        db.execute(
            "UPDATE APPOINTMENT2 SET Appt_Status = ?, Notes = ? WHERE Appt_ID = ?",
            (v_status, notes.strip(), aid),
            commit=True,
        )
    log_audit(db, actor, "UPDATE_APPT_STATUS", "APPOINTMENT2", aid, f"Status={v_status}")


def delete_appointment(db: DatabaseManager, appt_id: str, actor: str = "system") -> int:
    aid = require_non_empty(appt_id, "Appointment ID")
    count = db.execute("DELETE FROM APPOINTMENT2 WHERE Appt_ID = ?", (aid,), commit=True)
    if count:
        log_audit(db, actor, "DELETE_APPOINTMENT", "APPOINTMENT2", aid, "Deleted appointment")
    return count


def list_appointments(
    db: DatabaseManager,
    search: str = "",
    status: str = "",
    appt_date: str = "",
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    clauses: list[str] = []
    params: list[Any] = []
    if search.strip():
        like = f"%{search.strip()}%"
        clauses.append(
            "(a.Appt_ID LIKE ? OR a.Pt_Code LIKE ? OR p.Pt_Name LIKE ? OR a.Dr_ID LIKE ? OR d.Dr_Name LIKE ? OR a.Reason LIKE ?)"
        )
        params.extend([like, like, like, like, like, like])
    if status.strip() and status.strip().lower() != "all":
        clauses.append("a.Appt_Status = ?")
        params.append(status.strip())
    if appt_date.strip():
        clauses.append("a.Appt_Date = ?")
        params.append(appt_date.strip())

    where_sql = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    total = int(
        db.fetch_scalar(
            f"""
            SELECT COUNT(*)
            FROM APPOINTMENT2 a
            LEFT JOIN PATIENT1 p ON a.Pt_Code = p.Pt_Code
            LEFT JOIN DOCTOR2 d ON a.Dr_ID = d.Dr_ID
            {where_sql}
            """,
            tuple(params),
            default=0,
        )
    )
    rows = db.fetch_all(
        f"""
        SELECT a.Sl_NO, a.Appt_ID, a.Pt_Code, COALESCE(p.Pt_Name, a.Pt_Code) AS Pt_Name,
               a.Dr_ID, COALESCE(d.Dr_Name, a.Dr_ID) AS Dr_Name,
               COALESCE(d.Specialisation, '') AS Specialisation,
               a.Appt_Date, a.Appt_Time, a.Appt_Status, a.Reason, a.Notes
        FROM APPOINTMENT2 a
        LEFT JOIN PATIENT1 p ON a.Pt_Code = p.Pt_Code
        LEFT JOIN DOCTOR2 d ON a.Dr_ID = d.Dr_ID
        {where_sql}
        ORDER BY a.Appt_Date DESC, a.Sl_NO DESC
        LIMIT ? OFFSET ?
        """,
        tuple(params) + (limit, offset),
    )
    return rows, total


def get_appointment_status_by_patient(db: DatabaseManager, pt_code: str) -> list[dict[str, Any]]:
    return db.fetch_all(
        """
        SELECT a.Appt_ID, a.Pt_Code, p.Pt_Name, d.Dr_Name, a.Appt_Date, a.Appt_Time, a.Appt_Status
        FROM APPOINTMENT2 a
        LEFT JOIN PATIENT1 p ON a.Pt_Code = p.Pt_Code
        LEFT JOIN DOCTOR2 d ON a.Dr_ID = d.Dr_ID
        WHERE a.Pt_Code = ?
        ORDER BY a.Appt_Date DESC
        """,
        (pt_code.strip(),),
    )


# ==============================================================================
# Prescription Operations (PRESCRIPTION1)
# ==============================================================================

def create_prescription(
    db: DatabaseManager,
    pt_code: str,
    dr_id: str,
    diagnosis: str,
    medicines: list[dict[str, str]],
    instructions: str = "",
    follow_up_date: str = "",
    rx_date: str = "",
    appt_id: str = "",
    actor: str = "system",
) -> str:
    pcode = require_non_empty(pt_code, "Patient Code")
    doc_id = require_non_empty(dr_id, "Doctor ID")
    diag = require_non_empty(diagnosis, "Diagnosis", 255)
    if not medicines:
        raise ValidationError("At least one medicine must be included in the prescription.")
    if not db.fetch_one("SELECT 1 FROM PATIENT1 WHERE Pt_Code = ?", (pcode,)):
        raise ValidationError(f"Patient '{pcode}' does not exist.")
    if not db.fetch_one("SELECT 1 FROM DOCTOR2 WHERE Dr_ID = ?", (doc_id,)):
        raise ValidationError(f"Doctor '{doc_id}' does not exist.")

    v_rx_date = validate_date(rx_date, "Prescription Date") if (rx_date or "").strip() else date.today().isoformat()
    v_follow = validate_date(follow_up_date, "Follow-up Date") if (follow_up_date or "").strip() else ""

    rx_id = _generate_id(db, "PRESCRIPTION1", "Rx_ID", "RX")
    serial = _next_serial(db, "PRESCRIPTION1")
    db.execute(
        """
        INSERT INTO PRESCRIPTION1 (
            Sl_NO, Rx_ID, Appt_ID, Pt_Code, Dr_ID, Diagnosis, Medicines_JSON, Instructions, Follow_Up_Date, Rx_Date
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            serial, rx_id, (appt_id or "").strip(), pcode, doc_id, diag,
            json.dumps(medicines), (instructions or "").strip(), v_follow, v_rx_date,
        ),
        commit=True,
    )
    log_audit(db, actor, "CREATE_PRESCRIPTION", "PRESCRIPTION1", rx_id, f"{pcode} by {doc_id}")
    return rx_id


def list_prescriptions(
    db: DatabaseManager,
    search: str = "",
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    clauses: list[str] = []
    params: list[Any] = []
    if search.strip():
        like = f"%{search.strip()}%"
        clauses.append("(r.Rx_ID LIKE ? OR r.Pt_Code LIKE ? OR p.Pt_Name LIKE ? OR d.Dr_Name LIKE ? OR r.Diagnosis LIKE ?)")
        params.extend([like, like, like, like, like])
    where_sql = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    total = int(
        db.fetch_scalar(
            f"""
            SELECT COUNT(*)
            FROM PRESCRIPTION1 r
            LEFT JOIN PATIENT1 p ON r.Pt_Code = p.Pt_Code
            LEFT JOIN DOCTOR2 d ON r.Dr_ID = d.Dr_ID
            {where_sql}
            """,
            tuple(params),
            default=0,
        )
    )
    rows = db.fetch_all(
        f"""
        SELECT r.Sl_NO, r.Rx_ID, r.Appt_ID, r.Pt_Code, COALESCE(p.Pt_Name, r.Pt_Code) AS Pt_Name,
               r.Dr_ID, COALESCE(d.Dr_Name, r.Dr_ID) AS Dr_Name,
               r.Diagnosis, r.Medicines_JSON, r.Instructions, r.Follow_Up_Date, r.Rx_Date
        FROM PRESCRIPTION1 r
        LEFT JOIN PATIENT1 p ON r.Pt_Code = p.Pt_Code
        LEFT JOIN DOCTOR2 d ON r.Dr_ID = d.Dr_ID
        {where_sql}
        ORDER BY r.Rx_Date DESC, r.Sl_NO DESC
        LIMIT ? OFFSET ?
        """,
        tuple(params) + (limit, offset),
    )
    return rows, total


# ==============================================================================
# Billing Operations (BILLING1)
# ==============================================================================

def create_bill(
    db: DatabaseManager,
    pt_code: str,
    consultation_fee: float | str = 0.0,
    medicine_cost: float | str = 0.0,
    lab_cost: float | str = 0.0,
    discount: float | str = 0.0,
    payment_status: str = "Pending",
    payment_method: str = "Cash",
    bill_date: str = "",
    appt_id: str = "",
    actor: str = "system",
) -> str:
    pcode = require_non_empty(pt_code, "Patient Code")
    if not db.fetch_one("SELECT 1 FROM PATIENT1 WHERE Pt_Code = ?", (pcode,)):
        raise ValidationError(f"Patient '{pcode}' does not exist.")
    c_fee = validate_non_negative_float(consultation_fee, "Consultation Fee")
    m_cost = validate_non_negative_float(medicine_cost, "Medicine Cost")
    l_cost = validate_non_negative_float(lab_cost, "Lab Cost")
    disc = validate_non_negative_float(discount, "Discount")
    total = max(0.0, round(c_fee + m_cost + l_cost - disc, 2))
    p_status = validate_choice(payment_status, VALID_PAYMENT_STATUSES, "Payment Status")
    p_method = validate_choice(payment_method, VALID_PAYMENT_METHODS, "Payment Method")
    b_date = validate_date(bill_date, "Bill Date") if (bill_date or "").strip() else date.today().isoformat()

    bill_id = _generate_id(db, "BILLING1", "Bill_ID", "INV")
    serial = _next_serial(db, "BILLING1")
    db.execute(
        """
        INSERT INTO BILLING1 (
            Sl_NO, Bill_ID, Pt_Code, Appt_ID, Consultation_Fee, Medicine_Cost,
            Lab_Cost, Discount, Total_Amount, Payment_Status, Payment_Method, Bill_Date
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (serial, bill_id, pcode, (appt_id or "").strip(), c_fee, m_cost, l_cost, disc, total, p_status, p_method, b_date),
        commit=True,
    )
    log_audit(db, actor, "CREATE_BILL", "BILLING1", bill_id, f"{pcode} Total={total}")
    return bill_id


def update_bill_status(
    db: DatabaseManager,
    bill_id: str,
    payment_status: str,
    payment_method: str = "Cash",
    actor: str = "system",
) -> None:
    bid = require_non_empty(bill_id, "Bill ID")
    p_status = validate_choice(payment_status, VALID_PAYMENT_STATUSES, "Payment Status")
    p_method = validate_choice(payment_method, VALID_PAYMENT_METHODS, "Payment Method")
    db.execute(
        "UPDATE BILLING1 SET Payment_Status = ?, Payment_Method = ? WHERE Bill_ID = ?",
        (p_status, p_method, bid),
        commit=True,
    )
    log_audit(db, actor, "UPDATE_BILL", "BILLING1", bid, f"{p_status} via {p_method}")


def list_bills(
    db: DatabaseManager,
    search: str = "",
    payment_status: str = "",
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    clauses: list[str] = []
    params: list[Any] = []
    if search.strip():
        like = f"%{search.strip()}%"
        clauses.append("(b.Bill_ID LIKE ? OR b.Pt_Code LIKE ? OR p.Pt_Name LIKE ?)")
        params.extend([like, like, like])
    if payment_status.strip() and payment_status.strip().lower() != "all":
        clauses.append("b.Payment_Status = ?")
        params.append(payment_status.strip())
    where_sql = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    total = int(
        db.fetch_scalar(
            f"""
            SELECT COUNT(*)
            FROM BILLING1 b
            LEFT JOIN PATIENT1 p ON b.Pt_Code = p.Pt_Code
            {where_sql}
            """,
            tuple(params),
            default=0,
        )
    )
    rows = db.fetch_all(
        f"""
        SELECT b.Sl_NO, b.Bill_ID, b.Pt_Code, COALESCE(p.Pt_Name, b.Pt_Code) AS Pt_Name,
               b.Appt_ID, b.Consultation_Fee, b.Medicine_Cost, b.Lab_Cost, b.Discount,
               b.Total_Amount, b.Payment_Status, b.Payment_Method, b.Bill_Date
        FROM BILLING1 b
        LEFT JOIN PATIENT1 p ON b.Pt_Code = p.Pt_Code
        {where_sql}
        ORDER BY b.Bill_Date DESC, b.Sl_NO DESC
        LIMIT ? OFFSET ?
        """,
        tuple(params) + (limit, offset),
    )
    return rows, total


# ==============================================================================
# Dashboard Analytics & Overview
# ==============================================================================

def get_dashboard_metrics(db: DatabaseManager) -> dict[str, Any]:
    today_str = date.today().isoformat()
    total_patients = int(db.fetch_scalar("SELECT COUNT(*) FROM PATIENT1", default=0))
    total_doctors = int(db.fetch_scalar("SELECT COUNT(*) FROM DOCTOR2", default=0))
    todays_appts = int(
        db.fetch_scalar("SELECT COUNT(*) FROM APPOINTMENT2 WHERE Appt_Date = ?", (today_str,), default=0)
    )
    total_revenue = float(
        db.fetch_scalar(
            "SELECT COALESCE(SUM(Total_Amount), 0) FROM BILLING1 WHERE Payment_Status = 'Paid'",
            default=0.0,
        )
    )
    pending_revenue = float(
        db.fetch_scalar(
            "SELECT COALESCE(SUM(Total_Amount), 0) FROM BILLING1 WHERE Payment_Status != 'Paid'",
            default=0.0,
        )
    )
    upcoming = db.fetch_all(
        """
        SELECT a.Appt_ID, a.Appt_Time, a.Appt_Date, a.Appt_Status,
               COALESCE(p.Pt_Name, a.Pt_Code) AS Pt_Name,
               COALESCE(d.Dr_Name, a.Dr_ID) AS Dr_Name
        FROM APPOINTMENT2 a
        LEFT JOIN PATIENT1 p ON a.Pt_Code = p.Pt_Code
        LEFT JOIN DOCTOR2 d ON a.Dr_ID = d.Dr_ID
        WHERE a.Appt_Date >= ? AND a.Appt_Status IN ('Confirmed', 'Pending')
        ORDER BY a.Appt_Date ASC, a.Appt_Time ASC
        LIMIT 8
        """,
        (today_str,),
    )

    # 7-day patient appointment trend
    trend: list[tuple[str, int]] = []
    start_day = date.today() - timedelta(days=6)
    for idx in range(7):
        d_obj = start_day + timedelta(days=idx)
        d_iso = d_obj.isoformat()
        cnt = int(
            db.fetch_scalar("SELECT COUNT(*) FROM APPOINTMENT2 WHERE Appt_Date = ?", (d_iso,), default=0)
        )
        trend.append((d_obj.strftime("%a"), cnt))

    return {
        "total_patients": total_patients,
        "total_doctors": total_doctors,
        "todays_appointments": todays_appts,
        "total_revenue": total_revenue,
        "pending_revenue": pending_revenue,
        "upcoming_appointments": upcoming,
        "weekly_trend": trend,
    }


# ==============================================================================
# Exports (CSV & Printable PDF)
# ==============================================================================

def export_rows_to_csv(rows: list[dict[str, Any]], destination: str | Path) -> Path:
    dest = Path(destination)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        dest.write_text("", encoding="utf-8")
        return dest
    fieldnames = list(rows[0].keys())
    with dest.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return dest


def export_invoice_pdf(db: DatabaseManager, bill_id: str, destination: str | Path, hospital_name: str) -> Path:
    bill = db.fetch_one(
        """
        SELECT b.*, p.Pt_Name, p.Phone, p.City, p.Gender, p.Age
        FROM BILLING1 b
        LEFT JOIN PATIENT1 p ON b.Pt_Code = p.Pt_Code
        WHERE b.Bill_ID = ?
        """,
        (bill_id,),
    )
    if not bill:
        raise ValidationError(f"Invoice '{bill_id}' not found.")

    dest = Path(destination)
    dest.parent.mkdir(parents=True, exist_ok=True)

    if not HAS_REPORTLAB:
        txt_path = dest.with_suffix(".txt")
        lines = [
            f"{hospital_name} — OFFICIAL INVOICE",
            "=" * 50,
            f"Invoice ID   : {bill['Bill_ID']}",
            f"Bill Date    : {bill['Bill_Date']}",
            f"Patient      : {bill.get('Pt_Name', '')} ({bill['Pt_Code']})",
            f"City / Phone : {bill.get('City', '')} / {bill.get('Phone', '')}",
            "-" * 50,
            f"Consultation : INR {bill['Consultation_Fee']:.2f}",
            f"Medicine     : INR {bill['Medicine_Cost']:.2f}",
            f"Lab Tests    : INR {bill['Lab_Cost']:.2f}",
            f"Discount     : -INR {bill['Discount']:.2f}",
            f"TOTAL AMOUNT : INR {bill['Total_Amount']:.2f}",
            f"Status       : {bill['Payment_Status']} ({bill['Payment_Method']})",
        ]
        txt_path.write_text("\n".join(lines), encoding="utf-8")
        return txt_path

    doc = SimpleDocTemplate(str(dest), pagesize=A4)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"<b>{hospital_name}</b>", styles["Title"]),
        Paragraph(f"Official Hospital Invoice — <b>{bill['Bill_ID']}</b>", styles["Heading2"]),
        Spacer(1, 12),
        Paragraph(
            f"<b>Patient:</b> {bill.get('Pt_Name', '')} ({bill['Pt_Code']}) | "
            f"<b>Age/Gender:</b> {bill.get('Age', '')}/{bill.get('Gender', '')}<br/>"
            f"<b>City:</b> {bill.get('City', '')} | <b>Phone:</b> {bill.get('Phone', '')}<br/>"
            f"<b>Bill Date:</b> {bill['Bill_Date']} | <b>Status:</b> {bill['Payment_Status']} ({bill['Payment_Method']})",
            styles["Normal"],
        ),
        Spacer(1, 16),
    ]
    data = [
        ["Description", "Amount (INR)"],
        ["Consultation Fee", f"{float(bill['Consultation_Fee']):,.2f}"],
        ["Medicine Cost", f"{float(bill['Medicine_Cost']):,.2f}"],
        ["Laboratory / Diagnostics", f"{float(bill['Lab_Cost']):,.2f}"],
        ["Discount", f"-{float(bill['Discount']):,.2f}"],
        ["Total Payable", f"INR {float(bill['Total_Amount']):,.2f}"],
    ]
    table = Table(data, colWidths=[300, 150])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), rl_colors.HexColor("#0A2540")),
                ("TEXTCOLOR", (0, 0), (-1, 0), rl_colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, rl_colors.HexColor("#CBD5E1")),
                ("BACKGROUND", (0, -1), (-1, -1), rl_colors.HexColor("#EFF6FF")),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("ALIGN", (1, 1), (1, -1), "RIGHT"),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)
    return dest


# ==============================================================================
# Sample Data Seeder (for testing & massive dataset demos)
# ==============================================================================

def seed_sample_data(db: DatabaseManager, num_patients: int = 120, actor: str = "system") -> dict[str, int]:
    """Populate realistic doctors, patients, appointments, prescriptions, and bills."""
    doctors_seed = [
        ("DR-0001", "Dr. Aarav Mehta", "Cardiology", "MD, DM Cardiology", "Cardiology", "+91-9810011223", 800),
        ("DR-0002", "Dr. Priya Nair", "Neurology", "MD, DM Neurology", "Neurology", "+91-9810022334", 900),
        ("DR-0003", "Dr. Rohan Kulkarni", "Orthopedics", "MS Orthopedics", "Orthopedics", "+91-9810033445", 700),
        ("DR-0004", "Dr. Ananya Sen", "Pediatrics", "MD Pediatrics", "Pediatrics", "+91-9810044556", 600),
        ("DR-0005", "Dr. Vikram Joshi", "General Medicine", "MBBS, MD", "General Medicine", "+91-9810055667", 500),
        ("DR-0006", "Dr. Sneha Iyer", "Dermatology", "MD Dermatology", "Dermatology", "+91-9810066778", 650),
    ]
    added_docs = 0
    for did, name, spec, qual, dept, phone, fee in doctors_seed:
        if not db.fetch_one("SELECT 1 FROM DOCTOR2 WHERE Dr_ID = ?", (did,)):
            add_doctor(
                db, did, name, spec, "2022-04-15",
                qualification=qual, department=dept, phone=phone,
                email=f"{did.lower()}@ayushhospital.org", consultation_fee=fee, actor=actor,
            )
            added_docs += 1

    first_names = ["Rahul", "Priya", "Amit", "Neha", "Arjun", "Kavya", "Siddharth", "Pooja", "Karan", "Divya"]
    last_names = ["Sharma", "Patel", "Verma", "Singh", "Gupta", "Reddy", "Das", "Rao", "Bose", "Kapoor"]
    issues = ["Hypertension", "Migraine", "Knee Pain", "Seasonal Flu", "Allergic Dermatitis", "Diabetes Checkup", "Chest Pain", "Fever"]
    cities = ["Chennai", "Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Kolkata", "Pune"]
    genders = ["Male", "Female"]
    blood_groups = ["O+", "A+", "B+", "AB+", "O-", "A-"]

    added_pts = 0
    created_pt_codes: list[str] = []
    for _ in range(num_patients):
        fname = random.choice(first_names)
        lname = random.choice(last_names)
        code = _generate_id(db, "PATIENT1", "Pt_Code", "PT")
        add_patient(
            db, code, f"{fname} {lname}", random.choice(issues),
            random.choice(genders), random.randint(8, 78), random.choice(cities),
            blood_group=random.choice(blood_groups),
            phone=f"+91-98{random.randint(10000000, 99999999)}",
            actor=actor,
        )
        created_pt_codes.append(code)
        added_pts += 1

    all_docs = [r["Dr_ID"] for r in db.fetch_all("SELECT Dr_ID FROM DOCTOR2")]
    slots = ["09:30 AM", "10:00 AM", "10:30 AM", "11:30 AM", "01:00 PM", "02:30 PM", "04:00 PM", "05:00 PM"]
    statuses = ["Confirmed", "Pending", "Done"]

    added_appts = 0
    added_bills = 0
    for idx, pcode in enumerate(created_pt_codes[: min(60, len(created_pt_codes))]):
        doc_id = random.choice(all_docs)
        d_offset = random.randint(-5, 3)
        appt_d = (date.today() + timedelta(days=d_offset)).isoformat()
        appt_t = slots[idx % len(slots)]
        status = "Done" if d_offset < 0 else random.choice(statuses)
        try:
            aid = book_appointment(
                db, pcode, doc_id, appt_d, appt_t, appt_status=status,
                reason="Routine consultation", actor=actor,
            )
            added_appts += 1
            if idx < 35:
                create_bill(
                    db, pcode, consultation_fee=random.choice([500, 650, 800, 900]),
                    medicine_cost=random.choice([0, 250, 450, 1200]),
                    lab_cost=random.choice([0, 300, 750]),
                    payment_status="Paid" if status == "Done" else random.choice(["Paid", "Pending"]),
                    payment_method=random.choice(["UPI", "Card", "Cash"]),
                    bill_date=appt_d, appt_id=aid, actor=actor,
                )
                added_bills += 1
        except ValidationError:
            continue

    log_audit(db, actor, "SEED_DATA", "SYSTEM", "", f"Added {added_pts} patients, {added_appts} appts")
    return {
        "doctors": added_docs,
        "patients": added_pts,
        "appointments": added_appts,
        "bills": added_bills,
    }
