from typing import Optional
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    OrganisationMember,
    Project,
    ProjectPermission,
    User,
    Workspace,
    WorkspaceMember,
)
from app.security import decode_token

bearer = HTTPBearer(auto_error=False)

ROLE_RANK = {
    "viewer": 1,
    "data_scientist": 2,
    "ml_engineer": 3,
    "admin": 4,
    "owner": 5,
    "member": 2,
    "editor": 3,
}


def get_current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    try:
        payload = decode_token(creds.credentials)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
    user = db.get(User, UUID(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive or missing")
    return user


def require_workspace(db: Session, user: User, workspace_id: UUID, min_role: str = "viewer") -> Workspace:
    ws = db.get(Workspace, workspace_id)
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    member = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user.id)
        .first()
    )
    org_member = (
        db.query(OrganisationMember)
        .filter(
            OrganisationMember.organisation_id == ws.organisation_id,
            OrganisationMember.user_id == user.id,
        )
        .first()
    )
    if not member and not (org_member and org_member.role in {"owner", "admin"}):
        raise HTTPException(status_code=403, detail="Workspace access denied")
    role = member.role if member else "admin"
    if ROLE_RANK.get(role, 0) < ROLE_RANK.get(min_role, 0) and not user.is_platform_admin:
        raise HTTPException(status_code=403, detail="Insufficient workspace role")
    return ws


def require_project(db: Session, user: User, project_id: UUID, min_role: str = "viewer") -> Project:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    require_workspace(db, user, project.workspace_id, min_role="viewer")
    perm = (
        db.query(ProjectPermission)
        .filter(ProjectPermission.project_id == project_id, ProjectPermission.user_id == user.id)
        .first()
    )
    ws_member = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.workspace_id == project.workspace_id, WorkspaceMember.user_id == user.id)
        .first()
    )
    if perm:
        role = perm.role
        needed = {"viewer": "viewer", "data_scientist": "editor", "ml_engineer": "editor", "admin": "owner"}.get(
            min_role, "viewer"
        )
        if ROLE_RANK.get(role, 0) < ROLE_RANK.get(needed, 0) and not user.is_platform_admin:
            raise HTTPException(status_code=403, detail="Insufficient project permission")
    elif ws_member and ROLE_RANK.get(ws_member.role, 0) < ROLE_RANK.get(min_role, 0) and not user.is_platform_admin:
        raise HTTPException(status_code=403, detail="Insufficient workspace role")
    return project


def audit(db: Session, actor_id, action: str, resource_type: str, resource_id: str | None, details: dict, workspace_id=None):
    from app.models import AuditLog

    db.add(
        AuditLog(
            actor_id=actor_id,
            workspace_id=workspace_id,
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id) if resource_id else None,
            details=details,
        )
    )


def activity(db: Session, workspace_id, project_id, actor_id, action: str, entity_type: str, entity_id, details: dict):
    from app.models import ActivityEvent

    db.add(
        ActivityEvent(
            workspace_id=workspace_id,
            project_id=project_id,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id else None,
            details=details,
        )
    )
