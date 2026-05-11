import csv
import re
from io import StringIO
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.models.models import Customer, CustomerStatus, User
from app.schemas.schemas import (
    CustomerCreate, CustomerUpdate, CustomerResponse,
    CustomerDetailResponse, PaginatedResponse, ActivityResponse,
    CustomerImportResult, ImportFailureDetail
)
from app.repositories.customer_repository import CustomerRepository


class CustomerService:
    def __init__(self):
        self.repository = CustomerRepository()

    def create_customer(
        self, db: Session, customer_in: CustomerCreate, tenant_id: int, user_id: int
    ) -> CustomerResponse:
        customer_data = customer_in.model_dump()
        customer_data["creator_id"] = user_id
        
        db_customer = Customer(
            name=customer_data["name"],
            phone=customer_data.get("phone"),
            email=customer_data.get("email"),
            address=customer_data.get("address"),
            industry=customer_data.get("industry"),
            website=customer_data.get("website"),
            description=customer_data.get("description"),
            responsible_id=customer_data.get("responsible_id"),
            creator_id=user_id,
            tenant_id=tenant_id,
            status=CustomerStatus.ACTIVE
        )
        
        db.add(db_customer)
        db.commit()
        db.refresh(db_customer)
        
        return CustomerResponse.model_validate(db_customer)

    def get_customer_by_id(
        self, db: Session, customer_id: int, tenant_id: int
    ) -> CustomerResponse:
        customer = self.repository.get_by_id(db, customer_id, tenant_id)
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        return CustomerResponse.model_validate(customer)

    def get_customer_detail(
        self, db: Session, customer_id: int, tenant_id: int
    ) -> CustomerDetailResponse:
        customer = self.repository.get_by_id(db, customer_id, tenant_id)
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        
        contact_count = self.repository.get_contact_count(db, customer_id, tenant_id)
        last_activity_at = self.repository.get_last_activity_time(db, customer_id, tenant_id)
        recent_activities = self.repository.get_recent_activities(db, customer_id, tenant_id, limit=5)
        
        activity_responses = [
            ActivityResponse.model_validate(activity) for activity in recent_activities
        ]
        
        return CustomerDetailResponse(
            id=customer.id,
            name=customer.name,
            phone=customer.phone,
            email=customer.email,
            address=customer.address,
            industry=customer.industry,
            website=customer.website,
            description=customer.description,
            responsible_id=customer.responsible_id,
            creator_id=customer.creator_id,
            status=customer.status,
            created_at=customer.created_at,
            updated_at=customer.updated_at,
            contact_count=contact_count,
            last_activity_at=last_activity_at,
            recent_activities=activity_responses
        )

    def search_customers(
        self,
        db: Session,
        tenant_id: int,
        keyword: Optional[str] = None,
        status: Optional[CustomerStatus] = None,
        responsible_id: Optional[int] = None,
        page: int = 1,
        page_size: int = 10,
    ) -> PaginatedResponse:
        customers, total = self.repository.search_customers(
            db=db,
            tenant_id=tenant_id,
            keyword=keyword,
            status=status,
            responsible_id=responsible_id,
            page=page,
            page_size=page_size
        )
        
        total_pages = (total + page_size - 1) // page_size
        
        customer_responses = [
            CustomerResponse.model_validate(customer) for customer in customers
        ]
        
        return PaginatedResponse(
            items=customer_responses,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )

    def update_customer(
        self, db: Session, customer_id: int, customer_in: CustomerUpdate, tenant_id: int
    ) -> CustomerResponse:
        customer = self.repository.get_by_id(db, customer_id, tenant_id)
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        
        update_data = customer_in.model_dump(exclude_unset=True)
        
        for field, value in update_data.items():
            if value is not None:
                setattr(customer, field, value)
        
        db.commit()
        db.refresh(customer)
        
        return CustomerResponse.model_validate(customer)

    def archive_customer(
        self, db: Session, customer_id: int, tenant_id: int
    ) -> CustomerResponse:
        customer = self.repository.archive(db, customer_id, tenant_id)
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        return CustomerResponse.model_validate(customer)

    def _validate_email(self, email: str) -> bool:
        if not email:
            return True
        email_pattern = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'
        return bool(re.match(email_pattern, email))

    def _validate_phone(self, phone: str) -> bool:
        if not phone:
            return True
        phone_pattern = r'^[\d\s\-\+\(\)]+$'
        return bool(re.match(phone_pattern, phone))

    def _parse_csv(self, csv_content: str) -> tuple[List[str], List[Dict[str, Any]], List[ImportFailureDetail]]:
        rows = []
        failures: List[ImportFailureDetail] = []
        csv_file = StringIO(csv_content)
        reader = csv.reader(csv_file)
        
        all_rows = list(reader)
        
        if not all_rows:
            return [], [], []
        
        headers = [h.strip() for h in all_rows[0]]
        header_count = len(headers)
        
        for idx, raw_row in enumerate(all_rows[1:], start=2):
            row_values = [v.strip() for v in raw_row]
            
            is_empty_row = all(v == "" for v in row_values)
            if is_empty_row:
                continue
            
            row_count = len(raw_row)
            
            if row_count != header_count:
                failures.append(ImportFailureDetail(
                    row=idx,
                    field=None,
                    error=f"列数不匹配：表头有 {header_count} 列，当前行有 {row_count} 列",
                    value=f"期望 {header_count} 列，实际 {row_count} 列"
                ))
                continue
            
            processed_row = {}
            for i, key in enumerate(headers):
                if key:
                    value = row_values[i] if i < len(row_values) else None
                    processed_row[key.strip().lower()] = value if value else None
            processed_row['_row_num'] = idx
            rows.append(processed_row)
        
        return headers, rows, failures

    def _get_existing_customers_by_identifiers(
        self,
        db: Session,
        tenant_id: int,
        names: List[str],
        emails: List[str],
        phones: List[str]
    ) -> Dict[str, Customer]:
        from sqlalchemy import or_
        
        existing = {}
        
        if names:
            name_customers = db.query(Customer).filter(
                Customer.tenant_id == tenant_id,
                Customer.name.in_([n for n in names if n])
            ).all()
            for customer in name_customers:
                existing[f"name:{customer.name}"] = customer
        
        if emails:
            email_customers = db.query(Customer).filter(
                Customer.tenant_id == tenant_id,
                Customer.email.in_([e for e in emails if e])
            ).all()
            for customer in email_customers:
                if customer.email:
                    existing[f"email:{customer.email}"] = customer
        
        if phones:
            phone_customers = db.query(Customer).filter(
                Customer.tenant_id == tenant_id,
                Customer.phone.in_([p for p in phones if p])
            ).all()
            for customer in phone_customers:
                if customer.phone:
                    existing[f"phone:{customer.phone}"] = customer
        
        return existing

    def _get_valid_responsible_ids(
        self,
        db: Session,
        tenant_id: int,
        responsible_ids: List[int]
    ) -> set:
        valid_ids = set()
        if responsible_ids:
            users = db.query(User).filter(
                User.tenant_id == tenant_id,
                User.id.in_(responsible_ids)
            ).all()
            valid_ids = {user.id for user in users}
        return valid_ids

    def _validate_row(
        self,
        row: Dict[str, Any],
        row_num: int,
        valid_responsible_ids: set,
        existing_customers: Dict[str, Customer],
        processed_names: set,
        processed_emails: set,
        processed_phones: set,
        deduplication_strategy: str = "skip"
    ) -> tuple[Optional[Dict[str, Any]], Optional[ImportFailureDetail], str]:
        failures: List[ImportFailureDetail] = []
        
        name = row.get('name')
        if not name:
            failures.append(ImportFailureDetail(
                row=row_num,
                field="name",
                error="客户名称不能为空",
                value=None
            ))
        elif len(name) > 255:
            failures.append(ImportFailureDetail(
                row=row_num,
                field="name",
                error="客户名称不能超过255个字符",
                value=name
            ))
        
        email = row.get('email')
        if email:
            if len(email) > 255:
                failures.append(ImportFailureDetail(
                    row=row_num,
                    field="email",
                    error="邮箱不能超过255个字符",
                    value=email
                ))
            elif not self._validate_email(email):
                failures.append(ImportFailureDetail(
                    row=row_num,
                    field="email",
                    error="邮箱格式不正确",
                    value=email
                ))
        
        phone = row.get('phone')
        if phone:
            if len(phone) > 50:
                failures.append(ImportFailureDetail(
                    row=row_num,
                    field="phone",
                    error="电话不能超过50个字符",
                    value=phone
                ))
            elif not self._validate_phone(phone):
                failures.append(ImportFailureDetail(
                    row=row_num,
                    field="phone",
                    error="电话格式不正确",
                    value=phone
                ))
        
        responsible_id = row.get('responsible_id')
        parsed_responsible_id = None
        if responsible_id:
            try:
                parsed_responsible_id = int(responsible_id)
                if parsed_responsible_id not in valid_responsible_ids:
                    failures.append(ImportFailureDetail(
                        row=row_num,
                        field="responsible_id",
                        error=f"负责人ID {parsed_responsible_id} 不存在于当前租户",
                        value=str(responsible_id)
                    ))
            except ValueError:
                failures.append(ImportFailureDetail(
                    row=row_num,
                    field="responsible_id",
                    error="负责人ID必须是整数",
                    value=str(responsible_id)
                ))
        
        if failures:
            return None, failures[0], "failed"
        
        action = "create"
        existing_customer = None
        duplicate_field = None
        duplicate_value = None
        
        if name:
            name_key = f"name:{name}"
            if name_key in existing_customers:
                existing_customer = existing_customers[name_key]
                duplicate_field = "name"
                duplicate_value = name
            elif name in processed_names:
                action = "duplicate"
                duplicate_field = "name"
                duplicate_value = name
        
        if not existing_customer and email:
            email_key = f"email:{email}"
            if email_key in existing_customers:
                existing_customer = existing_customers[email_key]
                duplicate_field = "email"
                duplicate_value = email
            elif email in processed_emails:
                action = "duplicate"
                duplicate_field = "email"
                duplicate_value = email
        
        if not existing_customer and phone:
            phone_key = f"phone:{phone}"
            if phone_key in existing_customers:
                existing_customer = existing_customers[phone_key]
                duplicate_field = "phone"
                duplicate_value = phone
            elif phone in processed_phones:
                action = "duplicate"
                duplicate_field = "phone"
                duplicate_value = phone
        
        if existing_customer:
            if deduplication_strategy == "skip":
                action = "skipped"
            elif deduplication_strategy == "update":
                action = "update"
            elif deduplication_strategy == "error":
                return None, ImportFailureDetail(
                    row=row_num,
                    field=duplicate_field,
                    error="客户已存在（名称、邮箱或电话重复）",
                    value=duplicate_value
                ), "failed"
        
        if name:
            processed_names.add(name)
        if email:
            processed_emails.add(email)
        if phone:
            processed_phones.add(phone)
        
        customer_data = {
            "name": name,
            "email": email,
            "phone": phone,
            "address": row.get('address'),
            "industry": row.get('industry'),
            "website": row.get('website'),
            "description": row.get('description'),
            "responsible_id": parsed_responsible_id,
            "_existing_customer": existing_customer,
            "_duplicate_field": duplicate_field
        }
        
        return customer_data, None, action

    def import_customers(
        self,
        db: Session,
        csv_content: str,
        tenant_id: int,
        user_id: int,
        dry_run: bool = False,
        deduplication_strategy: str = "skip"
    ) -> CustomerImportResult:
        if deduplication_strategy not in ["skip", "update", "error"]:
            deduplication_strategy = "skip"
        
        try:
            headers, rows, parse_failures = self._parse_csv(csv_content)
        except Exception as e:
            return CustomerImportResult(
                total=0,
                success=0,
                failed=1,
                updated=0,
                skipped=0,
                failures=[ImportFailureDetail(
                    row=1,
                    field=None,
                    error=f"CSV解析失败: {str(e)}",
                    value=None
                )],
                imported_customers=[]
            )
        
        if not headers or len(headers) == 0:
            return CustomerImportResult(
                total=0,
                success=0,
                failed=1,
                updated=0,
                skipped=0,
                failures=[ImportFailureDetail(
                    row=1,
                    field=None,
                    error="CSV文件缺少表头",
                    value=None
                )],
                imported_customers=[]
            )
        
        header_lower = [h.strip().lower() if h else "" for h in headers]
        if "name" not in header_lower:
            return CustomerImportResult(
                total=0,
                success=0,
                failed=1,
                updated=0,
                skipped=0,
                failures=[ImportFailureDetail(
                    row=1,
                    field="name",
                    error="CSV文件缺少必填列: name",
                    value=None
                )],
                imported_customers=[]
            )
        
        valid_row_count = len(rows)
        parse_failure_count = len(parse_failures)
        total_data_rows = valid_row_count + parse_failure_count
        
        if total_data_rows == 0:
            return CustomerImportResult(
                total=0,
                success=0,
                failed=1 if parse_failure_count > 0 else 1,
                updated=0,
                skipped=0,
                failures=parse_failures if parse_failures else [ImportFailureDetail(
                    row=1,
                    field=None,
                    error="CSV文件中没有有效数据行",
                    value=None
                )],
                imported_customers=[]
            )
        
        total_rows = total_data_rows
        
        all_names = [row.get('name') for row in rows if row.get('name')]
        all_emails = [row.get('email') for row in rows if row.get('email')]
        all_phones = [row.get('phone') for row in rows if row.get('phone')]
        all_responsible_ids = []
        for row in rows:
            rid = row.get('responsible_id')
            if rid:
                try:
                    all_responsible_ids.append(int(rid))
                except ValueError:
                    pass
        
        existing_customers = self._get_existing_customers_by_identifiers(
            db, tenant_id, all_names, all_emails, all_phones
        )
        valid_responsible_ids = self._get_valid_responsible_ids(
            db, tenant_id, all_responsible_ids
        )
        
        success_count = 0
        failed_count = parse_failure_count
        updated_count = 0
        skipped_count = 0
        failures: List[ImportFailureDetail] = parse_failures.copy()
        imported_customers: List[Customer] = []
        
        processed_names = set()
        processed_emails = set()
        processed_phones = set()
        
        for row in rows:
            row_num = row.get('_row_num', 1)
            
            customer_data, failure, action = self._validate_row(
                row=row,
                row_num=row_num,
                valid_responsible_ids=valid_responsible_ids,
                existing_customers=existing_customers,
                processed_names=processed_names,
                processed_emails=processed_emails,
                processed_phones=processed_phones,
                deduplication_strategy=deduplication_strategy
            )
            
            if action == "failed":
                failed_count += 1
                if failure:
                    failures.append(failure)
                continue
            
            if action == "skipped":
                skipped_count += 1
                continue
            
            if action == "duplicate":
                duplicate_field = customer_data.get('_duplicate_field', 'name')
                duplicate_value = customer_data.get(duplicate_field) if duplicate_field else customer_data.get('name')
                
                if deduplication_strategy == "skip":
                    skipped_count += 1
                    continue
                elif deduplication_strategy == "error":
                    failed_count += 1
                    failures.append(ImportFailureDetail(
                        row=row_num,
                        field=duplicate_field,
                        error="CSV文件内部存在重复数据",
                        value=str(duplicate_value) if duplicate_value else None
                    ))
                    continue
            
            if dry_run:
                if action == "update":
                    updated_count += 1
                else:
                    success_count += 1
                continue
            
            existing_customer = customer_data.pop('_existing_customer', None)
            
            try:
                if action == "update" and existing_customer:
                    for key, value in customer_data.items():
                        if value is not None and hasattr(existing_customer, key):
                            setattr(existing_customer, key, value)
                    db.add(existing_customer)
                    db.commit()
                    db.refresh(existing_customer)
                    imported_customers.append(existing_customer)
                    updated_count += 1
                else:
                    db_customer = Customer(
                        name=customer_data["name"],
                        phone=customer_data.get("phone"),
                        email=customer_data.get("email"),
                        address=customer_data.get("address"),
                        industry=customer_data.get("industry"),
                        website=customer_data.get("website"),
                        description=customer_data.get("description"),
                        responsible_id=customer_data.get("responsible_id"),
                        creator_id=user_id,
                        tenant_id=tenant_id,
                        status=CustomerStatus.ACTIVE
                    )
                    db.add(db_customer)
                    db.commit()
                    db.refresh(db_customer)
                    imported_customers.append(db_customer)
                    success_count += 1
            except Exception as e:
                db.rollback()
                failed_count += 1
                failures.append(ImportFailureDetail(
                    row=row_num,
                    field=None,
                    error=f"数据库操作失败: {str(e)}",
                    value=customer_data.get('name')
                ))
        
        customer_responses = [
            CustomerResponse.model_validate(c) for c in imported_customers
        ]
        
        failures.sort(key=lambda f: f.row)
        
        return CustomerImportResult(
            total=total_rows,
            success=success_count,
            failed=failed_count,
            updated=updated_count,
            skipped=skipped_count,
            failures=failures,
            imported_customers=customer_responses
        )
