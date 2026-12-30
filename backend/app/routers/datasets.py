import io
from uuid import UUID, uuid4

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import activity, get_current_user, require_project
from app.ml.profile import infer_schema, profile_dataframe
from app.models import Dataset, DatasetVersion, PlatformSetting, User
from app.schemas import DatasetConfigUpdate
from app.storage import get_storage

router = APIRouter(prefix="/api/datasets", tags=["datasets"])

ALLOWED_EXT = {".csv"}


def _limits(db: Session) -> tuple[int, int]:
    settings = get_settings()
    max_bytes, max_rows = settings.max_upload_bytes, settings.max_dataset_rows
    row = db.get(PlatformSetting, "limits")
    if row:
        max_bytes = int(row.value.get("max_upload_bytes", max_bytes))
        max_rows = int(row.value.get("max_dataset_rows", max_rows))
    return max_bytes, max_rows


@router.get("")
def list_datasets(project_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_project(db, user, project_id)
    datasets = db.query(Dataset).filter(Dataset.project_id == project_id).order_by(Dataset.created_at.asc()).all()
    out = []
    for ds in datasets:
        versions = (
            db.query(DatasetVersion).filter(DatasetVersion.dataset_id == ds.id).order_by(DatasetVersion.version.desc()).all()
        )
        out.append(
            {
                "id": str(ds.id),
                "name": ds.name,
                "description": ds.description,
                "created_at": ds.created_at.isoformat(),
                "versions": [
                    {
                        "id": str(v.id),
                        "version": v.version,
                        "row_count": v.row_count,
                        "column_count": v.column_count,
                        "target_column": v.target_column,
                        "created_at": v.created_at.isoformat(),
                    }
                    for v in versions
                ],
            }
        )
    return out


@router.post("/upload")
async def upload_dataset(
    project_id: UUID = Form(...),
    name: str = Form(...),
    description: str = Form(""),
    dataset_id: UUID | None = Form(None),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = require_project(db, user, project_id, min_role="data_scientist")
    filename = file.filename or "upload.csv"
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV uploads are accepted")
    data = await file.read()
    max_bytes, max_rows = _limits(db)
    if len(data) > max_bytes:
        raise HTTPException(status_code=400, detail=f"File exceeds size limit of {max_bytes} bytes")
    if b"\x00" in data[:1024]:
        raise HTTPException(status_code=400, detail="Binary files are not accepted")
    try:
        df = pd.read_csv(io.BytesIO(data))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"CSV could not be parsed: {exc}") from exc
    if df.empty:
        raise HTTPException(status_code=400, detail="CSV contains no rows")
    if len(df) > max_rows:
        raise HTTPException(status_code=400, detail=f"Dataset exceeds row limit of {max_rows}")
    if dataset_id:
        dataset = db.get(Dataset, dataset_id)
        if not dataset or dataset.project_id != project.id:
            raise HTTPException(status_code=404, detail="Dataset not found")
        last = (
            db.query(DatasetVersion)
            .filter(DatasetVersion.dataset_id == dataset.id)
            .order_by(DatasetVersion.version.desc())
            .first()
        )
        version_num = (last.version + 1) if last else 1
    else:
        dataset = Dataset(project_id=project.id, name=name, description=description, created_by=user.id)
        db.add(dataset)
        db.flush()
        version_num = 1
    key = f"datasets/{project.id}/{dataset.id}/v{version_num}-{uuid4().hex}.csv"
    get_storage().put_bytes(key, data)
    schema = infer_schema(df)
    profile = profile_dataframe(df)
    version = DatasetVersion(
        dataset_id=dataset.id,
        version=version_num,
        storage_key=key,
        original_filename=filename,
        row_count=int(len(df)),
        column_count=int(df.shape[1]),
        schema_json=schema,
        profile_json=profile,
        feature_columns=[c for c in df.columns],
        split_config={"test_size": 0.2, "random_seed": 42},
        created_by=user.id,
    )
    db.add(version)
    activity(db, project.workspace_id, project.id, user.id, "upload", "dataset", dataset.id, {"version": version_num})
    db.commit()
    db.refresh(version)
    return {"dataset_id": str(dataset.id), "version_id": str(version.id), "version": version.version, "profile": profile}


@router.get("/versions/{version_id}")
def get_version(version_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    version = db.get(DatasetVersion, version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Dataset version not found")
    dataset = db.get(Dataset, version.dataset_id)
    require_project(db, user, dataset.project_id)
    return {
        "id": str(version.id),
        "dataset_id": str(dataset.id),
        "dataset_name": dataset.name,
        "project_id": str(dataset.project_id),
        "version": version.version,
        "row_count": version.row_count,
        "column_count": version.column_count,
        "schema": version.schema_json,
        "profile": version.profile_json,
        "target_column": version.target_column,
        "feature_columns": version.feature_columns,
        "split_config": version.split_config,
        "original_filename": version.original_filename,
        "created_at": version.created_at.isoformat(),
    }


@router.patch("/versions/{version_id}")
def update_version_config(
    version_id: UUID,
    body: DatasetConfigUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    version = db.get(DatasetVersion, version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Dataset version not found")
    dataset = db.get(Dataset, version.dataset_id)
    require_project(db, user, dataset.project_id, min_role="data_scientist")
    cols = set(version.profile_json.get("columns") or [])
    if body.target_column is not None:
        if body.target_column not in cols:
            raise HTTPException(status_code=400, detail="Target column is not in the dataset")
        version.target_column = body.target_column
    if body.feature_columns is not None:
        unknown = [c for c in body.feature_columns if c not in cols]
        if unknown:
            raise HTTPException(status_code=400, detail=f"Unknown feature columns: {unknown}")
        version.feature_columns = body.feature_columns
    if body.split_config is not None:
        version.split_config = body.split_config
    db.commit()
    return {"ok": True}
