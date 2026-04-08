# Tea Bot Admin Backend

基于 FastAPI 的管理后台后端服务。

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env` 并按环境修改配置：

```bash
copy .env.example .env
```

### 3. 初始化数据库

```bash
python scripts/init_db.py
```

如果只需要执行 schema 迁移：

```bash
python scripts/migrate.py
```

### 4. 启动服务

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

## 数据库迁移

- 项目已接入 Alembic 管理数据库 schema。
- 服务启动时只校验迁移是否已执行，不再自动 `create_all()`。
- 新环境初始化请先运行 `python scripts/init_db.py`。
- 后续 schema 变更应新增 Alembic revision。

## 默认账户

- 用户名：`admin`
- 密码：`admin123`

首次登录后请立即修改密码。

## API 文档

- Swagger UI: `http://localhost:8001/docs`
- ReDoc: `http://localhost:8001/redoc`
