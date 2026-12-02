"""Authentication, password hashing, and audit logging."""

from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass

from healthcare.database import DatabaseManager
from healthcare.validators import VALID_ROLES, ValidationError, require_non_empty, validate_choice


@dataclass
class UserSession:
    user_id: int
    username: str
    full_name: str
    role: str


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """Hash a password with PBKDF2-HMAC-SHA256 and a random 16-byte salt."""
    if not password or len(password) < 4:
        raise ValidationError("Password must be at least 4 characters.")
    if salt is None:
        salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return dk.hex(), salt


def verify_password(password: str, stored_hash: str, salt: str) -> bool:
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return hmac.compare_digest(dk.hex(), stored_hash)


def ensure_default_admin(db: DatabaseManager) -> None:
    """Create the default admin account on first launch if no users exist."""
    count = db.fetch_scalar("SELECT COUNT(*) FROM USERS1", default=0)
    if int(count) == 0:
        pw_hash, salt = hash_password("admin123")
        db.execute(
            """
            INSERT INTO USERS1 (Username, Full_Name, Role, Password_Hash, Salt, Is_Active)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            ("admin", "System Administrator", "Admin", pw_hash, salt),
            commit=True,
        )


def authenticate(db: DatabaseManager, username: str, password: str) -> UserSession | None:
    """Validate credentials and return a UserSession if active and valid."""
    ensure_default_admin(db)
    uname = (username or "").strip()
    if not uname or not password:
        return None
    row = db.fetch_one(
        "SELECT User_ID, Username, Full_Name, Role, Password_Hash, Salt, Is_Active FROM USERS1 WHERE Username = ?",
        (uname,),
    )
    if not row or not int(row["Is_Active"]):
        return None
    if not verify_password(password, row["Password_Hash"], row["Salt"]):
        return None
    session = UserSession(
        user_id=int(row["User_ID"]),
        username=row["Username"],
        full_name=row["Full_Name"],
        role=row["Role"],
    )
    log_audit(db, session.username, "LOGIN", "USERS1", str(session.user_id), f"Role={session.role}")
    return session


def create_user(
    db: DatabaseManager,
    username: str,
    full_name: str,
    role: str,
    password: str,
    actor: str = "admin",
) -> None:
    uname = require_non_empty(username, "Username", 50)
    fname = require_non_empty(full_name, "Full Name", 80)
    valid_role = validate_choice(role, VALID_ROLES, "Role")
    if db.fetch_one("SELECT User_ID FROM USERS1 WHERE Username = ?", (uname,)):
        raise ValidationError(f"Username '{uname}' already exists.")
    pw_hash, salt = hash_password(password)
    db.execute(
        """
        INSERT INTO USERS1 (Username, Full_Name, Role, Password_Hash, Salt, Is_Active)
        VALUES (?, ?, ?, ?, ?, 1)
        """,
        (uname, fname, valid_role, pw_hash, salt),
        commit=True,
    )
    log_audit(db, actor, "CREATE_USER", "USERS1", uname, f"Role={valid_role}")


def change_password(db: DatabaseManager, username: str, new_password: str, actor: str) -> None:
    pw_hash, salt = hash_password(new_password)
    db.execute(
        "UPDATE USERS1 SET Password_Hash = ?, Salt = ? WHERE Username = ?",
        (pw_hash, salt, username),
        commit=True,
    )
    log_audit(db, actor, "CHANGE_PASSWORD", "USERS1", username, "Password updated")


def list_users(db: DatabaseManager) -> list[dict]:
    return db.fetch_all(
        "SELECT User_ID, Username, Full_Name, Role, Is_Active, Created_At FROM USERS1 ORDER BY User_ID ASC"
    )


def toggle_user_active(db: DatabaseManager, user_id: int, is_active: bool, actor: str) -> None:
    db.execute(
        "UPDATE USERS1 SET Is_Active = ? WHERE User_ID = ?",
        (1 if is_active else 0, user_id),
        commit=True,
    )
    log_audit(db, actor, "TOGGLE_USER", "USERS1", str(user_id), f"Is_Active={is_active}")


def log_audit(
    db: DatabaseManager,
    username: str,
    action: str,
    target_table: str,
    target_id: str = "",
    details: str = "",
) -> None:
    try:
        db.execute(
            """
            INSERT INTO AUDIT_LOG (Username, Action, Target_Table, Target_ID, Details)
            VALUES (?, ?, ?, ?, ?)
            """,
            (username, action, target_table, target_id, details),
            commit=True,
        )
    except Exception:
        pass
