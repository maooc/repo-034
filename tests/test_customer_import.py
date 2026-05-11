import pytest
from io import BytesIO


class TestCustomerImport:
    def _create_csv_content(self, rows: list) -> bytes:
        header = ",".join(rows[0].keys())
        lines = [header]
        for row in rows:
            line = ",".join(
                f'"{v}"' if v and ("," in v or '"' in v) else str(v) if v else ""
                for v in row.values()
            )
            lines.append(line)
        return "\n".join(lines).encode("utf-8")

    def test_dry_run_valid_customers(self, client, setup_test_data):
        csv_rows = [
            {
                "name": "New Customer 1",
                "email": "new1@example.com",
                "phone": "555-1111",
                "industry": "Technology",
                "responsible_id": "1"
            },
            {
                "name": "New Customer 2",
                "email": "new2@example.com",
                "phone": "555-2222",
                "industry": "Finance",
                "responsible_id": ""
            }
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "true", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 2
        assert data["success"] == 2
        assert data["failed"] == 0
        assert data["skipped"] == 0
        assert data["updated"] == 0
        assert len(data["failures"]) == 0
        assert len(data["imported_customers"]) == 0

        response_check = client.get(
            "/api/customers/",
            headers={"X-Tenant-Id": "1"}
        )
        assert response_check.status_code == 200
        check_data = response_check.json()
        customer_names = [c["name"] for c in check_data["items"]]
        assert "New Customer 1" not in customer_names
        assert "New Customer 2" not in customer_names

    def test_actual_import_valid_customers(self, client, setup_test_data):
        csv_rows = [
            {
                "name": "Imported Customer A",
                "email": "imported_a@example.com",
                "phone": "555-0001",
                "industry": "Healthcare",
                "responsible_id": "1"
            },
            {
                "name": "Imported Customer B",
                "email": "imported_b@example.com",
                "phone": "555-0002",
                "industry": "Education",
                "responsible_id": ""
            }
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 2
        assert data["success"] == 2
        assert data["failed"] == 0
        assert len(data["imported_customers"]) == 2

        response_check = client.get(
            "/api/customers/",
            headers={"X-Tenant-Id": "1"}
        )
        assert response_check.status_code == 200
        check_data = response_check.json()
        customer_names = [c["name"] for c in check_data["items"]]
        assert "Imported Customer A" in customer_names
        assert "Imported Customer B" in customer_names

    def test_import_duplicate_skip_strategy(self, client, setup_test_data):
        csv_rows = [
            {
                "name": "Acme Corporation",
                "email": "different@example.com",
                "phone": "555-9999",
                "industry": "Different",
                "responsible_id": "1"
            },
            {
                "name": "Brand New Customer",
                "email": "info@acme.com",
                "phone": "555-8888",
                "industry": "Tech",
                "responsible_id": "1"
            },
            {
                "name": "Totally New",
                "email": "totally@example.com",
                "phone": "",
                "industry": "",
                "responsible_id": ""
            }
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 3
        assert data["success"] == 1
        assert data["skipped"] == 2
        assert data["failed"] == 0

    def test_import_duplicate_update_strategy(self, client, setup_test_data):
        original_customer = setup_test_data["customer1"]
        original_email = original_customer.email
        original_phone = original_customer.phone
        
        csv_rows = [
            {
                "name": "Acme Corporation",
                "email": "updated_email@example.com",
                "phone": "111-222-3333",
                "industry": "Updated Industry",
                "responsible_id": "1"
            }
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "update"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 1
        assert data["success"] == 0
        assert data["updated"] == 1
        assert data["failed"] == 0
        assert len(data["imported_customers"]) == 1

        response_check = client.get(
            f"/api/customers/{original_customer.id}",
            headers={"X-Tenant-Id": "1"}
        )
        assert response_check.status_code == 200
        check_data = response_check.json()
        assert check_data["email"] == "updated_email@example.com"
        assert check_data["phone"] == "111-222-3333"
        assert check_data["industry"] == "Updated Industry"

    def test_import_duplicate_error_strategy(self, client, setup_test_data):
        csv_rows = [
            {
                "name": "Acme Corporation",
                "email": "test@example.com",
                "phone": "555-9999",
                "industry": "Test",
                "responsible_id": "1"
            },
            {
                "name": "Valid New Customer",
                "email": "valid@example.com",
                "phone": "555-8888",
                "industry": "Valid",
                "responsible_id": "1"
            }
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "error"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 2
        assert data["success"] == 1
        assert data["failed"] == 1
        assert len(data["failures"]) == 1
        assert data["failures"][0]["field"] in ["name", "email"]
        assert "已存在" in data["failures"][0]["error"] or "duplicate" in data["failures"][0]["error"].lower()

    def test_import_invalid_responsible_id(self, client, setup_test_data):
        csv_rows = [
            {
                "name": "Customer with Invalid Responsible",
                "email": "invalid_resp@example.com",
                "phone": "555-1111",
                "industry": "Test",
                "responsible_id": "999"
            },
            {
                "name": "Customer with Non-Integer Responsible",
                "email": "non_int@example.com",
                "phone": "555-2222",
                "industry": "Test",
                "responsible_id": "abc"
            },
            {
                "name": "Valid Customer No Responsible",
                "email": "no_resp@example.com",
                "phone": "555-3333",
                "industry": "Test",
                "responsible_id": ""
            }
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 3
        assert data["success"] == 1
        assert data["failed"] == 2
        assert len(data["failures"]) == 2

        failures_by_field = {f["field"]: f for f in data["failures"]}
        assert "responsible_id" in failures_by_field

    def test_import_tenant_isolation(self, client, setup_test_data):
        csv_rows = [
            {
                "name": "Tenant 1 Exclusive",
                "email": "tenant1@example.com",
                "phone": "555-1001",
                "industry": "T1",
                "responsible_id": ""
            }
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        assert response.json()["success"] == 1

        response_t2 = client.get(
            "/api/customers/",
            headers={"X-Tenant-Id": "2"}
        )
        assert response_t2.status_code == 200
        t2_data = response_t2.json()
        t2_names = [c["name"] for c in t2_data["items"]]
        assert "Tenant 1 Exclusive" not in t2_names

    def test_import_partial_failure(self, client, setup_test_data):
        csv_rows = [
            {
                "name": "Valid Customer 1",
                "email": "valid1@example.com",
                "phone": "111-1111",
                "industry": "Valid",
                "responsible_id": "1"
            },
            {
                "name": "",
                "email": "missing_name@example.com",
                "phone": "222-2222",
                "industry": "Invalid",
                "responsible_id": "1"
            },
            {
                "name": "Invalid Email",
                "email": "not-an-email",
                "phone": "333-3333",
                "industry": "Invalid",
                "responsible_id": "1"
            },
            {
                "name": "Valid Customer 2",
                "email": "valid2@example.com",
                "phone": "444-4444",
                "industry": "Valid",
                "responsible_id": "1"
            }
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 4
        assert data["success"] == 2
        assert data["failed"] == 2
        assert len(data["failures"]) == 2
        assert len(data["imported_customers"]) == 2

        imported_names = [c["name"] for c in data["imported_customers"]]
        assert "Valid Customer 1" in imported_names
        assert "Valid Customer 2" in imported_names

    def test_import_csv_internal_duplicates(self, client, setup_test_data):
        csv_rows = [
            {
                "name": "Duplicate Name",
                "email": "dup1@example.com",
                "phone": "111-1111",
                "industry": "Test",
                "responsible_id": ""
            },
            {
                "name": "Duplicate Name",
                "email": "dup2@example.com",
                "phone": "222-2222",
                "industry": "Test",
                "responsible_id": ""
            },
            {
                "name": "Unique Name",
                "email": "dup1@example.com",
                "phone": "333-3333",
                "industry": "Test",
                "responsible_id": ""
            }
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 3
        assert data["success"] == 1
        assert data["skipped"] == 2

    def test_import_invalid_file_type(self, client, setup_test_data):
        file_content = b"This is not a CSV file\nIt's just plain text"
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.txt", BytesIO(file_content), "text/plain")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 400
        error_data = response.json()
        assert "CSV" in error_data["error"]["message"]

    def test_import_missing_tenant_header(self, client):
        csv_rows = [
            {"name": "Test", "email": "test@example.com", "phone": "", "industry": "", "responsible_id": ""}
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"}
        )
        
        assert response.status_code == 400
        assert "X-Tenant-Id" in response.json()["error"]["message"]

    def test_import_empty_csv(self, client, setup_test_data):
        csv_content = b"name,email,phone,industry,responsible_id\n"
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 0
        assert len(data["failures"]) >= 0

    def test_import_phone_duplicate_db_skip_strategy(self, client, setup_test_data):
        existing_phone = setup_test_data["customer1"].phone
        
        csv_rows = [
            {
                "name": "New Customer With Same Phone",
                "email": "new_phone_test@example.com",
                "phone": existing_phone,
                "industry": "Test",
                "responsible_id": "1"
            },
            {
                "name": "Completely New Customer",
                "email": "completely_new@example.com",
                "phone": "999-888-7777",
                "industry": "New",
                "responsible_id": "1"
            }
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 2
        assert data["success"] == 1
        assert data["skipped"] == 1
        assert data["failed"] == 0

    def test_import_phone_duplicate_db_update_strategy(self, client, setup_test_data):
        original_customer = setup_test_data["customer1"]
        existing_phone = original_customer.phone
        
        csv_rows = [
            {
                "name": "Different Name But Same Phone",
                "email": "updated_phone_email@example.com",
                "phone": existing_phone,
                "industry": "Updated Industry",
                "responsible_id": "1"
            }
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "update"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 1
        assert data["success"] == 0
        assert data["updated"] == 1
        assert data["failed"] == 0
        assert len(data["imported_customers"]) == 1

        response_check = client.get(
            f"/api/customers/{original_customer.id}",
            headers={"X-Tenant-Id": "1"}
        )
        assert response_check.status_code == 200
        check_data = response_check.json()
        assert check_data["email"] == "updated_phone_email@example.com"
        assert check_data["industry"] == "Updated Industry"

    def test_import_phone_duplicate_db_error_strategy(self, client, setup_test_data):
        existing_phone = setup_test_data["customer1"].phone
        
        csv_rows = [
            {
                "name": "New Customer",
                "email": "phone_dup_error@example.com",
                "phone": existing_phone,
                "industry": "Test",
                "responsible_id": "1"
            },
            {
                "name": "Valid Customer",
                "email": "valid_after_phone_dup@example.com",
                "phone": "111-222-3333",
                "industry": "Valid",
                "responsible_id": "1"
            }
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "error"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 2
        assert data["success"] == 1
        assert data["failed"] == 1
        assert len(data["failures"]) == 1
        assert data["failures"][0]["field"] == "phone"
        assert "已存在" in data["failures"][0]["error"]

    def test_import_csv_internal_phone_duplicates(self, client, setup_test_data):
        csv_rows = [
            {
                "name": "Customer A",
                "email": "customer_a@example.com",
                "phone": "555-9999",
                "industry": "Test",
                "responsible_id": ""
            },
            {
                "name": "Customer B",
                "email": "customer_b@example.com",
                "phone": "555-9999",
                "industry": "Test",
                "responsible_id": ""
            },
            {
                "name": "Customer C",
                "email": "customer_c@example.com",
                "phone": "555-8888",
                "industry": "Test",
                "responsible_id": ""
            }
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 3
        assert data["success"] == 2
        assert data["skipped"] == 1
        assert data["failed"] == 0

    def test_import_csv_internal_phone_duplicates_error_strategy(self, client, setup_test_data):
        csv_rows = [
            {
                "name": "Customer X",
                "email": "customer_x@example.com",
                "phone": "555-1111",
                "industry": "Test",
                "responsible_id": ""
            },
            {
                "name": "Customer Y",
                "email": "customer_y@example.com",
                "phone": "555-1111",
                "industry": "Test",
                "responsible_id": ""
            }
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "error"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 2
        assert data["success"] == 1
        assert data["failed"] == 1
        assert len(data["failures"]) == 1
        assert data["failures"][0]["field"] == "phone"

    def test_import_phone_duplicate_tenant_isolation(self, client, setup_test_data):
        tenant1_phone = setup_test_data["customer1"].phone
        
        csv_rows = [
            {
                "name": "Tenant 2 Customer",
                "email": "tenant2_test@example.com",
                "phone": tenant1_phone,
                "industry": "Test",
                "responsible_id": ""
            }
        ]
        csv_content = self._create_csv_content(csv_rows)
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "2", "X-User-Id": "2"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 1
        assert data["success"] == 1
        assert data["skipped"] == 0
        assert data["failed"] == 0


class TestInvalidCSVContent:
    def test_import_csv_missing_headers(self, client, setup_test_data):
        csv_content = b"Customer 1,email1@example.com,123-456-7890,Technology,1\nCustomer 2,email2@example.com,987-654-3210,Finance,1\n"
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 0
        assert data["success"] == 0
        assert data["failed"] == 1
        assert data["updated"] == 0
        assert data["skipped"] == 0
        assert len(data["failures"]) == 1
        assert data["failures"][0]["row"] == 1
        assert "缺少必填列" in data["failures"][0]["error"] or "缺少表头" in data["failures"][0]["error"]

    def test_import_csv_missing_required_column_name(self, client, setup_test_data):
        csv_content = b"email,phone,industry,responsible_id\nemail1@example.com,123-456-7890,Technology,1\nemail2@example.com,987-654-3210,Finance,1\n"
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 0
        assert data["success"] == 0
        assert data["failed"] == 1
        assert data["updated"] == 0
        assert data["skipped"] == 0
        assert len(data["failures"]) == 1
        assert data["failures"][0]["row"] == 1
        assert data["failures"][0]["field"] == "name"
        assert "缺少必填列" in data["failures"][0]["error"]
        assert "name" in data["failures"][0]["error"]

    def test_import_csv_column_name_case_insensitive(self, client, setup_test_data):
        csv_content = b"NAME,Email,Phone,Industry,responsible_id\nCustomer Case Test,case_test@example.com,555-9999,Test,1\n"
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 1
        assert data["success"] == 1
        assert data["failed"] == 0
        assert len(data["imported_customers"]) == 1
        assert data["imported_customers"][0]["name"] == "Customer Case Test"

    def test_import_csv_empty_rows_only(self, client, setup_test_data):
        csv_content = b"name,email,phone,industry,responsible_id\n\n\n\n"
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 0
        assert data["failed"] == 1
        assert len(data["failures"]) == 1
        assert "没有有效数据行" in data["failures"][0]["error"]

    def test_import_csv_only_headers_no_data(self, client, setup_test_data):
        csv_content = b"name,email,phone,industry,responsible_id\n"
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 0
        assert data["success"] == 0
        assert data["failed"] == 1
        assert data["updated"] == 0
        assert data["skipped"] == 0
        assert len(data["failures"]) == 1
        assert "有效数据行" in data["failures"][0]["error"] or data["failures"][0]["error"] == "CSV文件中没有有效数据行"

    def test_import_csv_empty_content(self, client, setup_test_data):
        csv_content = b""
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 0
        assert data["failed"] == 1
        assert len(data["failures"]) == 1

    def test_import_csv_malformed_quoted_value(self, client, setup_test_data):
        csv_content = b'name,email,phone\n"Valid Name",valid@example.com,555-1234\n'
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 1
        assert data["success"] == 1
        assert len(data["imported_customers"]) == 1
        assert data["imported_customers"][0]["name"] == "Valid Name"

    def test_import_csv_extra_columns(self, client, setup_test_data):
        csv_content = b"name,email,phone,extra_column1,extra_column2,industry\n" \
                      b"Extra Columns Test,extra@example.com,555-7777,extra1,extra2,TestIndustry\n"
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 1
        assert data["success"] == 1
        assert data["failed"] == 0
        assert len(data["imported_customers"]) == 1
        assert data["imported_customers"][0]["name"] == "Extra Columns Test"
        assert data["imported_customers"][0]["industry"] == "TestIndustry"

    def test_import_csv_mixed_valid_and_missing_name(self, client, setup_test_data):
        csv_content = b"name,email,phone,industry\n" \
                      b",email_without_name@example.com,555-0001,Test1\n" \
                      b"Valid Name,valid_email@example.com,555-0002,Test2\n" \
                      b",another_missing@example.com,555-0003,Test3\n"
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 3
        assert data["success"] == 1
        assert data["failed"] == 2
        assert len(data["failures"]) == 2
        
        for failure in data["failures"]:
            assert failure["field"] == "name"
            assert "不能为空" in failure["error"]

    def test_import_csv_failure_summary_stability(self, client, setup_test_data):
        csv_content = b"name,email,phone,industry,responsible_id\n" \
                      b"Test Name 1,invalid-email,555-1001,Test,999\n" \
                      b"Test Name 2,valid@example.com,555-1002,Test,1\n" \
                      b",no-name@example.com,555-1003,Test,1\n"
        
        response1 = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "true", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        response2 = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "true", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        data1 = response1.json()
        data2 = response2.json()
        
        assert data1["total"] == data2["total"]
        assert data1["success"] == data2["success"]
        assert data1["failed"] == data2["failed"]
        assert len(data1["failures"]) == len(data2["failures"])
        
        for f1, f2 in zip(data1["failures"], data2["failures"]):
            assert f1["row"] == f2["row"]
            assert f1["field"] == f2["field"]
            assert f1["error"] == f2["error"]

    def test_import_csv_structural_errors_have_consistent_failed_count(self, client, setup_test_data):
        test_cases = [
            (b"", "空内容"),
            (b"name,email,phone\n", "只有表头"),
            (b"email,phone\nemail@example.com,123-456\n", "缺少name列"),
            (b"Customer 1,email1@example.com,123-456\nCustomer 2,email2@example.com,789-012\n", "缺少表头"),
        ]
        
        for csv_content, description in test_cases:
            response = client.post(
                "/api/customers/import",
                files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
                data={"dry_run": "false", "deduplication_strategy": "skip"},
                headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
            )
            
            data = response.json()
            
            assert data["total"] == 0, f"场景 [{description}] 应该 total=0"
            assert data["success"] == 0, f"场景 [{description}] 应该 success=0"
            assert data["failed"] == 1, f"场景 [{description}] 应该 failed=1，实际是 failed={data['failed']}"
            assert data["updated"] == 0, f"场景 [{description}] 应该 updated=0"
            assert data["skipped"] == 0, f"场景 [{description}] 应该 skipped=0"
            assert len(data["failures"]) == 1, f"场景 [{description}] 应该 failures 长度为 1"
            assert data["failures"][0]["row"] == 1, f"场景 [{description}] 错误应该在第 1 行"
            assert len(data["imported_customers"]) == 0, f"场景 [{description}] 应该 imported_customers 为空"


class TestCSVColumnMismatch:
    def test_import_csv_row_fewer_columns_than_header(self, client, setup_test_data):
        csv_content = b"name,email,phone,industry,responsible_id\n" \
                      b"Valid Customer,valid@example.com,555-1111,Technology,1\n" \
                      b"Missing Columns,missing@example.com\n" \
                      b"Another Valid,another@example.com,555-2222,Finance,1\n"
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 3
        assert data["success"] == 2
        assert data["failed"] == 1
        assert data["updated"] == 0
        assert data["skipped"] == 0
        assert len(data["failures"]) == 1
        assert data["failures"][0]["row"] == 3
        assert "列数不匹配" in data["failures"][0]["error"]
        assert "表头有 5 列" in data["failures"][0]["error"]
        assert "当前行有 2 列" in data["failures"][0]["error"]
        assert len(data["imported_customers"]) == 2

    def test_import_csv_row_more_columns_than_header(self, client, setup_test_data):
        csv_content = b"name,email,phone\n" \
                      b"Valid One,valid1@example.com,555-1111\n" \
                      b"Too Many Columns,too_many@example.com,555-2222,ExtraCol1,ExtraCol2\n" \
                      b"Valid Two,valid2@example.com,555-3333\n"
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 3
        assert data["success"] == 2
        assert data["failed"] == 1
        assert len(data["failures"]) == 1
        assert data["failures"][0]["row"] == 3
        assert "列数不匹配" in data["failures"][0]["error"]
        assert "表头有 3 列" in data["failures"][0]["error"]
        assert "当前行有 5 列" in data["failures"][0]["error"]
        assert len(data["imported_customers"]) == 2

    def test_import_csv_mixed_column_mismatches(self, client, setup_test_data):
        csv_content = b"name,email,phone,industry\n" \
                      b"Row1 Valid,row1@example.com,555-0001,Tech\n" \
                      b"Row2 Too Few,row2@example.com\n" \
                      b"Row3 Valid,row3@example.com,555-0003,Finance\n" \
                      b"Row4 Too Many,row4@example.com,555-0004,Health,Extra1,Extra2\n" \
                      b"Row5 Valid,row5@example.com,555-0005,Education\n"
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "false", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 5
        assert data["success"] == 3
        assert data["failed"] == 2
        assert len(data["failures"]) == 2
        assert data["failures"][0]["row"] == 3
        assert data["failures"][1]["row"] == 5
        assert len(data["imported_customers"]) == 3

    def test_import_csv_column_mismatch_dry_run(self, client, setup_test_data):
        csv_content = b"name,email,phone\n" \
                      b"Valid Customer,valid@example.com,555-1234\n" \
                      b"Bad Row,bad@example.com\n"
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "true", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 2
        assert data["success"] == 1
        assert data["failed"] == 1
        assert len(data["failures"]) == 1
        assert data["failures"][0]["row"] == 3
        assert "列数不匹配" in data["failures"][0]["error"]
        assert len(data["imported_customers"]) == 0

    def test_import_csv_column_mismatch_and_field_errors(self, client, setup_test_data):
        csv_content = b"name,email,phone,responsible_id\n" \
                      b",empty_name@example.com,555-0001,1\n" \
                      b"Too Few Columns,too_few@example.com\n" \
                      b"Invalid Email,bad-email,555-0003,1\n" \
                      b"Too Many Columns,too_many@example.com,555-0004,1,ExtraCol\n"
        
        response = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "true", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total"] == 4
        assert data["success"] == 0
        assert data["failed"] == 4
        assert len(data["failures"]) == 4
        
        assert data["failures"][0]["row"] == 2
        assert data["failures"][0]["field"] == "name"
        assert "不能为空" in data["failures"][0]["error"]
        
        assert data["failures"][1]["row"] == 3
        assert "列数不匹配" in data["failures"][1]["error"]
        
        assert data["failures"][2]["row"] == 4
        assert data["failures"][2]["field"] == "email"
        assert "格式不正确" in data["failures"][2]["error"]
        
        assert data["failures"][3]["row"] == 5
        assert "列数不匹配" in data["failures"][3]["error"]

    def test_import_csv_column_mismatch_stability(self, client, setup_test_data):
        csv_content = b"name,email,phone\n" \
                      b"Valid,valid@example.com,555-1111\n" \
                      b"Too Few,too_few@example.com\n" \
                      b"Too Many,too_many@example.com,555-2222,Extra\n"
        
        response1 = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "true", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        response2 = client.post(
            "/api/customers/import",
            files={"file": ("test.csv", BytesIO(csv_content), "text/csv")},
            data={"dry_run": "true", "deduplication_strategy": "skip"},
            headers={"X-Tenant-Id": "1", "X-User-Id": "1"}
        )
        
        data1 = response1.json()
        data2 = response2.json()
        
        assert data1["total"] == data2["total"]
        assert data1["success"] == data2["success"]
        assert data1["failed"] == data2["failed"]
        assert len(data1["failures"]) == len(data2["failures"])
        
        for f1, f2 in zip(data1["failures"], data2["failures"]):
            assert f1["row"] == f2["row"]
            assert f1["field"] == f2["field"]
            assert f1["error"] == f2["error"]
            assert f1["value"] == f2["value"]
