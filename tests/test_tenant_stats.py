import pytest
from datetime import datetime, timedelta


class TestTenantStats:
    def test_get_stats_basic(self, client, setup_test_data):
        tenant1_header = {"X-Tenant-Id": "1"}

        response = client.get("/api/stats/", headers=tenant1_header)

        assert response.status_code == 200
        data = response.json()

        assert "customers" in data
        assert "new_last_7_days" in data
        assert "activities_by_type" in data
        assert "silent_customers" in data

    def test_stats_customer_counts(self, client, setup_test_data):
        tenant1_header = {"X-Tenant-Id": "1"}

        response = client.get("/api/stats/", headers=tenant1_header)

        assert response.status_code == 200
        data = response.json()

        assert data["customers"]["total"] == 2
        assert data["customers"]["active"] == 2
        assert data["customers"]["archived"] == 0

    def test_stats_activities_by_type(self, client, setup_test_data):
        tenant1_header = {"X-Tenant-Id": "1", "X-User-Id": "1"}
        customer_id = setup_test_data["customer1"].id

        client.post(
            "/api/activities/",
            json={
                "customer_id": customer_id,
                "type": "phone",
                "content": "Test phone call"
            },
            headers=tenant1_header
        )
        client.post(
            "/api/activities/",
            json={
                "customer_id": customer_id,
                "type": "email",
                "content": "Test email"
            },
            headers=tenant1_header
        )
        client.post(
            "/api/activities/",
            json={
                "customer_id": customer_id,
                "type": "email",
                "content": "Another email"
            },
            headers=tenant1_header
        )

        response = client.get("/api/stats/", headers=tenant1_header)
        data = response.json()

        activity_types = {item["type"]: item["count"] for item in data["activities_by_type"]}

        assert "phone" in activity_types
        assert "email" in activity_types
        assert "meeting" in activity_types
        assert "note" in activity_types
        assert activity_types["phone"] >= 1
        assert activity_types["email"] == 2

    def test_stats_tenant_isolation(self, client, setup_test_data):
        tenant1_header = {"X-Tenant-Id": "1"}
        tenant2_header = {"X-Tenant-Id": "2"}

        response1 = client.get("/api/stats/", headers=tenant1_header)
        response2 = client.get("/api/stats/", headers=tenant2_header)

        assert response1.status_code == 200
        assert response2.status_code == 200

        data1 = response1.json()
        data2 = response2.json()

        assert data1["customers"]["total"] == 2
        assert data2["customers"]["total"] == 1

    def test_stats_with_archived_customer(self, client, setup_test_data):
        tenant1_header = {"X-Tenant-Id": "1"}
        customer_id = setup_test_data["customer1"].id

        client.post(f"/api/customers/{customer_id}/archive", headers=tenant1_header)

        response = client.get("/api/stats/", headers=tenant1_header)
        data = response.json()

        assert data["customers"]["total"] == 2
        assert data["customers"]["active"] == 1
        assert data["customers"]["archived"] == 1

    def test_missing_tenant_header_returns_error(self, client):
        response = client.get("/api/stats/")

        assert response.status_code == 400
        assert response.json()["error"]["message"] == "X-Tenant-Id header is required"

    def test_invalid_tenant_header_returns_error(self, client):
        headers = {"X-Tenant-Id": "invalid"}
        response = client.get("/api/stats/", headers=headers)

        assert response.status_code == 400
        assert response.json()["error"]["message"] == "X-Tenant-Id must be an integer"

    def test_silent_customers_with_custom_threshold(self, client, setup_test_data):
        tenant1_header = {"X-Tenant-Id": "1"}

        response = client.get(
            "/api/stats/?silent_days_threshold=7",
            headers=tenant1_header
        )

        assert response.status_code == 200
        data = response.json()
        assert "silent_customers" in data

    def test_silent_days_threshold_affects_silent_customer_count(self, client, test_db):
        from datetime import datetime, timedelta
        from app.models.models import Tenant, User, Customer, Activity, CustomerStatus, ActivityType

        tenant = Tenant(id=100, name="Test Tenant")
        user = User(id=100, tenant_id=100, name="Test User", email="test@example.com")
        test_db.add_all([tenant, user])
        test_db.commit()

        customer_with_recent_activity = Customer(
            id=100,
            tenant_id=100,
            name="Recent Activity Customer",
            status=CustomerStatus.ACTIVE,
            creator_id=100
        )
        customer_with_old_activity = Customer(
            id=101,
            tenant_id=100,
            name="Old Activity Customer",
            status=CustomerStatus.ACTIVE,
            creator_id=100
        )
        customer_no_activity = Customer(
            id=102,
            tenant_id=100,
            name="No Activity Customer",
            status=CustomerStatus.ACTIVE,
            creator_id=100
        )
        test_db.add_all([customer_with_recent_activity, customer_with_old_activity, customer_no_activity])
        test_db.commit()

        now = datetime.utcnow()
        recent_activity = Activity(
            id=100,
            tenant_id=100,
            customer_id=100,
            user_id=100,
            type=ActivityType.PHONE,
            content="Recent call",
            created_at=now - timedelta(days=3)
        )
        old_activity = Activity(
            id=101,
            tenant_id=100,
            customer_id=101,
            user_id=100,
            type=ActivityType.EMAIL,
            content="Old email",
            created_at=now - timedelta(days=15)
        )
        test_db.add_all([recent_activity, old_activity])
        test_db.commit()

        headers = {"X-Tenant-Id": "100"}

        response_5_days = client.get(
            "/api/stats/?silent_days_threshold=5",
            headers=headers
        )
        data_5_days = response_5_days.json()

        response_20_days = client.get(
            "/api/stats/?silent_days_threshold=20",
            headers=headers
        )
        data_20_days = response_20_days.json()

        assert data_5_days["silent_customers"] == 2
        assert data_20_days["silent_customers"] == 1
        assert data_5_days["silent_customers"] > data_20_days["silent_customers"]

    def test_invalid_silent_days_threshold(self, client, setup_test_data):
        tenant1_header = {"X-Tenant-Id": "1"}

        response = client.get(
            "/api/stats/?silent_days_threshold=0",
            headers=tenant1_header
        )

        assert response.status_code == 422

    def test_empty_tenant_stats(self, client, test_db):
        from app.models.models import Tenant, User

        empty_tenant = Tenant(id=99, name="Empty Tenant")
        empty_user = User(id=99, tenant_id=99, name="Empty User", email="empty@example.com")
        test_db.add_all([empty_tenant, empty_user])
        test_db.commit()

        headers = {"X-Tenant-Id": "99"}
        response = client.get("/api/stats/", headers=headers)

        assert response.status_code == 200
        data = response.json()

        assert data["customers"]["total"] == 0
        assert data["customers"]["active"] == 0
        assert data["customers"]["archived"] == 0
        assert data["new_last_7_days"] == 0
        assert data["silent_customers"] == 0

        activity_counts = {item["type"]: item["count"] for item in data["activities_by_type"]}
        assert activity_counts["phone"] == 0
        assert activity_counts["email"] == 0
        assert activity_counts["meeting"] == 0
        assert activity_counts["note"] == 0
