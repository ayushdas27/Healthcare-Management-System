"""Ayush Healthcare Management System — Desktop Software & CLI Entry Point.

Evolved from Ayush Das's original Class XII Python + MySQL project
(`DOCTOR2`, `PATIENT1`, `APPOINTMENT2`) into a full-scale hospital
management application with GUI, SQLite/MySQL dual backend, authentication,
prescriptions, billing, exports, and massive-dataset pagination.
"""

from __future__ import annotations

import sys

from healthcare import operations as ops
from healthcare.config import DatabaseConfig, load_config
from healthcare.database import DatabaseManager
from healthcare.validators import ValidationError

_db: DatabaseManager | None = None


def connect(config: DatabaseConfig | None = None) -> DatabaseManager:
    """Connect to the configured HEALTHCARE database (SQLite or MySQL)."""
    global _db
    _db = DatabaseManager(config or load_config())
    _db.connect()
    return _db


def _get_db() -> DatabaseManager:
    global _db
    if _db is None:
        return connect()
    return _db


# ==============================================================================
# Original Function API (preserved & upgraded with validation + parameterization)
# ==============================================================================

def addDoctor() -> None:
    db = _get_db()
    print("\n ADDING A NEW DOCTOR")
    Sl_NO = int(input("Enter Serial No (or 0 for auto): ") or "0")
    Dr_ID = input("Enter Doctor Id (blank for auto): ")
    Dr_Name = input("Enter Doctor Name: ")
    Specialisation = input("Enter Doctor Specialisation: ")
    DOJ = input("Enter Date of Joining (YYYY-MM-DD): ")
    Phone = input("Enter Phone (optional): ")
    Fee = input("Enter Consultation Fee (default 500): ") or "500"
    new_id = ops.add_doctor(
        db, Dr_ID, Dr_Name, Specialisation, DOJ,
        phone=Phone, consultation_fee=Fee, sl_no=Sl_NO or None,
    )
    print(f"Doctor details added successfully (Dr_ID={new_id})")


def showDoctors() -> None:
    db = _get_db()
    print("\n SHOWING ALL DOCTOR DETAILS")
    rows, total = ops.list_doctors(db, limit=100, offset=0)
    print(f"Total Doctors: {total}")
    print("Sl_NO | Dr_ID | Dr_Name | Specialisation | Fee | DOJ")
    for r in rows:
        print(f"{r['Sl_NO']} | {r['Dr_ID']} | {r['Dr_Name']} | {r['Specialisation']} | {r['Consultation_Fee']} | {r['DOJ']}")


def delDoctor() -> None:
    db = _get_db()
    print("\n DELETING DOCTOR DETAILS")
    did = input("Enter Doctor Id to delete: ")
    deleted = ops.delete_doctor(db, did)
    print("Doctor record deleted successfully" if deleted else "Doctor ID not found.")


def addPatient() -> None:
    db = _get_db()
    print("\n ADDING A NEW PATIENT")
    Sl_NO = int(input("Enter Serial No (or 0 for auto): ") or "0")
    Pt_Code = input("Enter Patient Code (blank for auto): ")
    Pt_Name = input("Enter Patient Name: ")
    Health_Issue = input("Enter Patient's Health Issue: ")
    Gender = input("Enter Gender (Male/Female/Other): ")
    Age = int(input("Enter Age: "))
    City = input("Enter City: ")
    Phone = input("Enter Phone (optional): ")
    new_code = ops.add_patient(
        db, Pt_Code, Pt_Name, Health_Issue, Gender, Age, City,
        phone=Phone, sl_no=Sl_NO or None,
    )
    print(f"Patient details added successfully (Pt_Code={new_code})")


def showPatient() -> None:
    db = _get_db()
    print("\n SHOWING ALL PATIENT DETAILS")
    rows, total = ops.list_patients(db, limit=100, offset=0)
    print(f"Total Patients: {total}")
    print("Sl_NO | Pt_Code | Pt_Name | Health_Issue | Gender | Age | City")
    for r in rows:
        print(f"{r['Sl_NO']} | {r['Pt_Code']} | {r['Pt_Name']} | {r['Health_Issue']} | {r['Gender']} | {r['Age']} | {r['City']}")


def delPatient() -> None:
    db = _get_db()
    print("\n DELETING PATIENT DETAILS")
    pcode = input("Enter Patient Code to delete: ")
    deleted = ops.delete_patient(db, pcode)
    print("Patient record deleted successfully" if deleted else "Patient Code not found.")


def apptStatus() -> None:
    db = _get_db()
    print("\n SHOWING APPOINTMENT STATUS")
    apt = input("Enter Patient Code: ")
    for r in ops.get_appointment_status_by_patient(db, apt):
        print(f"{r['Appt_ID']} | {r['Pt_Code']} | {r['Dr_Name']} | {r['Appt_Date']} {r['Appt_Time']} | {r['Appt_Status']}")


def apptDate() -> None:
    db = _get_db()
    print("\n SHOWING APPOINTMENT DATE")
    apt = input("Enter Patient Code: ")
    for r in ops.get_appointment_status_by_patient(db, apt):
        print(f"{r['Appt_ID']} | {r['Pt_Code']} | {r['Appt_Date']} {r['Appt_Time']}")


def run_cli() -> None:
    connect()
    print("Connected to HEALTHCARE Database")
    while True:
        print("\n ----------HEALTHCARE MANAGEMENT-----------")
        print("1 - Add a New Doctor")
        print("2 - Show details of all Doctors")
        print("3 - Delete Doctor record")
        print("4 - Add a New Patient")
        print("5 - Show all Patient records")
        print("6 - Delete Patient record")
        print("7 - Show Appointment Status")
        print("8 - Show Appointment Date")
        print("9 - Book Appointment")
        print("10 - EXIT")
        try:
            ch = int(input("Enter Your Choice : "))
        except ValueError:
            print("Invalid input! Please enter a number.")
            continue

        try:
            if ch == 1:
                addDoctor()
            elif ch == 2:
                showDoctors()
            elif ch == 3:
                delDoctor()
            elif ch == 4:
                addPatient()
            elif ch == 5:
                showPatient()
            elif ch == 6:
                delPatient()
            elif ch == 7:
                apptStatus()
            elif ch == 8:
                apptDate()
            elif ch == 9:
                pcode = input("Enter Patient Code: ")
                did = input("Enter Doctor ID: ")
                adate = input("Enter Date (YYYY-MM-DD): ")
                atime = input("Enter Time (e.g. 10:30 AM): ")
                aid = ops.book_appointment(_get_db(), pcode, did, adate, atime)
                print(f"Appointment booked: {aid}")
            elif ch == 10:
                print("EXITING..... Thank You!")
                break
            else:
                print("Invalid choice! Please try again.")
        except ValidationError as exc:
            print(f"Validation Error: {exc}")


if __name__ == "__main__":
    if "--cli" in sys.argv:
        run_cli()
    else:
        from healthcare.gui.app import launch_gui
        launch_gui()
