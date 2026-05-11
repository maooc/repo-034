# BE-001 多租户轻量 CRM API

一个基于 FastAPI + SQLAlchemy 2.x + SQLite 的多租户轻量级 CRM 后端服务。

## 技术栈

- **Python 3.x**
- **FastAPI** - Web 框架
- **SQLAlchemy 2.x** - ORM
- **SQLite** - 数据库
- **Pydantic** - 请求/响应模型
- **Alembic** - 数据库迁移
- **pytest** - 测试框架

## 项目结构

```
fastapi-schema/
├── alembic/                  # 数据库迁移
│   ├── versions/            # 迁移脚本
│   ├── env.py               # 迁移环境配置
│   └── script.py.mako       # 迁移模板
├── alembic.ini              # Alembic 配置
├── app/
│   ├── __init__.py
│   ├── config.py            # 配置管理
│   ├── database.py          # 数据库连接
│   ├── models/              # 数据模型
│   │   ├── __init__.py
│   │   └── models.py
│   ├── schemas/             # Pydantic 模型
│   │   ├── __init__.py
│   │   └── schemas.py
│   ├── repositories/        # 数据访问层
│   │   ├── __init__.py
│   │   ├── base_repository.py
│   │   ├── customer_repository.py
│   │   ├── contact_repository.py
│   │   └── activity_repository.py
│   ├── services/            # 业务逻辑层
│   │   ├── __init__.py
│   │   ├── customer_service.py
│   │   ├── contact_service.py
│   │   ├── activity_service.py
│   │   └── stats_service.py
│   └── routers/             # API 路由
│       ├── __init__.py
│       ├── customers.py
│       ├── contacts.py
│       ├── activities.py
│       └── stats.py
├── main.py                   # 应用入口
├── requirements.txt          # 依赖列表
├── tests/                    # 测试文件
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_tenant_isolation.py
│   ├── test_customer_search.py
│   ├── test_customer_archive.py
│   └── test_activity_create.py
└── README.md
```

## 核心功能

### 数据模型

1. **Tenant (租户)** - 多租户隔离的基础
2. **User (用户)** - 系统用户，归属于租户
3. **Customer (客户)** - 客户信息，支持状态管理
4. **Contact (联系人)** - 客户下的联系人
5. **Activity (跟进记录)** - 跟进记录，支持电话、邮件、会议、备注四种类型

### 租户隔离

- 使用 `X-Tenant-Id` 请求头进行租户识别
- 所有业务数据都带有 `tenant_id` 字段
- 查询时自动过滤当前租户数据

### API 接口

#### 客户管理

| 方法 | 路径 | 描述 |
|------|------|------|
| POST | /api/customers/ | 创建客户 |
| POST | /api/customers/import | 批量导入客户（支持预检查和正式导入） |
| GET | /api/customers/ | 客户列表（支持搜索、筛选、分页） |
| GET | /api/customers/{id} | 客户详情 |
| PUT | /api/customers/{id} | 更新客户 |
| POST | /api/customers/{id}/archive | 归档客户 |

#### 联系人管理

| 方法 | 路径 | 描述 |
|------|------|------|
| POST | /api/customers/{customer_id}/contacts/ | 创建联系人 |
| GET | /api/customers/{customer_id}/contacts/ | 联系人列表 |
| GET | /api/customers/{customer_id}/contacts/{id} | 联系人详情 |

#### 跟进记录管理

| 方法 | 路径 | 描述 |
|------|------|------|
| POST | /api/activities/ | 创建跟进记录 |
| GET | /api/activities/?customer_id={id} | 跟进记录列表 |
| GET | /api/activities/{id} | 跟进记录详情 |

#### 租户统计

| 方法 | 路径 | 描述 |
|------|------|------|
| GET | /api/stats/ | 获取租户概览统计数据（用于后台概览页） |

##### GET /api/stats/

**接口说明**：获取当前租户的统计数据，为后台概览页提供数据支持。

**请求头**：

| Header | 类型 | 必填 | 描述 |
|--------|------|------|------|
| X-Tenant-Id | string | 是 | 租户 ID，用于数据隔离，示例值：`"1"` |

**查询参数**：

| 参数 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| silent_days_threshold | int | 否 | 30 | 沉默客户阈值天数。超过此天数没有任何 activity 的活跃客户被视为沉默客户。最小值为 1。 |

