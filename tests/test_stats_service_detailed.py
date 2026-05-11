import pytest
from datetime import datetime, timedelta
from app.services.stats_service import StatsService, DEFAULT_SILENT_DAYS
from app.models.models import ActivityType


class TestStatsServiceActivitiesByType:
    def test_returns_all_activity_types_even_if_zero(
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
        
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=customer.id,
            user_id=user.id,
            activity_type="phone",
            content="Phone call",
            created_at=fixed_time_point - timedelta(days=5)
        )
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=customer.id,
            user_id=user.id,
            activity_type="phone",
            content="Another phone call",
            created_at=fixed_time_point - timedelta(days=3)
        )
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=customer.id,
            user_id=user.id,
            activity_type="email",
            content="Email",
            created_at=fixed_time_point - timedelta(days=1)
        )
        
        import app.repositories.customer_repository as customer_repo_module
        
        original_customer_datetime = customer_repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        customer_repo_module.datetime = MockDatetime
        
        try:
            service = StatsService()
            stats = service.get_tenant_stats(test_db, tenant.id)
            
            assert len(stats.activities_by_type) == 4
            
            activity_counts = {item.type.value: item.count for item in stats.activities_by_type}
            
            assert activity_counts["phone"] == 2
            assert activity_counts["email"] == 1
            assert activity_counts["meeting"] == 0
            assert activity_counts["note"] == 0
        finally:
            customer_repo_module.datetime = original_customer_datetime

    def test_empty_tenant_returns_all_types_with_zero(
        self,
        test_db,
        create_basic_tenant_and_user,
        fixed_time_point
    ):
        setup = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        tenant = setup["tenant"]
        
        import app.repositories.customer_repository as customer_repo_module
        
        original_customer_datetime = customer_repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        customer_repo_module.datetime = MockDatetime
        
        try:
            service = StatsService()
            stats = service.get_tenant_stats(test_db, tenant.id)
            
            assert len(stats.activities_by_type) == 4
            
            activity_counts = {item.type.value: item.count for item in stats.activities_by_type}
            
            assert activity_counts["phone"] == 0
            assert activity_counts["email"] == 0
            assert activity_counts["meeting"] == 0
            assert activity_counts["note"] == 0
        finally:
            customer_repo_module.datetime = original_customer_datetime

    def test_tenant_isolation_activities_by_type(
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
        
        create_precise_test_activity(
            test_db,
            tenant_id=tenant1.id,
            customer_id=customer1.id,
            user_id=user1.id,
            activity_type="meeting",
            content="T1 Meeting",
            created_at=fixed_time_point - timedelta(days=5)
        )
        
        create_precise_test_activity(
            test_db,
            tenant_id=tenant2.id,
            customer_id=customer2.id,
            user_id=user2.id,
            activity_type="note",
            content="T2 Note",
            created_at=fixed_time_point - timedelta(days=3)
        )
        create_precise_test_activity(
            test_db,
            tenant_id=tenant2.id,
            customer_id=customer2.id,
            user_id=user2.id,
            activity_type="note",
            content="T2 Another Note",
            created_at=fixed_time_point - timedelta(days=1)
        )
        
        import app.repositories.customer_repository as customer_repo_module
        
        original_customer_datetime = customer_repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        customer_repo_module.datetime = MockDatetime
        
        try:
            service = StatsService()
            stats1 = service.get_tenant_stats(test_db, tenant1.id)
            stats2 = service.get_tenant_stats(test_db, tenant2.id)
            
            counts1 = {item.type.value: item.count for item in stats1.activities_by_type}
            counts2 = {item.type.value: item.count for item in stats2.activities_by_type}
            
            assert counts1["meeting"] == 1
            assert counts1["note"] == 0
            
            assert counts2["meeting"] == 0
            assert counts2["note"] == 2
        finally:
            customer_repo_module.datetime = original_customer_datetime


class TestStatsServiceArchivedCustomerFiltering:
    def test_archived_customers_excluded_from_silent_customers(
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
        
        active_with_recent_activity = create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Active With Activity",
            created_at=fixed_time_point - timedelta(days=60),
            status="active"
        )
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=active_with_recent_activity.id,
            user_id=user.id,
            activity_type="phone",
            content="Recent activity",
            created_at=fixed_time_point - timedelta(days=10)
        )
        
        active_no_activity = create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Active No Activity",
            created_at=fixed_time_point - timedelta(days=60),
            status="active"
        )
        
        archived_no_activity = create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Archived No Activity",
            created_at=fixed_time_point - timedelta(days=60),
            status="archived"
        )
        
        archived_with_old_activity = create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Archived With Old Activity",
            created_at=fixed_time_point - timedelta(days=60),
            status="archived"
        )
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=archived_with_old_activity.id,
            user_id=user.id,
            activity_type="email",
            content="Old activity",
            created_at=fixed_time_point - timedelta(days=45)
        )
        
        import app.repositories.customer_repository as customer_repo_module
        
        original_customer_datetime = customer_repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        customer_repo_module.datetime = MockDatetime
        
        try:
            service = StatsService()
            stats = service.get_tenant_stats(test_db, tenant.id, silent_days_threshold=30)
            
            assert stats.silent_customers == 1
            
            assert stats.customers.total == 4
            assert stats.customers.active == 2
            assert stats.customers.archived == 2
        finally:
            customer_repo_module.datetime = original_customer_datetime

    def test_archiving_customer_changes_silent_count(
        self,
        test_db,
        create_basic_tenant_and_user,
        create_precise_test_customer,
        fixed_time_point
    ):
        setup = create_basic_tenant_and_user(test_db, tenant_id=1, user_id=1)
        tenant = setup["tenant"]
        user = setup["user"]
        
        customer_to_archive = create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Customer to Archive",
            created_at=fixed_time_point - timedelta(days=60),
            status="active"
        )
        
        another_silent_customer = create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Another Silent Customer",
            created_at=fixed_time_point - timedelta(days=60),
            status="active"
        )
        
        import app.repositories.customer_repository as customer_repo_module
        
        original_customer_datetime = customer_repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        customer_repo_module.datetime = MockDatetime
        
        try:
            service = StatsService()
            
            stats_before = service.get_tenant_stats(test_db, tenant.id, silent_days_threshold=30)
            assert stats_before.silent_customers == 2
            assert stats_before.customers.active == 2
            assert stats_before.customers.archived == 0
            
            from app.repositories.customer_repository import CustomerRepository
            customer_repo = CustomerRepository()
            customer_repo.archive(test_db, customer_to_archive.id, tenant.id)
            
            stats_after = service.get_tenant_stats(test_db, tenant.id, silent_days_threshold=30)
            assert stats_after.silent_customers == 1
            assert stats_after.customers.active == 1
            assert stats_after.customers.archived == 1
        finally:
            customer_repo_module.datetime = original_customer_datetime

    def test_archived_customer_activities_still_counted_in_activities_by_type(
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
            content="Active customer phone",
            created_at=fixed_time_point - timedelta(days=5)
        )
        
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=archived_customer.id,
            user_id=user.id,
            activity_type="phone",
            content="Archived customer phone",
            created_at=fixed_time_point - timedelta(days=3)
        )
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=archived_customer.id,
            user_id=user.id,
            activity_type="email",
            content="Archived customer email",
            created_at=fixed_time_point - timedelta(days=1)
        )
        
        import app.repositories.customer_repository as customer_repo_module
        
        original_customer_datetime = customer_repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        customer_repo_module.datetime = MockDatetime
        
        try:
            service = StatsService()
            stats = service.get_tenant_stats(test_db, tenant.id)
            
            activity_counts = {item.type.value: item.count for item in stats.activities_by_type}
            
            assert activity_counts["phone"] == 2
            assert activity_counts["email"] == 1
        finally:
            customer_repo_module.datetime = original_customer_datetime


