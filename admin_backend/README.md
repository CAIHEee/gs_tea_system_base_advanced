# 茶叶知识问答系统 - 管理后台

基于 FastAPI 的管理后台后端服务。

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env` 并修改配置：

```bash
copy .env.example .env
```

### 3. 初始化数据库

```bash
python scripts/init_db.py
```

### 4. 启动服务

**Windows:**
```bash
start.bat
```

**或手动启动:**
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

## 默认账户

- 用户名: `admin`
- 密码: `admin123`
- ⚠️ 请登录后立即修改密码

## API文档

启动服务后访问：
- Swagger UI: http://localhost:8001/docs
- ReDoc: http://localhost:8001/redoc

## 项目结构

```
admin_backend/
├── app/
│   ├── api/           # API路由
│   ├── models/        # 数据库模型
│   ├── schemas/       # Pydantic模型
│   ├── services/      # 业务逻辑
│   ├── utils/         # 工具函数
│   ├── config.py      # 配置
│   ├── database.py    # 数据库连接
│   └── main.py        # 主入口
├── scripts/           # 脚本
├── docs/              # 文档
└── tests/             # 测试
```

## 权限说明

| 角色 | 权限 |
|------|------|
| admin | 所有权限 |
| operator | 只读权限（日志查看、监控查看） |