**沉默客户计算逻辑**：
1. 仅统计 `status = active` 的客户（archived 客户不计入）
2. 客户在 `silent_days_threshold` 天内**没有**任何 activity 记录
3. 从未有过任何 activity 的客户也被视为沉默客户

**返回字段**：

| 字段 | 类型 | 描述 |
|------|------|------|
| customers | object | 客户状态统计 |
| customers.total | int | 客户总数（active + archived） |
| customers.active | int | 活跃客户数 |
| customers.archived | int | 已归档客户数 |
| new_last_7_days | int | 近 7 天新增客户数（按 created_at 计算） |
| activities_by_type | array | 按类型聚合的跟进记录数列表 |
| activities_by_type[].type | string | 跟进类型，枚举值：`phone` / `email` / `meeting` / `note` |
| activities_by_type[].count | int | 该类型的跟进记录总数 |
| silent_customers | int | 沉默客户数（仅 active 状态客户） |

**返回示例**：

```json
{
  "customers": {
    "total": 156,
    "active": 132,
    "archived": 24
  },
  "new_last_7_days": 18,
  "activities_by_type": [
    {
      "type": "phone",
      "count": 245
    },
    {
      "type": "email",
      "count": 189
    },
    {
      "type": "meeting",
      "count": 67
    },
    {
      "type": "note",
      "count": 156
    }
  ],
  "silent_customers": 42
}
```

**前端使用建议**：
- `activities_by_type` 始终返回所有 4 种类型（phone/email/meeting/note），无数据时 `count` 为 0，前端无需处理缺项
- `silent_customers` 可通过 `silent_days_threshold` 参数动态调整阈值，方便前端展示不同时间维度的沉默数据
- 所有数据严格按 `X-Tenant-Id` 隔离，无需担心跨租户数据泄露

**错误响应示例**：

```json
// 缺少 X-Tenant-Id 请求头
{
  "error": {
    "code": 400,
    "message": "X-Tenant-Id header is required"
  }
}

// invalid silent_days_threshold
{
  "error": {
    "code": 422,
    "message": "Validation error",
    "details": ["query.silent_days_threshold: Input should be greater than or equal to 1"]
  }
}
```

### 客户列表筛选

- **keyword**: 关键词搜索（名称、邮箱、电话、行业）
- **status**: 状态筛选（active/archived）
- **responsible_id**: 负责人筛选
- **page**: 页码（默认 1）
- **page_size**: 每页数量（默认 10，最大 100）

### 客户详情

客户详情接口返回：
- 客户基本信息
- 联系人数量
- 最近一次跟进时间
- 最近 5 条跟进记录摘要

### 跟进记录类型

- `phone` - 电话
- `email` - 邮件
- `meeting` - 会议
- `note` - 备注

### 统一错误响应

```json
{
  "error": {
    "code": 404,
    "message": "Customer not found"
  }
}
```

## 快速开始

### Dockerfile 启动

本项目使用 SQLite，镜像启动时会自动创建数据库表并执行 `init_data.py` 初始化基础租户和用户，不需要额外启动数据库或 Docker Compose。

```bash
docker build -t fastapi-backend-system .
docker run --rm -p 18034:8000 --name fastapi-backend-system fastapi-backend-system
```

服务启动后访问：
- API 文档: http://localhost:18034/docs
- 健康检查: http://localhost:18034/health

### 安装依赖

```bash
pip install -r requirements.txt
```

### 数据库迁移

```bash
# 初始化迁移（首次运行）
alembic upgrade head

# 创建新的迁移脚本（修改模型后）
alembic revision --autogenerate -m "description"

# 应用迁移
alembic upgrade head
```

### 启动服务

```bash
# 开发模式
python main.py

# 或使用 uvicorn
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

服务启动后访问：
- API 文档: http://localhost:18034/docs
- 健康检查: http://localhost:18034/health

### 运行测试

```bash
# 运行所有测试
pytest

# 运行测试并显示详细输出
pytest -v

# 运行特定测试文件
pytest tests/test_tenant_isolation.py

# 生成覆盖率报告
pytest --cov=app tests/
```

## API 使用示例

### 创建客户

```bash
curl -X POST http://localhost:18034/api/customers/ \
  -H "X-Tenant-Id: 1" \
  -H "X-User-Id: 1" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Acme Corporation",
    "email": "info@acme.com",
    "phone": "123-456-7890",
    "industry": "Technology"
  }'
```

### 搜索客户

```bash
# 关键词搜索
curl "http://localhost:18034/api/customers/?keyword=Acme" \
  -H "X-Tenant-Id: 1"

