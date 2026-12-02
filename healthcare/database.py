"""Unified database layer supporting built-in SQLite and MySQL (HEALTHCARE)."""

from __future__ import annotations

import shutil
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from healthcare.config import DatabaseConfig, load_config

try:
    import mysql.connector  # type: ignore
except ImportError:  # pragma: no cover
    mysql = None  # type: ignore


class DatabaseError(RuntimeError):
    """Raised on database connection or query errors."""


class DatabaseManager:
    """Manages connections, schema initialization, and queries for SQLite or MySQL.

    Preserves the original HEALTHCARE schema tables (`DOCTOR2`, `PATIENT1`, `APPOINTMENT2`)
    while adding normalized columns, indexes, prescriptions, billing, users, and audit logs.
    """

    def __init__(self, config: DatabaseConfig | None = None) -> None:
        self.config = config or load_config()
        self._lock = threading.RLock()
        self._sqlite_conn: sqlite3.Connection | None = None
        self._mysql_conn: Any = None

    @property
    def backend(self) -> str:
        return self.config.backend.lower()

    def connect(self) -> Any:
        """Open connection to the configured database and ensure schema exists."""
        with self._lock:
            if self.backend == "mysql":
                if mysql is None:
                    raise DatabaseError(
                        "mysql-connector-python is not installed. Switch to SQLite or install it."
                    )
                try:
                    bootstrap = mysql.connector.connect(
                        host=self.config.mysql_host,
                        port=int(self.config.mysql_port),
                        user=self.config.mysql_user,
                        passwd=self.config.mysql_password,
                    )
                    cur = bootstrap.cursor()
                    cur.execute(f"CREATE DATABASE IF NOT EXISTS `{self.config.mysql_database}`")
                    bootstrap.commit()
                    cur.close()
                    bootstrap.close()

                    self._mysql_conn = mysql.connector.connect(
                        host=self.config.mysql_host,
                        port=int(self.config.mysql_port),
                        user=self.config.mysql_user,
                        passwd=self.config.mysql_password,
                        database=self.config.mysql_database,
                    )
                except Exception as exc:
                    raise DatabaseError(f"MySQL connection failed: {exc}") from exc
            else:
                db_path = Path(self.config.sqlite_path)
                db_path.parent.mkdir(parents=True, exist_ok=True)
                self._sqlite_conn = sqlite3.connect(str(db_path), check_same_thread=False)
                self._sqlite_conn.row_factory = sqlite3.Row
                self._sqlite_conn.execute("PRAGMA foreign_keys = ON;")
                self._sqlite_conn.execute("PRAGMA journal_mode = WAL;")
                self._sqlite_conn.execute("PRAGMA synchronous = NORMAL;")

            self.initialize_schema()
            return self.raw_connection

    @property
    def raw_connection(self) -> Any:
        if self.backend == "mysql":
            if self._mysql_conn is None or not self._mysql_conn.is_connected():
                self.connect()
            return self._mysql_conn
        if self._sqlite_conn is None:
            self.connect()
        return self._sqlite_conn

    def close(self) -> None:
        with self._lock:
            if self._sqlite_conn is not None:
                self._sqlite_conn.close()
                self._sqlite_conn = None
            if self._mysql_conn is not None:
                try:
                    self._mysql_conn.close()
                except Exception:
                    pass
                self._mysql_conn = None

    def _adapt_sql(self, sql: str) -> str:
        if self.backend == "mysql":
            return sql.replace("?", "%s")
        return sql

    @contextmanager
    def cursor(self, commit: bool = False) -> Iterator[Any]:
        with self._lock:
            conn = self.raw_connection
            cur = conn.cursor()
            try:
                yield cur
                if commit:
                    conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                cur.close()

    def execute(self, sql: str, params: tuple[Any, ...] = (), commit: bool = False) -> int:
        adapted = self._adapt_sql(sql)
        with self.cursor(commit=commit) as cur:
            cur.execute(adapted, params)
            return cur.rowcount

    def fetch_all(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        adapted = self._adapt_sql(sql)
        with self.cursor(commit=False) as cur:
            cur.execute(adapted, params)
            rows = cur.fetchall()
            cols = [desc[0] for desc in cur.description] if cur.description else []
            return [dict(zip(cols, tuple(row))) for row in rows]

    def fetch_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        rows = self.fetch_all(sql, params)
        return rows[0] if rows else None

    def fetch_scalar(self, sql: str, params: tuple[Any, ...] = (), default: Any = 0) -> Any:
        adapted = self._adapt_sql(sql)
        with self.cursor(commit=False) as cur:
            cur.execute(adapted, params)
            row = cur.fetchone()
            if not row:
                return default
            val = tuple(row)[0]
            return default if val is None else val

    def initialize_schema(self) -> None:
        """Create and migrate all tables & indexes for both SQLite and MySQL."""
        if self.backend == "sqlite":
            self._init_sqlite_schema()
        else:
            self._init_mysql_schema()

    def _ensure_column(self, table: str, column: str, definition: str) -> None:
        if self.backend == "sqlite":
            existing = {r["name"].lower() for r in self.fetch_all(f"PRAGMA table_info({table})")}
            if column.lower() not in existing:
                self.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}", commit=True)
        else:
            existing = {
                r["Field"].lower()
                for r in self.fetch_all(f"SHOW COLUMNS FROM `{table}`")
            }
            if column.lower() not in existing:
                self.execute(f"ALTER TABLE `{table}` ADD COLUMN `{column}` {definition}", commit=True)

    def _init_sqlite_schema(self) -> None:
        statements = [
            """
            CREATE TABLE IF NOT EXISTS DOCTOR2 (
                Sl_NO INTEGER,
                Dr_ID TEXT PRIMARY KEY,
                Dr_Name TEXT NOT NULL,
                Specialisation TEXT NOT NULL,
                Extra_Specialisations TEXT DEFAULT '',
                Qualification TEXT DEFAULT '',
                Department TEXT DEFAULT 'General Medicine',
                Phone TEXT DEFAULT '',
                Email TEXT DEFAULT '',
                Consultation_Fee REAL DEFAULT 500.0,
                Availability TEXT DEFAULT 'Available',
                DOJ TEXT NOT NULL,
                Created_At TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS PATIENT1 (
                Sl_NO INTEGER,
                Pt_Code TEXT PRIMARY KEY,
                Pt_Name TEXT NOT NULL,
                Health_Issue TEXT NOT NULL,
                Medical_History TEXT DEFAULT '',
                Allergies TEXT DEFAULT '',
                Gender TEXT NOT NULL,
                Age INTEGER NOT NULL,
                DOB TEXT DEFAULT '',
                Blood_Group TEXT DEFAULT 'Unknown',
                Phone TEXT DEFAULT '',
                Emergency_Contact TEXT DEFAULT '',
                Address TEXT DEFAULT '',
                City TEXT NOT NULL,
                Registered_At TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS APPOINTMENT2 (
                Sl_NO INTEGER,
                Appt_ID TEXT PRIMARY KEY,
                Pt_Code TEXT NOT NULL,
                Dr_ID TEXT NOT NULL,
                Appt_Time TEXT NOT NULL,
                Appt_Date TEXT NOT NULL,
                Appt_Status TEXT NOT NULL DEFAULT 'Pending',
                Reason TEXT DEFAULT '',
                Notes TEXT DEFAULT '',
                Created_At TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (Pt_Code) REFERENCES PATIENT1(Pt_Code) ON DELETE CASCADE,
                FOREIGN KEY (Dr_ID) REFERENCES DOCTOR2(Dr_ID) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS PRESCRIPTION1 (
                Sl_NO INTEGER,
                Rx_ID TEXT PRIMARY KEY,
                Appt_ID TEXT DEFAULT '',
                Pt_Code TEXT NOT NULL,
                Dr_ID TEXT NOT NULL,
                Diagnosis TEXT NOT NULL,
                Medicines_JSON TEXT NOT NULL,
                Instructions TEXT DEFAULT '',
                Follow_Up_Date TEXT DEFAULT '',
                Rx_Date TEXT NOT NULL,
                Created_At TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (Pt_Code) REFERENCES PATIENT1(Pt_Code) ON DELETE CASCADE,
                FOREIGN KEY (Dr_ID) REFERENCES DOCTOR2(Dr_ID) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS BILLING1 (
                Sl_NO INTEGER,
                Bill_ID TEXT PRIMARY KEY,
                Pt_Code TEXT NOT NULL,
                Appt_ID TEXT DEFAULT '',
                Consultation_Fee REAL DEFAULT 0.0,
                Medicine_Cost REAL DEFAULT 0.0,
                Lab_Cost REAL DEFAULT 0.0,
                Discount REAL DEFAULT 0.0,
                Total_Amount REAL NOT NULL,
                Payment_Status TEXT NOT NULL DEFAULT 'Pending',
                Payment_Method TEXT DEFAULT 'Cash',
                Bill_Date TEXT NOT NULL,
                Created_At TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (Pt_Code) REFERENCES PATIENT1(Pt_Code) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS USERS1 (
                User_ID INTEGER PRIMARY KEY AUTOINCREMENT,
                Username TEXT UNIQUE NOT NULL,
                Full_Name TEXT NOT NULL,
                Role TEXT NOT NULL DEFAULT 'Receptionist',
                Password_Hash TEXT NOT NULL,
                Salt TEXT NOT NULL,
                Is_Active INTEGER NOT NULL DEFAULT 1,
                Created_At TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS AUDIT_LOG (
                Log_ID INTEGER PRIMARY KEY AUTOINCREMENT,
                Username TEXT NOT NULL,
                Action TEXT NOT NULL,
                Target_Table TEXT NOT NULL,
                Target_ID TEXT DEFAULT '',
                Details TEXT DEFAULT '',
                Timestamp TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_doctor_name ON DOCTOR2(Dr_Name)",
            "CREATE INDEX IF NOT EXISTS idx_doctor_spec ON DOCTOR2(Specialisation)",
            "CREATE INDEX IF NOT EXISTS idx_patient_name ON PATIENT1(Pt_Name)",
            "CREATE INDEX IF NOT EXISTS idx_patient_phone ON PATIENT1(Phone)",
            "CREATE INDEX IF NOT EXISTS idx_patient_city ON PATIENT1(City)",
            "CREATE INDEX IF NOT EXISTS idx_appt_date ON APPOINTMENT2(Appt_Date)",
            "CREATE INDEX IF NOT EXISTS idx_appt_status ON APPOINTMENT2(Appt_Status)",
            "CREATE INDEX IF NOT EXISTS idx_appt_patient ON APPOINTMENT2(Pt_Code)",
            "CREATE INDEX IF NOT EXISTS idx_appt_doctor ON APPOINTMENT2(Dr_ID)",
            "CREATE INDEX IF NOT EXISTS idx_rx_patient ON PRESCRIPTION1(Pt_Code)",
            "CREATE INDEX IF NOT EXISTS idx_bill_patient ON BILLING1(Pt_Code)",
            "CREATE INDEX IF NOT EXISTS idx_bill_status ON BILLING1(Payment_Status)",
            "CREATE INDEX IF NOT EXISTS idx_bill_date ON BILLING1(Bill_Date)",
        ]
        for stmt in statements:
            self.execute(stmt, commit=True)

    def _init_mysql_schema(self) -> None:
        statements = [
            """
            CREATE TABLE IF NOT EXISTS DOCTOR2 (
                Sl_NO INT,
                Dr_ID VARCHAR(20) PRIMARY KEY,
                Dr_Name VARCHAR(80) NOT NULL,
                Specialisation VARCHAR(60) NOT NULL,
                DOJ DATE NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS PATIENT1 (
                Sl_NO INT,
                Pt_Code VARCHAR(20) PRIMARY KEY,
                Pt_Name VARCHAR(80) NOT NULL,
                Health_Issue VARCHAR(120) NOT NULL,
                Gender VARCHAR(15) NOT NULL,
                Age INT NOT NULL,
                City VARCHAR(60) NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS APPOINTMENT2 (
                Sl_NO INT,
                Appt_ID VARCHAR(24) PRIMARY KEY,
                Pt_Code VARCHAR(20) NOT NULL,
                Dr_ID VARCHAR(20) NOT NULL,
                Appt_Time VARCHAR(20) NOT NULL,
                Appt_Date DATE NOT NULL,
                Appt_Status VARCHAR(20) NOT NULL DEFAULT 'Pending',
                FOREIGN KEY (Pt_Code) REFERENCES PATIENT1(Pt_Code) ON DELETE CASCADE,
                FOREIGN KEY (Dr_ID) REFERENCES DOCTOR2(Dr_ID) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS PRESCRIPTION1 (
                Sl_NO INT,
                Rx_ID VARCHAR(24) PRIMARY KEY,
                Appt_ID VARCHAR(24) DEFAULT '',
                Pt_Code VARCHAR(20) NOT NULL,
                Dr_ID VARCHAR(20) NOT NULL,
                Diagnosis VARCHAR(255) NOT NULL,
                Medicines_JSON TEXT NOT NULL,
                Instructions TEXT,
                Follow_Up_Date VARCHAR(20) DEFAULT '',
                Rx_Date DATE NOT NULL,
                Created_At TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (Pt_Code) REFERENCES PATIENT1(Pt_Code) ON DELETE CASCADE,
                FOREIGN KEY (Dr_ID) REFERENCES DOCTOR2(Dr_ID) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS BILLING1 (
                Sl_NO INT,
                Bill_ID VARCHAR(24) PRIMARY KEY,
                Pt_Code VARCHAR(20) NOT NULL,
                Appt_ID VARCHAR(24) DEFAULT '',
                Consultation_Fee DECIMAL(10,2) DEFAULT 0.00,
                Medicine_Cost DECIMAL(10,2) DEFAULT 0.00,
                Lab_Cost DECIMAL(10,2) DEFAULT 0.00,
                Discount DECIMAL(10,2) DEFAULT 0.00,
                Total_Amount DECIMAL(10,2) NOT NULL,
                Payment_Status VARCHAR(20) NOT NULL DEFAULT 'Pending',
                Payment_Method VARCHAR(30) DEFAULT 'Cash',
                Bill_Date DATE NOT NULL,
                Created_At TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (Pt_Code) REFERENCES PATIENT1(Pt_Code) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS USERS1 (
                User_ID INT AUTO_INCREMENT PRIMARY KEY,
                Username VARCHAR(50) UNIQUE NOT NULL,
                Full_Name VARCHAR(80) NOT NULL,
                Role VARCHAR(20) NOT NULL DEFAULT 'Receptionist',
                Password_Hash VARCHAR(128) NOT NULL,
                Salt VARCHAR(64) NOT NULL,
                Is_Active TINYINT NOT NULL DEFAULT 1,
                Created_At TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS AUDIT_LOG (
                Log_ID INT AUTO_INCREMENT PRIMARY KEY,
                Username VARCHAR(50) NOT NULL,
                Action VARCHAR(40) NOT NULL,
                Target_Table VARCHAR(40) NOT NULL,
                Target_ID VARCHAR(40) DEFAULT '',
                Details TEXT,
                Timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
        ]
        for stmt in statements:
            self.execute(stmt, commit=True)

        # Upgrade legacy DOCTOR2 / PATIENT1 / APPOINTMENT2 tables from Class XII schema
        doctor_cols = [
            ("Extra_Specialisations", "VARCHAR(160) DEFAULT ''"),
            ("Qualification", "VARCHAR(80) DEFAULT ''"),
            ("Department", "VARCHAR(60) DEFAULT 'General Medicine'"),
            ("Phone", "VARCHAR(25) DEFAULT ''"),
            ("Email", "VARCHAR(80) DEFAULT ''"),
            ("Consultation_Fee", "DECIMAL(10,2) DEFAULT 500.00"),
            ("Availability", "VARCHAR(30) DEFAULT 'Available'"),
            ("Created_At", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP"),
        ]
        for col, defn in doctor_cols:
            self._ensure_column("DOCTOR2", col, defn)

        patient_cols = [
            ("Medical_History", "TEXT"),
            ("Allergies", "VARCHAR(200) DEFAULT ''"),
            ("DOB", "VARCHAR(20) DEFAULT ''"),
            ("Blood_Group", "VARCHAR(10) DEFAULT 'Unknown'"),
            ("Phone", "VARCHAR(25) DEFAULT ''"),
            ("Emergency_Contact", "VARCHAR(25) DEFAULT ''"),
            ("Address", "VARCHAR(200) DEFAULT ''"),
            ("Registered_At", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP"),
        ]
        for col, defn in patient_cols:
            self._ensure_column("PATIENT1", col, defn)

        appt_cols = [
            ("Appt_ID", "VARCHAR(24) DEFAULT ''"),
            ("Reason", "VARCHAR(200) DEFAULT ''"),
            ("Notes", "TEXT"),
            ("Created_At", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP"),
        ]
        for col, defn in appt_cols:
            self._ensure_column("APPOINTMENT2", col, defn)

    def backup_sqlite(self, destination: str | Path) -> Path:
        """Create a consistent backup copy of the SQLite database."""
        if self.backend != "sqlite":
            raise DatabaseError("File backup is only available when using the SQLite backend.")
        dest_path = Path(destination)
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            conn = self.raw_connection
            backup_conn = sqlite3.connect(str(dest_path))
            try:
                conn.backup(backup_conn)
            finally:
                backup_conn.close()
        return dest_path

    def restore_sqlite(self, source: str | Path) -> None:
        """Restore SQLite database from a backup file."""
        if self.backend != "sqlite":
            raise DatabaseError("File restore is only available when using the SQLite backend.")
        src_path = Path(source)
        if not src_path.exists():
            raise DatabaseError("Backup file does not exist.")
        self.close()
        shutil.copy2(src_path, self.config.sqlite_path)
        self.connect()
