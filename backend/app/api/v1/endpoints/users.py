"""EPIC-16: User roles, modes, and parent-child management endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.v1._shared import (
    _mode_manager,
    _parent_child_manager,
    _role_manager,
    current_user,
    data,
    UserMode,
    UserRole,
)
from app.core.errors import AppError
from app.domains.users.models import UserRecord

router = APIRouter()


@router.get("/users/role")
def get_user_role(user: UserRecord = Depends(current_user)) -> dict[str, object]:
    """Get current user's role and permissions."""
    role = _role_manager.get_role(user.id)
    perms = _role_manager.get_permissions(user.id)
    return data({
        "user_id": user.id,
        "role": role.value,
        "permissions": {
            "can_access_clinical_data": perms.can_access_clinical_data,
            "can_manage_users": perms.can_manage_users,
            "can_export_raw_data": perms.can_export_raw_data,
            "can_view_analytics": perms.can_view_analytics,
            "max_session_duration_minutes": perms.max_session_duration_minutes,
            "requires_consent": perms.requires_consent,
        },
    })


@router.put("/users/role")
def update_user_role(
    payload: dict[str, str],
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    """Update user role (admin only)."""
    if not _role_manager.is_admin(user.id):
        raise AppError(code="forbidden", message="Admin access required", status_code=403)
    target_user_id = payload.get("user_id", "")
    new_role = UserRole(payload.get("role", "adult"))
    _role_manager.set_role(target_user_id, new_role)
    return data({"user_id": target_user_id, "role": new_role.value})


@router.get("/users/mode")
def get_user_mode(user: UserRecord = Depends(current_user)) -> dict[str, object]:
    """Get effective user mode."""
    birth_year = user.birth_year
    mode = _mode_manager.get_effective_mode(user.id, birth_year)
    return data({
        "user_id": user.id,
        "mode": mode.value,
        "birth_year": birth_year,
    })


@router.put("/users/mode")
def update_user_mode(
    payload: dict[str, str],
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    """Update user mode."""
    new_mode = UserMode(payload.get("mode", "standard"))
    _mode_manager.set_mode(user.id, new_mode)
    return data({"user_id": user.id, "mode": new_mode.value})


@router.post("/users/parent-child/link", status_code=201)
def link_parent_child(
    payload: dict[str, str],
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    """Link a child account to a parent."""
    child_id = payload.get("child_user_id", "")
    parent_id = payload.get("parent_user_id", user.id)
    relationship = payload.get("relationship", "parent")
    link = _parent_child_manager.link_child_to_parent(child_id, parent_id, relationship)
    return data({
        "child_user_id": link.child_user_id,
        "parent_user_id": link.parent_user_id,
        "relationship": link.relationship,
        "status": link.status,
    })


@router.get("/users/parent-child/children")
def get_children(user: UserRecord = Depends(current_user)) -> dict[str, object]:
    """Get all children linked to current user."""
    children = _parent_child_manager.get_children(user.id)
    return data({
        "parent_user_id": user.id,
        "children": [
            {"child_user_id": c.child_user_id, "relationship": c.relationship}
            for c in children
        ],
    })


@router.delete("/users/parent-child/link/{child_user_id}")
def revoke_parent_child_link(
    child_user_id: str,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    """Revoke a parent-child link."""
    success = _parent_child_manager.revoke_link(child_user_id)
    return data({"child_user_id": child_user_id, "revoked": success})