# 状态筛选 + 分页
curl "http://localhost:18034/api/customers/?status=active&page=1&page_size=20" \
  -H "X-Tenant-Id: 1"
```

### 客户详情

```bash
curl http://localhost:18034/api/customers/1 \
  -H "X-Tenant-Id: 1"
```

### 批量导入客户

#### 接口说明

`POST /api/customers/import` 支持通过 multipart/form-data 上传 CSV 文件进行客户批量导入，支持预检查（dry run）和正式导入两种模式。

#### 请求参数

| 参数 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| file | File | 是 | - | CSV 格式文件，UTF-8 编码 |
| dry_run | boolean | 否 | false | `true`：仅预检查不实际导入；`false`：正式导入 |
| deduplication_strategy | string | 否 | skip | 去重策略：`skip`（跳过重复）、`update`（更新重复）、`error`（重复报错） |

#### CSV 字段格式

| 列名 | 必填 | 类型 | 描述 |
|------|------|------|------|
| name | 是 | string(255) | 客户名称，不能为空，同一租户内唯一（用于去重检测） |
| email | 否 | string(255) | 邮箱地址，需符合邮箱格式，同一租户内唯一（非空时用于去重检测） |
| phone | 否 | string(50) | 电话号码，支持数字、空格、-、+、()，同一租户内唯一（非空时用于去重检测） |
| address | 否 | string | 地址 |
| industry | 否 | string(100) | 行业 |
| website | 否 | string(255) | 网站 |
| description | 否 | string | 描述 |
| responsible_id | 否 | integer | 负责人用户 ID，必须是当前租户内的有效用户 ID |

**字段校验规则**：
- `name`：必填，最大 255 字符
- `email`：可选，如提供则必须符合邮箱格式，最大 255 字符
- `phone`：可选，如提供则必须由数字、空格、-、+、() 组成，最大 50 字符
- `responsible_id`：可选，如提供则必须是整数且属于当前租户的有效用户

**去重检测规则**：
同一租户内，以下任一条件满足即视为重复：
1. `name` 相同（必填，始终参与去重）
2. `email` 相同（非空时参与去重）
3. `phone` 相同（非空时参与去重）
4. CSV 文件内部的重复数据也会被检测

#### CSV 示例文件

创建 `customers.csv` 文件：

```csv
name,email,phone,industry,responsible_id,address,website,description
Acme Corporation,info@acme.com,123-456-7890,Technology,1,123 Main St,https://acme.com,Leading tech company
Beta Industries,contact@beta.com,987-654-3210,Manufacturing,1,456 Oak Ave,,Industrial equipment supplier
Gamma Solutions,sales@gamma.net,555-1234,Consulting,,789 Pine Rd,,Business consulting services
Delta Corp,info@delta.org,,Finance,1,,,
```

#### 预检查模式（Dry Run）

仅验证数据格式和有效性，不实际写入数据库：

```bash
curl -X POST http://localhost:18034/api/customers/import \
  -H "X-Tenant-Id: 1" \
  -H "X-User-Id: 1" \
  -F "file=@customers.csv" \
  -F "dry_run=true" \
  -F "deduplication_strategy=skip"
```

#### 正式导入

```bash
curl -X POST http://localhost:18034/api/customers/import \
  -H "X-Tenant-Id: 1" \
  -H "X-User-Id: 1" \
  -F "file=@customers.csv" \
  -F "dry_run=false" \
  -F "deduplication_strategy=skip"
```

#### 去重策略说明

- **skip（默认）**：检测到重复时跳过该条记录，不报错，计入 `skipped` 计数
- **update**：检测到重复时更新已有客户的信息（基于 name、email 或 phone 匹配），计入 `updated` 计数
- **error**：检测到重复时报错，该条记录导入失败，计入 `failed` 计数

**重复匹配优先级**：
1. 先检查 `name` 是否重复
2. 如 name 不重复，再检查 `email` 是否重复（非空时）
3. 如 email 不重复，最后检查 `phone` 是否重复（非空时）

**多租户隔离**：
去重检测严格限制在当前租户内。租户 A 的 phone "123-456" 不会与租户 B 的 phone "123-456" 视为重复。

#### Multipart 请求详细说明

`POST /api/customers/import` 使用 `multipart/form-data` 格式，包含以下部分：

| 表单字段 | 类型 | 描述 |
|----------|------|------|
| file | File | CSV 文件内容，Content-Type 建议为 `text/csv` |
| dry_run | string | `"true"` 或 `"false"`，是否为预检查模式 |
| deduplication_strategy | string | `"skip"`、`"update"` 或 `"error"`，去重策略 |

**请求头要求**：
| Header | 类型 | 必填 | 描述 |
|--------|------|------|------|
| X-Tenant-Id | string | 是 | 租户 ID，用于数据隔离 |
| X-User-Id | string | 否 | 创建用户 ID，默认值为 "1" |
| Content-Type | string | 自动设置 | 使用 multipart/form-data 时由客户端自动设置 |

**完整 curl 示例（带详细参数）**：

```bash
curl -X POST http://localhost:18034/api/customers/import \
  -H "X-Tenant-Id: 1" \
  -H "X-User-Id: 1" \
  -F "file=@customers.csv;type=text/csv" \
  -F "dry_run=false" \
  -F "deduplication_strategy=skip"
