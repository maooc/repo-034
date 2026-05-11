from sqlalchemy.orm import Session
from app.schemas.schemas import (
    TenantStatsResponse,
    CustomerStatusStats,
    ActivityTypeStats
)
from app.repositories.customer_repository import CustomerRepository
from app.repositories.activity_repository import ActivityRepository
from app.models.models import ActivityType


DEFAULT_SILENT_DAYS = 30


class StatsService:
    def __init__(self):
        self.customer_repository = CustomerRepository()
        self.activity_repository = ActivityRepository()

    def get_tenant_stats(
        self,
        db: Session,
        tenant_id: int,
        silent_days_threshold: int = DEFAULT_SILENT_DAYS
    ) -> TenantStatsResponse:
        customer_stats = self.customer_repository.count_by_status(db, tenant_id)
        new_last_7_days = self.customer_repository.count_new_last_7_days(db, tenant_id)
        activities_by_type_raw = self.activity_repository.count_by_type(db, tenant_id)
        silent_customers = self.customer_repository.count_silent_customers(
            db, tenant_id, silent_days_threshold
        )

        all_types = {t.value: 0 for t in ActivityType}
        for item in activities_by_type_raw:
            all_types[item["type"]] = item["count"]

        activities_by_type = [
            ActivityTypeStats(type=ActivityType(t), count=c)
            for t, c in all_types.items()
        ]

        return TenantStatsResponse(
            customers=CustomerStatusStats(
                total=customer_stats["total"],
                active=customer_stats["active"],
                archived=customer_stats["archived"]
            ),
            new_last_7_days=new_last_7_days,
            activities_by_type=activities_by_type,
            silent_customers=silent_customers
        )