class TestStatsServiceComprehensiveScenarios:
    def test_full_stats_scenario(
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
        
        new_active = create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="New Active Customer",
            created_at=fixed_time_point - timedelta(days=3),
            status="active"
        )
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=new_active.id,
            user_id=user.id,
            activity_type="phone",
            content="Welcome call",
            created_at=fixed_time_point - timedelta(days=2)
        )
        
        old_active_silent = create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Old Active Silent",
            created_at=fixed_time_point - timedelta(days=60),
            status="active"
        )
        
        old_active_with_old_activity = create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="Old Active With Old Activity",
            created_at=fixed_time_point - timedelta(days=60),
            status="active"
        )
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=old_active_with_old_activity.id,
            user_id=user.id,
            activity_type="meeting",
            content="Old meeting",
            created_at=fixed_time_point - timedelta(days=45)
        )
        
        new_archived = create_precise_test_customer(
            test_db,
            tenant_id=tenant.id,
            user_id=user.id,
            name="New Archived Customer",
            created_at=fixed_time_point - timedelta(days=5),
            status="archived"
        )
        create_precise_test_activity(
            test_db,
            tenant_id=tenant.id,
            customer_id=new_archived.id,
            user_id=user.id,
            activity_type="email",
            content="Before archiving email",
            created_at=fixed_time_point - timedelta(days=4)
        )
        
        import app.repositories.customer_repository as customer_repo_module
        
        original_customer_datetime = customer_repo_module.datetime
        
        class MockDatetime:
            @staticmethod
            def utcnow():
                return fixed_time_point
        
        customer_repo_module.datetime = MockDatetime
        
        try:
            service = StatsService()
            stats = service.get_tenant_stats(test_db, tenant.id, silent_days_threshold=30)
            
            assert stats.customers.total == 4
            assert stats.customers.active == 3
            assert stats.customers.archived == 1
            
            assert stats.new_last_7_days == 2
            
            activity_counts = {item.type.value: item.count for item in stats.activities_by_type}
            assert activity_counts["phone"] == 1
            assert activity_counts["email"] == 1
            assert activity_counts["meeting"] == 1
            assert activity_counts["note"] == 0
            
            assert stats.silent_customers == 2
        finally:
            customer_repo_module.datetime = original_customer_datetime
