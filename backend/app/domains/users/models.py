from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass
class UserRecord:
    id: str
    email: str
    password_hash: str
    display_name: str
    birth_year: int | None
    preferences: dict[str, object]
    status: str
    created_at: datetime
