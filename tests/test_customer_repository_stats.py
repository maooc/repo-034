import pytest
from datetime import datetime, timedelta
from app.repositories.customer_repository import CustomerRepository
from app.models.models import CustomerStatus


class TestCustomerRepositoryCountNewLast7Days:
    def test_customer_created_exactly_7_days_ago_is_counted(
        self,
        test_db,
        create_basic_tenant_and_user,
        create_precise_test_customer,
        fixed_time_point
    ):
        setup = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        tenant = setup["tenant"]
        user = setup["user"]
        
        seven_days_ago = fixed_time_point - timedelta(days=7)
        create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Exactly 7 Days Ago",
            created_at=seven_days_ago
        )
        
        import app.repositories.customer_repository as repo_module
        original_utcnow = repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        repo_module.datetime = MockDatetime
        
        try:
            repo = CustomerRepository()
            count = repo.count_new_last_7_days(test_db, tenant.id)
            
            assert count == 1, "Customer created exactly 7 days ago should be counted"
        finally:
            repo_module.datetime = original_utcnow

    def test_customer_created_7_days_and_1_second_ago_is_not_counted(
        self,
        test_db,
        create_basic_tenant_and_user,
        create_precise_test_customer,
        fixed_time_point
    ):
        setup = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        tenant = setup["tenant"]
        user = setup["user"]
        
        seven_days_one_second_ago = fixed_time_point - timedelta(days=7, seconds=1)
        create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="7 Days 1 Second Ago",
            created_at=seven_days_one_second_ago
        )
        
        import app.repositories.customer_repository as repo_module
        original_utcnow = repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        repo_module.datetime = MockDatetime
        
        try:
            repo = CustomerRepository()
            count = repo.count_new_last_7_days(test_db, tenant.id)
            
            assert count == 0, "Customer created 7 days and 1 second ago should NOT be counted"
        finally:
            repo_module.datetime = original_utcnow

    def test_customer_created_6_days_ago_is_counted(
        self,
        test_db,
        create_basic_tenant_and_user,
        create_precise_test_customer,
        fixed_time_point
    ):
        setup = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        tenant = setup["tenant"]
        user = setup["user"]
        
        six_days_ago = fixed_time_point - timedelta(days=6)
        create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="6 Days Ago",
            created_at=six_days_ago
        )
        
        import app.repositories.customer_repository as repo_module
        original_utcnow = repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        repo_module.datetime = MockDatetime
        
        try:
            repo = CustomerRepository()
            count = repo.count_new_last_7_days(test_db, tenant.id)
            
            assert count == 1, "Customer created 6 days ago should be counted"
        finally:
            repo_module.datetime = original_utcnow

    def test_archived_customer_created_in_last_7_days_is_still_counted(
        self,
        test_db,
        create_basic_tenant_and_user,
        create_precise_test_customer,
        fixed_time_point
    ):
        setup = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        tenant = setup["tenant"]
        user = setup["user"]
        
        three_days_ago = fixed_time_point - timedelta(days=3)
        create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Archived But New",
            created_at=three_days_ago,
            status="archived"
        )
        
        import app.repositories.customer_repository as repo_module
        original_utcnow = repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        repo_module.datetime = MockDatetime
        
        try:
            repo = CustomerRepository()
            count = repo.count_new_last_7_days(test_db, tenant.id)
            
            assert count == 1, "Archived customer created in last 7 days should still be counted"
        finally:
            repo_module.datetime = original_utcnow

    def test_tenant_isolation_for_new_customers(
        self,
        test_db,
        create_basic_tenant_and_user,
        create_precise_test_customer,
        fixed_time_point
    ):
        setup1 = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        setup2 = create_basic_tenant_and_user(test_db, tenant_id=2, user_id=2)
        
        tenant1 = setup1["tenant"]
        tenant2 = setup2["tenant"]
        user1 = setup1["user"]
        user2 = setup2["user"]
        
        three_days_ago = fixed_time_point - timedelta(days=3)
        create_precise_test_customer(
            test_db,
            tenant_id=tenant1.id,
            user_id=user1.id,
            name="Tenant 1 Customer",
            created_at=three_days_ago
        )
        create_precise_test_customer(
            test_db,
            tenant_id=tenant1.id,
            user_id=user1.id,
            name="Tenant 1 Customer 2",
            created_at=three_days_ago
        )
        create_precise_test_customer(
            test_db,
            tenant_id=tenant2.id,
            user_id=user2.id,
            name="Tenant 2 Customer",
            created_at=three_days_ago
        )
        
        import app.repositories.customer_repository as repo_module
        original_utcnow = repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        repo_module.datetime = MockDatetime
        
        try:
            repo = CustomerRepository()
            count_tenant1 = repo.count_new_last_7_days(test_db, tenant1.id)
            count_tenant2 = repo.count_new_last_7_days(test_db, tenant2.id)
            
            assert count_tenant1 == 2, "Tenant 1 should have 2 new customers"
            assert count_tenant2 == 1, "Tenant 2 should have 1 new customer"
        finally:
            repo_module.datetime = original_utcnow


