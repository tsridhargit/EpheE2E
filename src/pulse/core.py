"""Core business logic: validate and build guestbook entries. No AWS imports."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

MAX_NAME = 40
MAX_MESSAGE = 280


class ValidationError(ValueError):
    """Raised when user input is not acceptable."""


def validate_entry(name: object, message: object) -> tuple[str, str]:
    """Return cleaned (name, message) or raise ValidationError."""
    if not isinstance(name, str) or not isinstance(message, str):
        raise ValidationError("name and message must be strings")
    name, message = name.strip(), message.strip()
    if not name:
        raise ValidationError("name is required")
    if not message:
        raise ValidationError("message is required")
    if len(name) > MAX_NAME:
        raise ValidationError(f"name must be at most {MAX_NAME} characters")
    if len(message) > MAX_MESSAGE:
        raise ValidationError(f"message must be at most {MAX_MESSAGE} characters")
    return name, message


def new_entry(name: object, message: object, env: str, now: datetime | None = None) -> dict:
    """Validate input and return a new entry dict stamped with id, time and environment."""
    name, message = validate_entry(name, message)
    now = now or datetime.now(timezone.utc)
    return {
        "id": uuid.uuid4().hex,
        "name": name,
        "message": message,
        "env": env,
        "created_at": now.isoformat(timespec="milliseconds"),
    }
