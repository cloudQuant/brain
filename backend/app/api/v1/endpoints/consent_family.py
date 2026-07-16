"""Consent, family summary, and monthly report endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.v1._shared import (
    ConsentGrantRequest,
    current_user,
    data,
    store_from,
)
from app.core.errors import AppError
from app.domains.users.models import UserRecord

router = APIRouter()


@router.post("/consent-grants", status_code=status.HTTP_201_CREATED)
def grant_consent(
    request: Request, payload: ConsentGrantRequest,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    viewer = store.get_user_by_email(payload.viewer_email)
    if not viewer:
        raise AppError(code="viewer_not_found", message="Viewer account not found", status_code=404)
    grant_id = store.grant_consent(user_id=user.id, viewer_user_id=viewer.id)
    store.write_audit(user_id=user.id, action="grant_consent", resource_type="consent_grant", resource_id=viewer.id)
    return data({"grant_id": grant_id, "viewer_user_id": viewer.id})


@router.delete("/consent-grants/{viewer_user_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_consent(
    request: Request, viewer_user_id: str,
    user: UserRecord = Depends(current_user),
) -> Response:
    store = store_from(request)
    store.revoke_consent(user_id=user.id, viewer_user_id=viewer_user_id)
    store.write_audit(user_id=user.id, action="revoke_consent", resource_type="consent_grant", resource_id=viewer_user_id)
    return Response(status_code=204)


@router.get("/consent-grants")
def list_outgoing_grants(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    return data(store_from(request).list_outgoing_grants(user.id))


@router.get("/consent-grants/incoming")
def list_incoming_grants(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    return data(store_from(request).list_incoming_grants(user.id))


@router.get("/family/summary/{user_id}")
def family_summary(
    request: Request, user_id: str,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    if not store.has_consent(user_id=user_id, viewer_user_id=user.id):
        raise AppError(code="forbidden", message="You are not authorized to view this summary", status_code=403)
    return data(store.family_monthly_summary(user_id))


@router.post("/family/report/monthly/{user_id}", status_code=201)
def generate_monthly_report(
    request: Request, user_id: str,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    """Generate a monthly family report (JSON format, NFR-11 compliant)."""
    store = store_from(request)
    # Viewer can generate report about themselves, or about someone who granted them consent
    if user_id != user.id and not store.has_consent(user_id=user_id, viewer_user_id=user.id):
        raise AppError(code="forbidden", message="You are not authorized to view this summary", status_code=403)
    report = store.generate_monthly_report(user_id, user.id)
    return data(report)
