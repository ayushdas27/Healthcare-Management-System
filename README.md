# Ayush Healthcare Management System

A full-featured **Hospital & Healthcare Management Desktop Application** evolved from my original Class XII Python + MySQL project (`DOCTOR2`, `PATIENT1`, `APPOINTMENT2`) into a production-ready software suite capable of managing massive hospital datasets.

> **Download Windows Software (`.exe`):** Go to the [**Releases**](https://github.com/ayushdas27/Basic_Projects/releases) page and download **`AyushHealthcareManagementSystem.exe`** — no Python installation required!

---

## Key Features

- **Modern Desktop GUI (Tkinter):** Clean hospital dashboard with KPI cards (`Total Patients`, `Today's Appointments`, `Total Doctors`, `Total Revenue`), `Upcoming Appointments`, and a 7-day `Patient Overview` trend chart.
- **Dual Database Engine (Zero-Config SQLite + MySQL `HEALTHCARE`):**
  - Runs out-of-the-box with built-in **SQLite** (WAL mode + B-tree indexes) so the `.exe` works immediately on any Windows PC.
  - Seamlessly connects to your **MySQL** `HEALTHCARE` database (`DOCTOR2`, `PATIENT1`, `APPOINTMENT2`, `PRESCRIPTION1`, `BILLING1`, `USERS1`, `AUDIT_LOG`) from **Database Settings**.
- **Built for Massive Hospital Scale:** Paginated tables (`50 records/page`), indexed search across tens of thousands of patients, doctors, appointments, prescriptions, and invoices.
- **Role-Based Authentication & Audit Trail:** PBKDF2-HMAC-SHA256 salted password hashing with `Admin`, `Doctor`, and `Receptionist` roles.
  - **Default Admin Login:** `admin` / `admin123` *(change in Settings after first login)*.
- **Smart Appointment Scheduling:** Searchable patient/doctor selection with **automatic double-booking prevention**.
- **Digital Prescriptions & Billing:** Multi-medicine prescription builder, automated invoice calculation (`₹`), payment status tracking (`Paid` / `Pending` / `Partial`), **PDF Invoice export**, and **CSV export**.
- **Backup, Restore & Stress Testing:** One-click SQLite database backup/restore and sample hospital data seeder.
- **Preserved Classic API & CLI Mode:** Keeps the original `connect()`, `addDoctor()`, `showDoctors()`, `delDoctor()`, `addPatient()`, `showPatient()`, `delPatient()`, `apptStatus()`, and `apptDate()` functions, plus `--cli` mode.

---

## Running from Source

```bash
pip install -r requirements.txt
python "AYUSH HEALTHCARE MANAGEMENT.py"
```

To run the upgraded terminal CLI mode:

```bash
python "AYUSH HEALTHCARE MANAGEMENT.py" --cli
```

To run the test suite:

```bash
python -m pytest tests/test_healthcare.py -v
```
