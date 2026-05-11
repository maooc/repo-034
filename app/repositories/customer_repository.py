from datetime import datetime, timedelta
from typing import List, Optional
from sqlalchemy import or_, func
from sqlalchemy.orm import Session
from app.models.models import Customer, CustomerStatus, Activity
from app.schemas.schemas import CustomerCreate, CustomerUpdate
from app.repositories.base_repository import BaseRepository


class CustomerRepository(BaseRepository[Customer, CustomerCreate, CustomerUpdate]):
    def __init__(self):
        super().__init__(Customer)

    def search_customers(
        self,
        db: Session,
        tenant_id: int,
        keyword: Optional[str] = None,
        status: Optional[CustomerStatus] = None,
        responsible_id: Optional[int] = None,
        page: int = 1,
        page_size: int = 10,
    ) -> tuple[List[Customer], int]:
        query = db.query(Customer).filter(Customer.tenant_id == tenant_id)

        if keyword:
            keyword = f"%{keyword}%"
            query = query.filter(
                or_(
                    Customer.name.ilike(keyword),
                    Customer.email.ilike(keyword),
                    Customer.phone.ilike(keyword),
                    Customer.industry.ilike(keyword),
                )
            )

        if status:
            query = query.filter(Customer.status == status)

        if responsible_id:
            query = query.filter(Customer.responsible_id == responsible_id)

        total = query.count()

        offset = (page - 1) * page_size
        customers = query.order_by(Customer.created_at.desc()).offset(offset).limit(page_size).all()

        return customers, total

    def get_with_details(self, db: Session, id: int, tenant_id: int) -> Optional[Customer]:
        from app.models.models import Contact, Activity

        customer = db.query(Customer).filter(
            Customer.id == id,
            Customer.tenant_id == tenant_id
        ).first()

        if not customer:
            return None

        return customer

    def get_contact_count(self, db: Session, customer_id: int, tenant_id: int) -> int:
        from app.models.models import Contact
        return db.query(Contact).filter(
            Contact.customer_id == customer_id,
            Contact.tenant_id == tenant_id
        ).count()

    def get_last_activity_time(self, db: Session, customer_id: int, tenant_id: int) -> Optional:
        from app.models.models import Activity
        from sqlalchemy import desc

        activity = db.query(Activity).filter(
            Activity.customer_id == customer_id,
            Activity.tenant_id == tenant_id
        ).order_by(desc(Activity.created_at)).first()

        if activity:
            return activity.created_at
        return None

    def get_recent_activities(self, db: Session, customer_id: int, tenant_id: int, limit: int = 5) -> List:
        from app.models.models import Activity
        from sqlalchemy import desc

        return db.query(Activity).filter(
            Activity.customer_id == customer_id,
            Activity.tenant_id == tenant_id
        ).order_by(desc(Activity.created_at)).limit(limit).all()

    def archive(self, db: Session, id: int, tenant_id: int) -> Optional[Customer]:
        customer = self.get_by_id(db, id, tenant_id)
        if customer:
            customer.status = CustomerStatus.ARCHIVED
            db.add(customer)
            db.commit()
            db.refresh(customer)
        return customer

    def count_by_status(self, db: Session, tenant_id: int) -> dict:
        from sqlalchemy import case

        total = db.query(func.count(Customer.id)).filter(
            Customer.tenant_id == tenant_id
        ).scalar() or 0

        active_count = db.query(func.count(Customer.id)).filter(
            Customer.tenant_id == tenant_id,
            Customer.status == CustomerStatus.ACTIVE
        ).scalar() or 0

        archived_count = db.query(func.count(Customer.id)).filter(
            Customer.tenant_id == tenant_id,
            Customer.status == CustomerStatus.ARCHIVED
        ).scalar() or 0

        return {
            "total": total,
            "active": active_count,
            "archived": archived_count
        }

    def count_new_last_7_days(self, db: Session, tenant_id: int) -> int:
        seven_days_ago = datetime.utcnow() - timedelta(days=7)
        count = db.query(func.count(Customer.id)).filter(
            Customer.tenant_id == tenant_id,
            Customer.created_at >= seven_days_ago
        ).scalar() or 0
        return count

    def count_silent_customers(self, db: Session, tenant_id: int, days_threshold: int) -> int:
        threshold_date = datetime.utcnow() - timedelta(days=days_threshold)

        active_customers = db.query(Customer.id).filter(
            Customer.tenant_id == tenant_id,
            Customer.status == CustomerStatus.ACTIVE
        )

        recent_activity_customer_ids = db.query(Activity.customer_id).filter(
            Activity.tenant_id == tenant_id,
            Activity.created_at >= threshold_date
        ).distinct().all()

        recent_ids = {row[0] for row in recent_activity_customer_ids}

        silent_count = 0
        for customer_row in active_customers.all():
            if customer_row[0] not in recent_ids:
                silent_count += 1

        return silent_count