```

**使用 update 策略更新已有客户**：

```bash
curl -X POST http://localhost:18034/api/customers/import \
  -H "X-Tenant-Id: 1" \
  -H "X-User-Id: 1" \
  -F "file=@update_customers.csv;type=text/csv" \
  -F "dry_run=false" \
  -F "deduplication_strategy=update"
```

**预检查模式（Dry Run）**：

```bash
curl -X POST http://localhost:18034/api/customers/import \
  -H "X-Tenant-Id: 1" \
  -H "X-User-Id: 1" \
  -F "file=@customers.csv;type=text/csv" \
  -F "dry_run=true" \
  -F "deduplication_strategy=error"
```

**使用 Python requests 示例**：

```python
import requests

url = "http://localhost:18034/api/customers/import"
headers = {
    "X-Tenant-Id": "1",
    "X-User-Id": "1"
}
files = {
    "file": ("customers.csv", open("customers.csv", "rb"), "text/csv")
}
data = {
    "dry_run": "false",
    "deduplication_strategy": "skip"
}

response = requests.post(url, headers=headers, files=files, data=data)
result = response.json()
print(f"总行数: {result['total']}")
print(f"成功: {result['success']}")
print(f"失败: {result['failed']}")
```

#### 返回结果详细说明

**成功响应（HTTP 200）**：

```json
{
  "total": 5,
  "success": 2,
  "failed": 1,
  "updated": 1,
  "skipped": 1,
  "failures": [
    {
      "row": 3,
      "field": "email",
      "error": "邮箱格式不正确",
      "value": "invalid-email"
    },
    {
      "row": 5,
      "field": "phone",
      "error": "客户已存在（名称、邮箱或电话重复）",
      "value": "123-456-7890"
    }
  ],
  "imported_customers": [
    {
      "id": 101,
      "name": "New Customer 1",
      "email": "new1@example.com",
      "phone": "555-0001",
      "address": "123 Main St",
      "industry": "Technology",
      "website": "https://example.com",
      "description": "A new customer",
      "responsible_id": 1,
      "creator_id": 1,
      "status": "active",
      "created_at": "2026-04-30T10:00:00",
      "updated_at": "2026-04-30T10:00:00"
    },
    {
      "id": 102,
      "name": "New Customer 2",
      "email": "new2@example.com",
      "phone": "555-0002",
      "address": null,
      "industry": null,
      "website": null,
      "description": null,
      "responsible_id": null,
      "creator_id": 1,
      "status": "active",
      "created_at": "2026-04-30T10:00:00",
      "updated_at": "2026-04-30T10:00:00"
    },
    {
      "id": 5,
      "name": "Existing Customer",
      "email": "updated@example.com",
      "phone": "555-1234",
      "address": "456 Oak Ave",
      "industry": "Finance",
      "website": "https://updated.com",
      "description": "Updated description",
      "responsible_id": 2,
      "creator_id": 1,
      "status": "active",
      "created_at": "2026-04-20T09:00:00",
      "updated_at": "2026-04-30T10:00:00"
    }
  ]
}
```

**返回字段完整说明**：

| 字段 | 类型 | 描述 |
|------|------|------|
| total | int | CSV 文件中的总数据行数（不包括表头行） |
| success | int | 成功导入的**新客户**数量（新建记录） |
| failed | int | 导入失败的数量（包括校验错误、去重策略为 error 时的重复） |
| updated | int | **更新**的已有客户数量（仅当 deduplication_strategy=update 时可能有值） |
| skipped | int | **跳过**的重复客户数量（仅当 deduplication_strategy=skip 时可能有值） |
| failures | array | 失败明细列表，每个失败记录包含以下字段 |
| failures[].row | int | 失败行号（从 2 开始计数，第 1 行为表头） |
| failures[].field | string | 导致失败的字段名（如 "name"、"email"、"phone"、"responsible_id"），校验失败时为 null |
| failures[].error | string | 错误描述信息 |
| failures[].value | string | 导致错误的原始值（用于定位问题） |
| imported_customers | array | 成功导入/更新的客户详情列表 |
| imported_customers[].id | int | 客户 ID |
| imported_customers[].name | string | 客户名称 |
| imported_customers[].email | string | 邮箱地址 |
| imported_customers[].phone | string | 电话号码 |
| imported_customers[].address | string | 地址 |
| imported_customers[].industry | string | 行业 |
| imported_customers[].website | string | 网站 |
| imported_customers[].description | string | 描述 |
| imported_customers[].responsible_id | int | 负责人用户 ID |
| imported_customers[].creator_id | int | 创建者用户 ID |
| imported_customers[].status | string | 客户状态（active/archived） |
| imported_customers[].created_at | string | 创建时间（ISO 格式） |
| imported_customers[].updated_at | string | 更新时间（ISO 格式） |

**注意**：
- `dry_run=true` 时，`imported_customers` 始终为空数组
- `success` + `failed` + `updated` + `skipped` 应该等于 `total`
- `imported_customers` 数组包含成功新建（计入 success）和成功更新（计入 updated）的客户

**错误响应（HTTP 400）**：

当请求格式错误时（如文件类型不正确、缺少租户头等），返回标准错误响应：

```json
{
  "error": {
    "code": 400,
    "message": "只支持 CSV 格式的文件"
  }
}
```

```json
{
  "error": {
    "code": 400,
    "message": "X-Tenant-Id header is required"
  }
}
```

### 创建跟进记录

```bash
curl -X POST http://localhost:18034/api/activities/ \
  -H "X-Tenant-Id: 1" \
  -H "X-User-Id: 1" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": 1,
    "type": "phone",
    "content": "Follow-up phone call with John Smith"
  }'
