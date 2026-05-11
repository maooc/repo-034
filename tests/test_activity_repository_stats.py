import pytest
from datetime import datetime, timedelta
from app.repositories.activity_repository import ActivityRepository


class TestActivityRepositoryCountByType:
    def test_counts_activities_by_type_correctly(
        self,
        test_db,
        create_basic_tenant_and_user,
        create_precise_test_customer,
        create_precise_test_activity,
        fixed_time_point
    ):
        setup = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        tenant = setup["tenant"]
        user = setup["user"]
        
        customer = create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Test Customer",
            created_at=fixed_time_point - timedelta(days=30)
        )
        
        for i in range(3):
            create_precise_test_activity(
                test_db,
                tenant_id=tenant.id,
                customer_id=customer.id,
                user_id=user.id,
                activity_type="phone",
                content=f"Phone call {i}",
                created_at=fixed_time_point - timedelta(days=i)
            )
        
        for i in range(2):
            create_precise_test_activity(
                test_db,
                tenant_id=tenant.id,
                customer_id=customer.id,
                user_id=user.id,
                activity_type="email",
                content=f"Email {i}",
                created_at=fixed_time_point - timedelta(days=i + 5)
            )
        
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=customer.id,
            user_id=user.id,
            activity_type="meeting",
            content="Meeting",
            created_at=fixed_time_point - timedelta(days=10)
        )
        
        repo = ActivityRepository()
        results = repo.count_by_type(test_db, tenant.id)
        
        counts = {item["type"]: item["count"] for item in results}
        
        assert counts.get("phone") == 3
        assert counts.get("email") == 2
        assert counts.get("meeting") == 1
        assert counts.get("note") is None or counts.get("note") == 0

    def test_tenant_isolation_for_activity_counts(
        self,
        test_db,
        create_basic_tenant_and_user,
        create_precise_test_customer,
        create_precise_test_activity,
        fixed_time_point
    ):
        setup1 = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        setup2 = create_basic_tenant_and_user(test_db, tenant_id=2, user_id=2)
        
        tenant1 = setup1["tenant"]
        tenant2 = setup2["tenant"]
        user1 = setup1["user"]
        user2 = setup2["user"]
        
        customer1 = create_precise_test_customer(
            test_db,
            tenant_id=tenant1.id,
            user_id=user1.id,
            name="T1 Customer",
            created_at=fixed_time_point - timedelta(days=30)
        )
        
        customer2 = create_precise_test_customer(
            test_db,
            tenant_id=tenant2.id,
            user_id=user2.id,
            name="T2 Customer",
            created_at=fixed_time_point - timedelta(days=30)
        )
        
        for i in range(3):
            create_precise_test_activity(
                test_db,
                tenant_id=tenant1.id,
                customer_id=customer1.id,
                user_id=user1.id,
                activity_type="phone",
                content=f"T1 Phone {i}",
                created_at=fixed_time_point - timedelta(days=i)
            )
        
        for i in range(5):
            create_precise_test_activity(
                test_db,
                tenant_id=tenant2.id,
                customer_id=customer2.id,
                user_id=user2.id,
                activity_type="phone",
                content=f"T2 Phone {i}",
                created_at=fixed_time_point - timedelta(days=i)
            )
        
        create_precise_test_activity(
            test_db,
            tenant_id=tenant1.id,
            customer_id=customer1.id,
            user_id=user1.id,
            activity_type="email",
            content="T1 Email",
            created_at=fixed_time_point - timedelta(days=1)
        )
        
        for i in range(2):
            create_precise_test_activity(
                test_db,
                tenant_id=tenant2.id,
                customer_id=customer2.id,
                user_id=user2.id,
                activity_type="email",
                content=f"T2 Email {i}",
                created_at=fixed_time_point - timedelta(days=i + 1)
            )
        
        repo = ActivityRepository()
        results_t1 = repo.count_by_type(test_db, tenant1.id)
        results_t2 = repo.count_by_type(test_db, tenant2.id)
        
        counts_t1 = {item["type"]: item["count"] for item in results_t1}
        counts_t2 = {item["type"]: item["count"] for item in results_t2}
        
        assert counts_t1.get("phone") == 3
        assert counts_t2.get("phone") == 5
        
        assert counts_t1.get("email") == 1
        assert counts_t2.get("email") == 2

    def test_empty_tenant_returns_empty_list(self, test_db, create_basic_tenant_and_user):
        setup = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        tenant = setup["tenant"]
        
        repo = ActivityRepository()
        results = repo.count_by_type(test_db, tenant.id)
        
        assert results == []

    def test_archived_customer_activities_still_counted(
        self,
        test_db,
        create_basic_tenant_and_user,
        create_precise_test_customer,
        create_precise_test_activity,
        fixed_time_point
    ):
        setup = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        tenant = setup["tenant"]
        user = setup["user"]
        
        active_customer = create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Active Customer",
            created_at=fixed_time_point - timedelta(days=30),
            status="active"
        )
        
        archived_customer = create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Archived Customer",
            created_at=fixed_time_point - timedelta(days=30),
            status="archived"
        )
        
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=active_customer.id,
            user_id=user.id,
            activity_type="phone",
            content="Active customer activity",
            created_at=fixed_time_point - timedelta(days=5)
        )
        
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=archived_customer.id,
            user_id=user.id,
            activity_type="phone",
            content="Archived customer activity",
            created_at=fixed_time_point - timedelta(days=3)
        )
        
        repo = ActivityRepository()
        results = repo.count_by_type(test_db, tenant.id)
        
        counts = {item["type"]: item["count"] for item in results}
        
        assert counts.get("phone") == 2, "Activities from archived customers should still be counted"

    def test_same_type_activities_across_customers(
        self,
        test_db,
        create_basic_tenant_and_user,
        create_precise_test_customer,
        create_precise_test_activity,
        fixed_time_point
    ):
        setup = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        tenant = setup["tenant"]
        user = setup["user"]
        
        customer1 = create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Customer 1",
            created_at=fixed_time_point - timedelta(days=30)
        )
        
        customer2 = create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Customer 2",
            created_at=fixed_time_point - timedelta(days=30)
        )
        
        for i in range(2):
            create_precise_test_activity(
                test_db,
                tenant_id=tenant.id,
                customer_id=customer1.id,
                user_id=user.id,
                activity_type="note",
                content=f"C1 Note {i}",
                created_at=fixed_time_point - timedelta(days=i)
            )
        
        for i in range(3):
            create_precise_test_activity(
                test_db,
                tenant_id=tenant.id,
                customer_id=customer2.id,
                user_id=user.id,
                activity_type="note",
                content=f"C2 Note {i}",
                created_at=fixed_time_point - timedelta(days=i + 2)
            )
        
        repo = ActivityRepository()
        results = repo.count_by_type(test_db, tenant.id)
        
        counts = {item["type"]: item["count"] for item in results}
        
        assert counts.get("note") == 5, "Should sum notes from all customers"
