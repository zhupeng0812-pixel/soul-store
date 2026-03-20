# SoulStore Core

API server for SoulStore - AI Soul management platform.

## 本地运行

1. 启动 PostgreSQL（项目根目录）：
   ```bash
   docker-compose up -d
   ```
2. 安装依赖并执行迁移（在 soulstore-core 目录）：
   ```bash
   uv run alembic upgrade head
   uv run python -m seeds.seed
   ```
3. 启动 API：
   ```bash
   uv run uvicorn app.main:app --reload
   ```

默认超级管理员：`admin` / `admin123`。接口文档：http://127.0.0.1:8000/docs

如果需要让 `soul-desktop` 内嵌 ONLYOFFICE 在线编辑远程 `doc/docx/xls/xlsx/csv`，还需要在根目录 `.env` 中补齐：

```bash
SOULSTORE_ONLYOFFICE_DOCS_BASE_URL=https://services.ciqtek.com/office
SOULSTORE_ONLYOFFICE_DOCS_JWT_SECRET=<onlyoffice-jwt-secret>
SOULSTORE_SERVER_PUBLIC_BASE_URL=https://<your-core-public-host>
```

缺少 `SOULSTORE_ONLYOFFICE_DOCS_BASE_URL` 时，桌面端会显示“ONLYOFFICE Docs 未配置”并自动回退到桌面版打开。

## 运行测试

测试会覆盖全部 API 端点，需在**已迁移且已执行 seed** 的环境下运行：

```bash
# 确保数据库已启动并完成迁移与 seed（见上方「本地运行」1～2 步）
uv run pytest tests/ -v
```

可选：只运行部分用例或输出更短回溯：

```bash
uv run pytest tests/test_api.py -v --tb=short
uv run pytest tests/test_api.py -k "auth" -v
```

## API 概览

- `POST /api/v1/auth/login` — 登录
- `POST /api/v1/auth/refresh` — 刷新 token
- `GET /api/v1/auth/me` — 当前用户信息
- `POST/GET/PATCH/DELETE /api/v1/souls` — 灵魂 CRUD
- `GET /api/v1/souls/{id}/versions` — 版本列表
- `POST/GET/PATCH/DELETE /api/v1/templates` — 模板 CRUD
- `GET /api/v1/templates/builtin` — 内置模板列表