```

### 获取租户统计

```bash
# 获取统计数据（使用默认 30 天沉默阈值）
curl -H "X-Tenant-Id: 1" http://localhost:18034/api/stats/

# 使用自定义沉默阈值（7 天）
curl -H "X-Tenant-Id: 1" "http://localhost:18034/api/stats/?silent_days_threshold=7"

# 使用自定义沉默阈值（14 天）
curl -H "X-Tenant-Id: 1" "http://localhost:18034/api/stats/?silent_days_threshold=14"
```

## 架构说明

### 分层架构

1. **Routers (路由层)**: 处理 HTTP 请求，参数验证，调用 Service
2. **Services (服务层)**: 业务逻辑，数据转换，事务管理
3. **Repositories (数据访问层)**: 数据库操作，CRUD，复杂查询
4. **Models (模型层)**: SQLAlchemy ORM 模型定义
5. **Schemas (模式层)**: Pydantic 请求/响应模型

### 设计原则

- **单一职责**: 每层只负责特定功能
- **依赖倒置**: 上层依赖下层抽象
- **租户隔离**: 所有数据操作自动带上 tenant_id
- **统一错误处理**: 所有接口返回统一错误结构

## 开发指南

### 添加新功能

1. **Models**: 在 `app/models/models.py` 添加新模型
2. **Schemas**: 在 `app/schemas/schemas.py` 添加请求/响应模型
3. **Repository**: 在 `app/repositories/` 创建新的 Repository
4. **Service**: 在 `app/services/` 创建新的 Service
5. **Router**: 在 `app/routers/` 创建新的 Router
6. **测试**: 在 `tests/` 添加测试用例

### 数据库变更

```bash
# 1. 修改模型文件

# 2. 生成迁移脚本
alembic revision --autogenerate -m "Add new field"

# 3. 检查生成的脚本（可选手动修改）

# 4. 应用迁移
alembic upgrade head
```

## 注意事项

1. **租户隔离**: 所有数据库查询必须包含 tenant_id 过滤
2. **X-Tenant-Id**: 所有 API 请求必须携带 `X-Tenant-Id` 请求头
3. **SQLite**: 当前使用 SQLite，生产环境建议切换到 PostgreSQL/MySQL
4. **用户认证**: 当前使用 `X-User-Id` 请求头模拟用户，生产环境建议使用 JWT

## License

MIT
