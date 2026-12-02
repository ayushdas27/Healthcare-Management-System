"""Comprehensive test suite for Ayush Healthcare Management System."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from healthcare import auth, operations as ops
from healthcare.config import DatabaseConfig
from healthcare.database import DatabaseManager
from healthcare.validators import ValidationError


@pytest.fixture()
def db(tmp_path: Path) -> DatabaseManager:
    cfg = DatabaseConfig(backend="sqlite", sqlite_path=str(tmp_path / "test_healthcare.db"))
    manager = DatabaseManager(cfg)
    manager.connect()
    auth.ensure_default_admin(manager)
    yield manager
    manager.close()


def test_default_admin_auth_and_user_management(db: DatabaseManager) -> None:
    session = auth.authenticate(db, "admin", "admin123")
    assert session is not None
    assert session.role == "Admin"
    assert auth.authenticate(db, "admin", "wrong") is None

    auth.create_user(db, "dr_aarav", "Dr. Aarav", "Doctor", "pass1234", actor="admin")
    doc_session = auth.authenticate(db, "dr_aarav", "pass1234")
    assert doc_session is not None
    assert doc_session.role == "Doctor"

    auth.toggle_user_active(db, doc_session.user_id, False, actor="admin")
    assert auth.authenticate(db, "dr_aarav", "pass1234") is None


def test_doctor_and_patient_crud_with_validation(db: DatabaseManager) -> None:
    did = ops.add_doctor(db, "DR-100", "Dr. Mehta", "Cardiology", "2023-05-01", consultation_fee=800)
    assert did == "DR-100"
    with pytest.raises(ValidationError):
        ops.add_doctor(db, "DR-100", "Dup", "Cardiology", "2023-05-01")

    pcode = ops.add_patient(db, "PT-100", "Rahul Sharma", "Fever", "Male", 29, "Chennai", phone="+91-9876543210")
    assert pcode == "PT-100"

    with pytest.raises(ValidationError):
        ops.add_patient(db, "PT-101", "Bad Age", "Fever", "Male", 180, "Chennai")
    with pytest.raises(ValidationError):
        ops.add_patient(db, "PT-102", "Bad Gender", "Fever", "Unknown", 30, "Chennai")

    ops.update_patient(db, "PT-100", "Rahul Sharma", "Recovered", "Male", 30, "Bengaluru")
    rows, total = ops.list_patients(db, search="Bengaluru")
    assert total == 1
    assert rows[0]["Age"] == 30


def test_appointments_double_booking_and_prescriptions(db: DatabaseManager) -> None:
    ops.add_doctor(db, "DR-1", "Dr. Priya", "Neurology", "2022-01-10")
    ops.add_patient(db, "PT-1", "Amit Verma", "Migraine", "Male", 35, "Delhi")
    ops.add_patient(db, "PT-2", "Neha Singh", "Headache", "Female", 26, "Mumbai")

    today = date.today().isoformat()
    aid = ops.book_appointment(db, "PT-1", "DR-1", today, "10:00 AM", reason="Initial consult")
    assert aid.startswith("APT-")

    # Same doctor, same date & time should fail
    with pytest.raises(ValidationError):
        ops.book_appointment(db, "PT-2", "DR-1", today, "10:00 AM")

    # Cancelling frees the slot
    ops.update_appointment_status(db, aid, "Cancelled")
    aid2 = ops.book_appointment(db, "PT-2", "DR-1", today, "10:00 AM")
    assert aid2 != aid

    rx_id = ops.create_prescription(
        db, "PT-1", "DR-1", "Chronic Migraine",
        [{"name": "Sumatriptan", "dosage": "50mg SOS", "duration": "10 days"}],
        instructions="Avoid bright screens",
    )
    assert rx_id.startswith("RX-")
    profile = ops.get_patient_profile(db, "PT-1")
    assert len(profile["prescriptions"]) == 1


def test_billing_exports_and_backup(db: DatabaseManager, tmp_path: Path) -> None:
    ops.add_patient(db, "PT-9", "Kavya Nair", "Checkup", "Female", 24, "Kochi")
    bill_id = ops.create_bill(
        db, "PT-9", consultation_fee=500, medicine_cost=300, lab_cost=200, discount=100,
        payment_status="Paid", payment_method="UPI",
    )
    bills, total = ops.list_bills(db, search="PT-9")
    assert total == 1
    assert float(bills[0]["Total_Amount"]) == 900.0

    csv_path = ops.export_rows_to_csv(bills, tmp_path / "bills.csv")
    assert csv_path.exists() and csv_path.stat().st_size > 0

    pdf_path = ops.export_invoice_pdf(db, bill_id, tmp_path / "invoice.pdf", "Ayush Hospital")
    assert pdf_path.exists() and pdf_path.stat().st_size > 0

    backup_path = db.backup_sqlite(tmp_path / "backup.db")
    assert backup_path.exists()
    db.restore_sqlite(backup_path)
    assert ops.list_bills(db)[1] == 1


def test_massive_dataset_pagination(db: DatabaseManager) -> None:
    # Seed 1,200 patients and verify pagination + search
    for i in range(1200):
        ops.add_patient(
            db, f"PT-{i:05d}", f"Patient {i}", "General Checkup",
            "Male" if i % 2 == 0 else "Female", 20 + (i % 50), "Chennai" if i % 3 else "Mumbai",
        )
    page1, total = ops.list_patients(db, limit=50, offset=0)
    assert total == 1200
    assert len(page1) == 50

    page2, _ = ops.list_patients(db, limit=50, offset=50)
    assert len(page2) == 50
    assert page1[0]["Pt_Code"] != page2[0]["Pt_Code"]

    mumbai_rows, mumbai_total = ops.list_patients(db, search="Mumbai", limit=50, offset=0)
    assert mumbai_total == 400
    assert len(mumbai_rows) == 50
