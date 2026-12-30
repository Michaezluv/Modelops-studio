from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import activity, audit, get_current_user, require_project, require_workspace
from app.models import ActivityEvent, Project, ProjectPermission, User, WorkspaceMember
from app.schemas import ProjectCreate, ProjectOut, ProjectUpdate

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
def list_projects(workspace_id: UUID | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Project)
    if workspace_id:
        require_workspace(db, user, workspace_id)
        q = q.filter(Project.workspace_id == workspace_id)
    else:
        ws_ids = [m.workspace_id for m in db.query(WorkspaceMember).filter(WorkspaceMember.user_id == user.id).all()]
        q = q.filter(Project.workspace_id.in_(ws_ids or [UUID(int=0)]))
    return q.order_by(Project.created_at.desc()).all()


@router.post("", response_model=ProjectOut)
def create_project(body: ProjectCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ws = require_workspace(db, user, body.workspace_id, min_role="data_scientist")
    project = Project(workspace_id=ws.id, name=body.name, description=body.description, created_by=user.id)
    db.add(project)
    db.flush()
    db.add(ProjectPermission(project_id=project.id, user_id=user.id, role="owner"))
    activity(db, ws.id, project.id, user.id, "create", "project", project.id, {"name": project.name})
    audit(db, user.id, "project.create", "project", str(project.id), {"name": project.name}, ws.id)
    db.commit()
    db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return require_project(db, user, project_id)


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(project_id: UUID, body: ProjectUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = require_project(db, user, project_id, min_role="data_scientist")
    if body.name is not None:
        project.name = body.name
    if body.description is not None:
        project.description = body.description
    project.updated_at = datetime.now(timezone.utc)
    activity(db, project.workspace_id, project.id, user.id, "update", "project", project.id, body.model_dump())
    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}")
def delete_project(project_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = require_project(db, user, project_id, min_role="admin")
    activity(db, project.workspace_id, project.id, user.id, "delete", "project", project.id, {"name": project.name})
    db.delete(project)
    db.commit()
    return {"ok": True}


@router.get("/{project_id}/activity")
def project_activity(project_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_project(db, user, project_id)
    rows = (
        db.query(ActivityEvent)
        .filter(ActivityEvent.project_id == project_id)
        .order_by(ActivityEvent.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": str(r.id),
            "action": r.action,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "details": r.details,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/{project_id}/permissions")
def set_permission(
    project_id: UUID,
    payload: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = require_project(db, user, project_id, min_role="admin")
    target_id = UUID(payload["user_id"])
    role = payload.get("role", "viewer")
    existing = (
        db.query(ProjectPermission)
        .filter(ProjectPermission.project_id == project_id, ProjectPermission.user_id == target_id)
        .first()
    )
    if existing:
        existing.role = role
    else:
        db.add(ProjectPermission(project_id=project_id, user_id=target_id, role=role))
    audit(db, user.id, "project.permission", "project", str(project_id), {"user_id": str(target_id), "role": role}, project.workspace_id)
    db.commit()
    return {"ok": True}
