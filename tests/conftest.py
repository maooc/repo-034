import pytest
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.database import Base, get_db
from app.config import settings
from main import app


@pytest.fixture(scope="function")
def test_db():
    engine = create_engine(
        settings.TEST_DATABASE_URL,
        connect_args={"check_same_thread": False}
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    Base.metadata.create_all(bind=engine)
    
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def fixed_time_point():
    return datetime(2024, 1, 15, 12, 0, 0)


@pytest.fixture
def create_precise_test_customer():
    def _create_precise_test_customer(
        db,
        tenant_id: int,
        user_id: int,
        name: str,
        created_at: datetime,
        status: str = "active"
    ):
        from app.models.models import Customer, CustomerStatus
        
        status_enum = CustomerStatus.ACTIVE if status == "active" else CustomerStatus.ARCHIVED
        
        customer = Customer(
            tenant_id=tenant_id,
            name=name,
            status=status_enum,
            creator_id=user_id,
            created_at=created_at,
            updated_at=created_at
        )
        db.add(customer)
        db.commit()
        db.refresh(customer)
        return customer
    
    return _create_precise_test_customer


@pytest.fixture
def create_precise_test_activity():
    def _create_precise_test_activity(
        db,
        tenant_id: int,
        customer_id: int,
        user_id: int,
        activity_type: str,
        content: str,
        created_at: datetime
    ):
        from app.models.models import Activity, ActivityType
        
        type_enum = ActivityType(activity_type)
        
        activity = Activity(
            tenant_id=tenant_id,
            customer_id=customer_id,
            user_id=user_id,
            type=type_enum,
            content=content,
            created_at=created_at,
            updated_at=created_at
        )
        db.add(activity)
        db.commit()
        db.refresh(activity)
        return activity
    
    return _create_precise_test_activity


@pytest.fixture
def create_basic_tenant_and_user():
    def _create_basic_tenant_and_user(db, tenant_id: int, user_id: int):
        from app.models.models import Tenant, User
        
        tenant = Tenant(id=tenant_id, name=f"Tenant {tenant_id}")
        user = User(id=user_id, tenant_id=tenant_id, name=f"User {user_id}", email=f"user{user_id}@example.com")
        
        db.add_all([tenant, user])
        db.commit()
        db.refresh(tenant)
        db.refresh(user)
        
        return {"tenant": tenant, "user": user}
    
    return _create_basic_tenant_and_user


@pytest.fixture(scope="function")
def client(test_db):
    def override_get_db():
        try:
            yield test_db
        finally:
            test_db.close()
    
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def setup_test_data(test_db):
    from app.models.models import Tenant, User, Customer, Contact, Activity, CustomerStatus, ActivityType
    
    tenant1 = Tenant(id=1, name="Tenant One")
    tenant2 = Tenant(id=2, name="Tenant Two")
    test_db.add_all([tenant1, tenant2])
    test_db.commit()
    
    user1 = User(id=1, tenant_id=1, name="User One", email="user1@example.com")
    user2 = User(id=2, tenant_id=2, name="User Two", email="user2@example.com")
    test_db.add_all([user1, user2])
    test_db.commit()
    
    customer1 = Customer(
        id=1,
        tenant_id=1,
        name="Acme Corporation",
        email="info@acme.com",
        phone="123-456-7890",
        industry="Technology",
        status=CustomerStatus.ACTIVE,
        creator_id=1
    )
    customer2 = Customer(
        id=2,
        tenant_id=2,
        name="Another Company",
        email="info@another.com",
        status=CustomerStatus.ACTIVE,
        creator_id=2
    )
    customer3 = Customer(
        id=3,
        tenant_id=1,
        name="Beta Industries",
        email="contact@beta.com",
        phone="987-654-3210",
        industry="Core Manufacturing",
        status=CustomerStatus.ACTIVE,
        creator_id=1
    )
    test_db.add_all([customer1, customer2, customer3])
    test_db.commit()
    
    contact1 = Contact(
        id=1,
        tenant_id=1,
        customer_id=1,
        name="John Smith",
        email="john@acme.com",
        phone="555-1234",
        is_primary=1
    )
    test_db.add(contact1)
    test_db.commit()
    
    activity1 = Activity(
        id=1,
        tenant_id=1,
        customer_id=1,
        user_id=1,
        type=ActivityType.PHONE,
        content="Initial phone call with John Smith"
    )
    test_db.add(activity1)
    test_db.commit()
    
    yield {
        "tenant1": tenant1,
        "tenant2": tenant2,
        "user1": user1,
        "user2": user2,
        "customer1": customer1,
        "customer2": customer2,
        "customer3": customer3,
        "contact1": contact1,
        "activity1": activity1
    }
