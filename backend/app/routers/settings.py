from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import get_current_user
from app.models import AuditLog, PlatformSetting, User
from app.schemas import SettingsUpdate

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
def get_platform_settings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    settings = get_settings()
    limits = db.get(PlatformSetting, "limits")
    promotion = db.get(PlatformSetting, "promotion")
    return {
        "max_upload_bytes": (limits.value.get("max_upload_bytes") if limits else settings.max_upload_bytes),
        "max_dataset_rows": (limits.value.get("max_dataset_rows") if limits else settings.max_dataset_rows),
        "promotion": promotion.value if promotion else {"require_validation_pass": True, "production_min_metrics": {"classification": {"f1": 0.5}}},
        "environment": settings.environment,
    }


@router.put("")
def update_settings(body: SettingsUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.is_platform_admin:
        raise HTTPException(status_code=403, detail="Platform admin required")
    limits = db.get(PlatformSetting, "limits") or PlatformSetting(key="limits", value={})
    promotion = db.get(PlatformSetting, "promotion") or PlatformSetting(key="promotion", value={})
    if body.max_upload_bytes is not None:
        limits.value = {**limits.value, "max_upload_bytes": body.max_upload_bytes}
    if body.max_dataset_rows is not None:
        limits.value = {**limits.value, "max_dataset_rows": body.max_dataset_rows}
    if body.production_min_metrics is not None:
        promotion.value = {**promotion.value, "production_min_metrics": body.production_min_metrics}
    if body.require_validation_pass is not None:
        promotion.value = {**promotion.value, "require_validation_pass": body.require_validation_pass}
    db.merge(limits)
    db.merge(promotion)
    db.commit()
    return {"ok": True}


@router.get("/audit")
def audit_logs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.is_platform_admin:
        raise HTTPException(status_code=403, detail="Platform admin required")
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(200).all()
    return [
        {
            "id": str(r.id),
            "action": r.action,
            "resource_type": r.resource_type,
            "resource_id": r.resource_id,
            "details": r.details,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
