from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.schemas import TenantStatsResponse
from app.services.stats_service import StatsService
from app.services.stats_service import DEFAULT_SILENT_DAYS

router = APIRouter()
stats_service = StatsService()


def get_tenant_id(x_tenant_id: Optional[str] = Header(None)) -> int:
    if x_tenant_id is None:
        raise HTTPException(status_code=400, detail="X-Tenant-Id header is required")
    try:
        return int(x_tenant_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="X-Tenant-Id must be an integer")


@router.get("/", response_model=TenantStatsResponse)
def get_tenant_statistics(
    silent_days_threshold: int = Query(
        DEFAULT_SILENT_DAYS,
        ge=1,
        description="Number of days without any activity to consider a customer as silent"
    ),
    db: Session = Depends(get_db),
    tenant_id: int = Depends(get_tenant_id),
):
    return stats_service.get_tenant_stats(db, tenant_id, silent_days_threshold)
