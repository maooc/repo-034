from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, UploadFile, File, Form
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.schemas import (
    CustomerCreate, CustomerUpdate, CustomerResponse,
    CustomerDetailResponse, PaginatedResponse, CustomerImportResult
)
from app.services.customer_service import CustomerService
from app.models.models import CustomerStatus

router = APIRouter()
customer_service = CustomerService()


def get_tenant_id(x_tenant_id: Optional[str] = Header(None)) -> int:
    if x_tenant_id is None:
        raise HTTPException(status_code=400, detail="X-Tenant-Id header is required")
    try:
        return int(x_tenant_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="X-Tenant-Id must be an integer")


def get_user_id(x_user_id: Optional[str] = Header("1")) -> int:
    try:
        return int(x_user_id)
    except ValueError:
        return 1


@router.post("/", response_model=CustomerResponse, status_code=201)
def create_customer(
    customer: CustomerCreate,
    db: Session = Depends(get_db),
    tenant_id: int = Depends(get_tenant_id),
    user_id: int = Depends(get_user_id),
):
    return customer_service.create_customer(db, customer, tenant_id, user_id)


@router.get("/", response_model=PaginatedResponse)
def list_customers(
    keyword: Optional[str] = Query(None, description="Search keyword for name, email, phone, industry"),
    status: Optional[CustomerStatus] = Query(None, description="Filter by customer status"),
    responsible_id: Optional[int] = Query(None, description="Filter by responsible user ID"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(10, ge=1, le=100, description="Items per page"),
    db: Session = Depends(get_db),
    tenant_id: int = Depends(get_tenant_id),
):
    return customer_service.search_customers(
        db=db,
        tenant_id=tenant_id,
        keyword=keyword,
        status=status,
        responsible_id=responsible_id,
        page=page,
        page_size=page_size
    )


@router.get("/{customer_id}", response_model=CustomerDetailResponse)
def get_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    tenant_id: int = Depends(get_tenant_id),
):
    return customer_service.get_customer_detail(db, customer_id, tenant_id)


@router.put("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: int,
    customer: CustomerUpdate,
    db: Session = Depends(get_db),
    tenant_id: int = Depends(get_tenant_id),
):
    return customer_service.update_customer(db, customer_id, customer, tenant_id)


@router.post("/{customer_id}/archive", response_model=CustomerResponse)
def archive_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    tenant_id: int = Depends(get_tenant_id),
):
    return customer_service.archive_customer(db, customer_id, tenant_id)


@router.post("/import", response_model=CustomerImportResult, status_code=200)
async def import_customers(
    file: UploadFile = File(..., description="CSV 文件，包含客户数据"),
    dry_run: bool = Form(False, description="预检查模式，仅验证数据不实际导入"),
    deduplication_strategy: str = Form(
        "skip", 
        description="去重策略：skip（跳过重复）、update（更新重复）、error（重复报错）"
    ),
    db: Session = Depends(get_db),
    tenant_id: int = Depends(get_tenant_id),
    user_id: int = Depends(get_user_id),
):
    if not file.filename or not file.filename.lower().endswith('.csv'):
        raise HTTPException(
            status_code=400,
            detail="只支持 CSV 格式的文件"
        )
    
    try:
        content = await file.read()
        csv_content = content.decode('utf-8')
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="文件编码必须是 UTF-8"
        )
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"文件读取失败: {str(e)}"
        )
    
    if deduplication_strategy not in ["skip", "update", "error"]:
        deduplication_strategy = "skip"
    
    result = customer_service.import_customers(
        db=db,
        csv_content=csv_content,
        tenant_id=tenant_id,
        user_id=user_id,
        dry_run=dry_run,
        deduplication_strategy=deduplication_strategy
    )
    
    return result
