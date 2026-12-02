"""Input validation helpers for hospital records."""

from __future__ import annotations

import re
from datetime import datetime

VALID_GENDERS = ("Male", "Female", "Other")
VALID_BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "Unknown")
VALID_APPT_STATUSES = ("Confirmed", "Pending", "Done", "Cancelled")
VALID_PAYMENT_STATUSES = ("Paid", "Pending", "Partial")
VALID_PAYMENT_METHODS = ("Cash", "Card", "UPI", "Insurance", "Bank Transfer")
VALID_ROLES = ("Admin", "Doctor", "Receptionist")

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE_RE = re.compile(r"^[+\d][\d\s\-()]{6,19}$")
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d(\s?(AM|PM))?$|^([1-9]|1[0-2]):[0-5]\d\s?(AM|PM)$", re.IGNORECASE)


class ValidationError(ValueError):
    """Raised when user-supplied record data fails validation."""


def require_non_empty(value: str, field_name: str, max_len: int | None = None) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValidationError(f"{field_name} is required.")
    if max_len and len(cleaned) > max_len:
        raise ValidationError(f"{field_name} must be at most {max_len} characters.")
    return cleaned


def validate_date(value: str, field_name: str = "Date") -> str:
    cleaned = require_non_empty(value, field_name)
    try:
        parsed = datetime.strptime(cleaned, "%Y-%m-%d")
        return parsed.strftime("%Y-%m-%d")
    except ValueError as exc:
        raise ValidationError(f"{field_name} must be in YYYY-MM-DD format.") from exc


def validate_time(value: str, field_name: str = "Time") -> str:
    cleaned = require_non_empty(value, field_name)
    if not _TIME_RE.match(cleaned):
        raise ValidationError(f"{field_name} must be like 10:30 or 10:30 AM.")
    return cleaned.upper()


def validate_age(value: str | int) -> int:
    try:
        age = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Age must be a whole number.") from exc
    if age < 0 or age > 130:
        raise ValidationError("Age must be between 0 and 130.")
    return age


def validate_non_negative_float(value: str | float | int, field_name: str) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field_name} must be a valid number.") from exc
    if num < 0:
        raise ValidationError(f"{field_name} cannot be negative.")
    return round(num, 2)


def validate_choice(value: str, valid_options: tuple[str, ...], field_name: str) -> str:
    cleaned = require_non_empty(value, field_name)
    for opt in valid_options:
        if cleaned.lower() == opt.lower():
            return opt
    raise ValidationError(f"{field_name} must be one of: {', '.join(valid_options)}.")


def validate_phone(value: str, required: bool = False, field_name: str = "Phone") -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        if required:
            raise ValidationError(f"{field_name} is required.")
        return ""
    if not _PHONE_RE.match(cleaned):
        raise ValidationError(f"{field_name} format is invalid.")
    return cleaned


def validate_email(value: str, required: bool = False) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        if required:
            raise ValidationError("Email is required.")
        return ""
    if not _EMAIL_RE.match(cleaned):
        raise ValidationError("Email format is invalid.")
    return cleaned
