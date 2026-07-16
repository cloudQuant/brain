"""Role-based access control and user mode management (EPIC-16).

Provides:
- User roles: admin, clinician, adult, child
- Age-based mode detection (adult vs child)
- Parent-child account linking
- Clinical mode flags for professional use
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class UserRole(str, Enum):
    ADMIN = "admin"
    CLINICIAN = "clinician"
    ADULT = "adult"
    CHILD = "child"


class UserMode(str, Enum):
    STANDARD = "standard"
    CHILD = "child"
    CLINICAL = "clinical"
    PROFESSIONAL = "professional"


@dataclass(frozen=True)
class RolePermission:
    """Permission set for a user role."""

    role: UserRole
    can_access_clinical_data: bool = False
    can_manage_users: bool = False
    can_export_raw_data: bool = False
    can_view_analytics: bool = False
    max_session_duration_minutes: int = 60
    requires_consent: bool = True


@dataclass(frozen=True)
class ParentChildLink:
    """Links a child account to a parent/guardian."""

    child_user_id: str
    parent_user_id: str
    relationship: str = "parent"  # parent, guardian, sibling
    linked_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    status: str = "active"  # active, pending, revoked


@dataclass(frozen=True)
class ClinicalSettings:
    """Clinical mode settings for professional use."""

    user_id: str
    mode: UserMode = UserMode.CLINICAL
    session_logging: bool = True
    raw_data_export: bool = False
    patient_id_field: str = ""
    notes: str = ""
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class RoleManager:
    """Manages user roles and permissions."""

    def __init__(self) -> None:
        self._roles: dict[str, UserRole] = {}
        self._modes: dict[str, UserMode] = {}
        self._permissions = {
            UserRole.ADMIN: RolePermission(
                role=UserRole.ADMIN,
                can_access_clinical_data=True,
                can_manage_users=True,
                can_export_raw_data=True,
                can_view_analytics=True,
                max_session_duration_minutes=120,
                requires_consent=False,
            ),
            UserRole.CLINICIAN: RolePermission(
                role=UserRole.CLINICIAN,
                can_access_clinical_data=True,
                can_manage_users=False,
                can_export_raw_data=True,
                can_view_analytics=True,
                max_session_duration_minutes=90,
                requires_consent=True,
            ),
            UserRole.ADULT: RolePermission(
                role=UserRole.ADULT,
                can_access_clinical_data=False,
                can_manage_users=False,
                can_export_raw_data=False,
                can_view_analytics=False,
                max_session_duration_minutes=60,
                requires_consent=True,
            ),
            UserRole.CHILD: RolePermission(
                role=UserRole.CHILD,
                can_access_clinical_data=False,
                can_manage_users=False,
                can_export_raw_data=False,
                can_view_analytics=False,
                max_session_duration_minutes=30,
                requires_consent=True,
            ),
        }

    def set_role(self, user_id: str, role: UserRole) -> None:
        """Set a user's role."""
        self._roles[user_id] = role

    def get_role(self, user_id: str) -> UserRole:
        """Get a user's role, defaulting to ADULT."""
        return self._roles.get(user_id, UserRole.ADULT)

    def get_permissions(self, user_id: str) -> RolePermission:
        """Get permissions for a user."""
        role = self.get_role(user_id)
        return self._permissions[role]

    def is_admin(self, user_id: str) -> bool:
        return self.get_role(user_id) == UserRole.ADMIN

    def is_clinician(self, user_id: str) -> bool:
        return self.get_role(user_id) == UserRole.CLINICIAN

    def is_child(self, user_id: str) -> bool:
        return self.get_role(user_id) == UserRole.CHILD


class ModeManager:
    """Manages user modes (standard, child, clinical, professional)."""

    def __init__(self, role_manager: RoleManager) -> None:
        self._role_manager = role_manager
        self._modes: dict[str, UserMode] = {}

    def detect_mode_from_age(self, user_id: str, birth_year: int | None) -> UserMode:
        """Detect user mode based on birth year."""
        if birth_year is None:
            return UserMode.STANDARD
        age = datetime.now(timezone.utc).year - birth_year
        if age < 13:
            return UserMode.CHILD
        return UserMode.STANDARD

    def set_mode(self, user_id: str, mode: UserMode) -> None:
        """Set a user's mode explicitly."""
        self._modes[user_id] = mode

    def get_mode(self, user_id: str) -> UserMode:
        """Get a user's mode."""
        return self._modes.get(user_id, UserMode.STANDARD)

    def get_effective_mode(self, user_id: str, birth_year: int | None = None) -> UserMode:
        """Get effective mode considering role and birth year."""
        explicit_mode = self._modes.get(user_id)
        if explicit_mode:
            return explicit_mode
        if birth_year is not None:
            return self.detect_mode_from_age(user_id, birth_year)
        return UserMode.STANDARD


class ParentChildManager:
    """Manages parent-child account links."""

    def __init__(self) -> None:
        self._links: list[ParentChildLink] = []

    def link_child_to_parent(self, child_id: str, parent_id: str, relationship: str = "parent") -> ParentChildLink:
        """Create a parent-child link."""
        link = ParentChildLink(
            child_user_id=child_id,
            parent_user_id=parent_id,
            relationship=relationship,
        )
        self._links.append(link)
        return link

    def get_parent(self, child_id: str) -> ParentChildLink | None:
        """Get parent link for a child."""
        for link in self._links:
            if link.child_user_id == child_id and link.status == "active":
                return link
        return None

    def get_children(self, parent_id: str) -> list[ParentChildLink]:
        """Get all children for a parent."""
        return [
            link for link in self._links
            if link.parent_user_id == parent_id and link.status == "active"
        ]

    def revoke_link(self, child_id: str) -> bool:
        """Revoke a parent-child link."""
        for i, link in enumerate(self._links):
            if link.child_user_id == child_id and link.status == "active":
                self._links[i] = ParentChildLink(
                    child_user_id=link.child_user_id,
                    parent_user_id=link.parent_user_id,
                    relationship=link.relationship,
                    linked_at=link.linked_at,
                    status="revoked",
                )
                return True
        return False
