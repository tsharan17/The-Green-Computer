"""How much one workspace may keep on a shared server, so no account can fill the database for everyone."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import ArtifactRow, ExportRow, HardwareDraftRow, ProjectRow, RunRow
from app.security import _int_env, max_custom_items, max_workspace_storage_bytes


def check_storage(db: Session, workspace_id: int, incoming: int) -> None:
    """Uploaded files and generated exports share one allowance."""
    cap = max_workspace_storage_bytes()
    if not cap:
        return
    used = incoming
    for row in (ArtifactRow, ExportRow):
        q = select(func.coalesce(func.sum(row.size_bytes), 0)).where(row.workspace_id == workspace_id, row.blob_key.is_not(None))
        used += int(db.scalar(q) or 0)
    if used > cap:
        raise HTTPException(503, f"This workspace has reached its storage limit of {cap // (1024 * 1024)} MB. "
                                 "Delete files you no longer need, or set how long exports are kept under Account.")  # fmt: skip


def check_rows(db: Session, model: Any, workspace_id: int, what: str, incoming: int = 1) -> None:
    """A cap on saved records of one kind (traces, plans, map versions, measurements, devices)."""
    cap = _int_env("GC_MAX_ROWS_PER_KIND", 2000)
    n = db.scalar(select(func.count()).select_from(model).where(model.workspace_id == workspace_id)) or 0
    if cap and n + incoming > cap:
        raise HTTPException(503, f"This workspace has reached its limit of {cap} saved {what}. "
                                 "Set how long to keep them under Account, or use another workspace.")  # fmt: skip


def check_devices(db: Session, workspace_id: int) -> None:
    cap = max_custom_items()
    n = db.scalar(select(func.count()).select_from(HardwareDraftRow).where(HardwareDraftRow.workspace_id == workspace_id)) or 0
    if cap and n >= cap:
        raise HTTPException(503, "This workspace has reached its limit of custom devices.")


def check_runs(db: Session, project_id: int) -> None:
    """Saved analyses are the largest records. They belong to a project, so count them through it."""
    cap = _int_env("GC_MAX_SAVED_ANALYSES", 1000)
    if not cap:
        return
    ws = select(ProjectRow.workspace_id).where(ProjectRow.id == project_id).scalar_subquery()
    n = db.scalar(select(func.count(RunRow.id)).join(ProjectRow, ProjectRow.id == RunRow.project_id)
                  .where(ProjectRow.workspace_id == ws)) or 0  # fmt: skip
    if n >= cap:
        raise HTTPException(503, f"This workspace has reached its limit of {cap} saved analyses. Use another workspace.")
