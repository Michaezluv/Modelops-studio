from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import Organisation, OrganisationMember, User, Workspace, WorkspaceMember
from app.schemas import OrgOut, WorkspaceOut

router = APIRouter(prefix="/api", tags=["organisations"])


@router.get("/organisations", response_model=list[OrgOut])
def list_orgs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Organisation, OrganisationMember)
        .join(OrganisationMember, OrganisationMember.organisation_id == Organisation.id)
        .filter(OrganisationMember.user_id == user.id)
        .all()
    )
    return [OrgOut(id=o.id, name=o.name, slug=o.slug, role=m.role) for o, m in rows]


@router.get("/workspaces", response_model=list[WorkspaceOut])
def list_workspaces(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Workspace, WorkspaceMember)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .filter(WorkspaceMember.user_id == user.id)
        .all()
    )
    out = [WorkspaceOut(id=w.id, organisation_id=w.organisation_id, name=w.name, slug=w.slug, role=m.role) for w, m in rows]
    if user.is_platform_admin:
        seen = {w.id for w, _ in rows}
        for w in db.query(Workspace).all():
            if w.id not in seen:
                out.append(WorkspaceOut(id=w.id, organisation_id=w.organisation_id, name=w.name, slug=w.slug, role="admin"))
    return out