class TestCustomerRepositoryCountSilentCustomers:
    def test_customer_with_no_activities_is_silent(
        self,
        test_db,
        create_basic_tenant_and_user,
        create_precise_test_customer,
        fixed_time_point
    ):
        setup = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        tenant = setup["tenant"]
        user = setup["user"]
        
        create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="No Activities Customer",
            created_at=fixed_time_point - timedelta(days=60)
        )
        
        import app.repositories.customer_repository as repo_module
        original_utcnow = repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        repo_module.datetime = MockDatetime
        
        try:
            repo = CustomerRepository()
            silent_count = repo.count_silent_customers(test_db, tenant.id, days_threshold=30)
            
            assert silent_count == 1, "Customer with no activities should be counted as silent"
        finally:
            repo_module.datetime = original_utcnow

    def test_customer_with_recent_activity_is_not_silent(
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
            name="Recent Activity Customer",
            created_at=fixed_time_point - timedelta(days=60)
        )
        
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=customer.id,
            user_id=user.id,
            activity_type="phone",
            content="Recent call",
            created_at=fixed_time_point - timedelta(days=10)
        )
        
        import app.repositories.customer_repository as repo_module
        original_utcnow = repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        repo_module.datetime = MockDatetime
        
        try:
            repo = CustomerRepository()
            silent_count = repo.count_silent_customers(test_db, tenant.id, days_threshold=30)
            
            assert silent_count == 0, "Customer with activity in last 30 days should NOT be silent"
        finally:
            repo_module.datetime = original_utcnow

    def test_customer_with_activity_exactly_at_threshold_is_not_silent(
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
            name="Threshold Activity Customer",
            created_at=fixed_time_point - timedelta(days=60)
        )
        
        exactly_30_days_ago = fixed_time_point - timedelta(days=30)
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=customer.id,
            user_id=user.id,
            activity_type="email",
            content="Exactly 30 days ago",
            created_at=exactly_30_days_ago
        )
        
        import app.repositories.customer_repository as repo_module
        original_utcnow = repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        repo_module.datetime = MockDatetime
        
        try:
            repo = CustomerRepository()
            silent_count = repo.count_silent_customers(test_db, tenant.id, days_threshold=30)
            
            assert silent_count == 0, "Customer with activity exactly at threshold should NOT be silent"
        finally:
            repo_module.datetime = original_utcnow

    def test_customer_with_activity_just_past_threshold_is_silent(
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
            name="Past Threshold Customer",
            created_at=fixed_time_point - timedelta(days=60)
        )
        
        just_past_30_days = fixed_time_point - timedelta(days=30, seconds=1)
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=customer.id,
            user_id=user.id,
            activity_type="meeting",
            content="Just past 30 days",
            created_at=just_past_30_days
        )
        
        import app.repositories.customer_repository as repo_module
        original_utcnow = repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        repo_module.datetime = MockDatetime
        
        try:
            repo = CustomerRepository()
            silent_count = repo.count_silent_customers(test_db, tenant.id, days_threshold=30)
            
            assert silent_count == 1, "Customer with activity just past threshold should be silent"
        finally:
            repo_module.datetime = original_utcnow

    def test_archived_customer_is_excluded_from_silent_count(
        self,
        test_db,
        create_basic_tenant_and_user,
        create_precise_test_customer,
        fixed_time_point
    ):
        setup = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        tenant = setup["tenant"]
        user = setup["user"]
        
        create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Active No Activity",
            created_at=fixed_time_point - timedelta(days=60),
            status="active"
        )
        
        create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Archived No Activity",
            created_at=fixed_time_point - timedelta(days=60),
            status="archived"
        )
        
        import app.repositories.customer_repository as repo_module
        original_utcnow = repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        repo_module.datetime = MockDatetime
        
        try:
            repo = CustomerRepository()
            silent_count = repo.count_silent_customers(test_db, tenant.id, days_threshold=30)
            
            assert silent_count == 1, "Only active customers should be counted in silent_customers"
        finally:
            repo_module.datetime = original_utcnow

    def test_tenant_isolation_for_silent_customers(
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
        
        customer1_t1 = create_precise_test_customer(
            test_db,
            tenant_id=tenant1.id,
            user_id=user1.id,
            name="T1 Silent Customer",
            created_at=fixed_time_point - timedelta(days=60)
        )
        
        customer2_t1 = create_precise_test_customer(
            test_db,
            tenant_id=tenant1.id,
            user_id=user1.id,
            name="T1 Active Customer",
            created_at=fixed_time_point - timedelta(days=60)
        )
        create_precise_test_activity(
            test_db,
            tenant_id=tenant1.id,
            customer_id=customer2_t1.id,
            user_id=user1.id,
            activity_type="phone",
            content="Recent activity",
            created_at=fixed_time_point - timedelta(days=5)
        )
        
        customer1_t2 = create_precise_test_customer(
            test_db,
            tenant_id=tenant2.id,
            user_id=user2.id,
            name="T2 Silent 1",
            created_at=fixed_time_point - timedelta(days=60)
        )
        customer2_t2 = create_precise_test_customer(
            test_db,
            tenant_id=tenant2.id,
            user_id=user2.id,
            name="T2 Silent 2",
            created_at=fixed_time_point - timedelta(days=60)
        )
        
        create_precise_test_activity(
            test_db,
            tenant_id=tenant2.id,
            customer_id=customer1_t2.id,
            user_id=user2.id,
            activity_type="email",
            content="Old activity",
            created_at=fixed_time_point - timedelta(days=45)
        )
        
        import app.repositories.customer_repository as repo_module
        original_utcnow = repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        repo_module.datetime = MockDatetime
        
        try:
            repo = CustomerRepository()
            silent_t1 = repo.count_silent_customers(test_db, tenant1.id, days_threshold=30)
            silent_t2 = repo.count_silent_customers(test_db, tenant2.id, days_threshold=30)
            
            assert silent_t1 == 1, "Tenant 1 should have 1 silent customer"
            assert silent_t2 == 2, "Tenant 2 should have 2 silent customers"
        finally:
            repo_module.datetime = original_utcnow


class TestCustomerRepositoryCountByStatus:
    def test_counts_distinguish_active_and_archived(
        self,
        test_db,
        create_basic_tenant_and_user,
        create_precise_test_customer,
        fixed_time_point
    ):
        setup = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        tenant = setup["tenant"]
        user = setup["user"]
        
        for i in range(3):
            create_precise_test_customer(
                test_db,
                tenant_id=tenant.id,
                user_id=user.id,
                name=f"Active Customer {i}",
                created_at=fixed_time_point - timedelta(days=i),
                status="active"
            )
        
        for i in range(2):
            create_precise_test_customer(
                test_db,
                tenant_id=tenant.id,
                user_id=user.id,
                name=f"Archived Customer {i}",
                created_at=fixed_time_point - timedelta(days=i + 10),
                status="archived"
            )
        
        repo = CustomerRepository()
        stats = repo.count_by_status(test_db, tenant.id)
        
        assert stats["total"] == 5
        assert stats["active"] == 3
        assert stats["archived"] == 2

    def test_empty_tenant_returns_all_zeros(self, test_db, create_basic_tenant_and_user):
        setup = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        tenant = setup["tenant"]
        
        repo = CustomerRepository()
        stats = repo.count_by_status(test_db, tenant.id)
        
        assert stats["total"] == 0
        assert stats["active"] == 0
        assert stats["archived"] == 0

    def test_tenant_isolation_for_status_counts(
        self,
        test_db,
        create_basic_tenant_and_user,
        create_precise_test_customer,
        fixed_time_point
    ):
        setup1 = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        setup2 = create_basic_tenant_and_user(test_db, tenant_id=2, user_id=2)
        
        tenant1 = setup1["tenant"]
        tenant2 = setup2["tenant"]
        user1 = setup1["user"]
        user2 = setup2["user"]
        
        create_precise_test_customer(
            test_db,
            tenant_id=tenant1.id,
            user_id=user1.id,
            name="T1 Active",
            created_at=fixed_time_point,
            status="active"
        )
        create_precise_test_customer(
            test_db,
            tenant_id=tenant1.id,
            user_id=user1.id,
            name="T1 Archived",
            created_at=fixed_time_point,
            status="archived"
        )
        
        for i in range(4):
            create_precise_test_customer(
                test_db,
                tenant_id=tenant2.id,
                user_id=user2.id,
                name=f"T2 Customer {i}",
                created_at=fixed_time_point,
                status="active" if i < 3 else "archived"
            )
        
        repo = CustomerRepository()
        stats_t1 = repo.count_by_status(test_db, tenant1.id)
        stats_t2 = repo.count_by_status(test_db, tenant2.id)
        
        assert stats_t1["total"] == 2
        assert stats_t1["active"] == 1
        assert stats_t1["archived"] == 1
        
        assert stats_t2["total"] == 4
        assert stats_t2["active"] == 3
        assert stats_t2["archived"] == 1
