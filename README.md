# A股实时行情监控系统

面向个人投资者的 A 股全市场实时行情监控与筛选工具：移动端优先、大字号高对比度设计，架构按可演进为 SaaS / 量化工具预留扩展点。

- 需求文档：[docs/PRD.md](docs/PRD.md)
- 架构文档：[docs/AD.md](docs/AD.md)

## 技术栈

| 层 | 选型 |
|----|------|
| 前端 | Vue 3 + Vant 4 + Pinia + Vite（大字号、高对比度设计） |
| 后端 | Python 3.11+ / FastAPI（异步） |
| 存储 | SQLAlchemy 2.0 异步 + SQLite(WAL) → 未来 PostgreSQL |
| 迁移 | Alembic |
| 数据源 | AKShare / Ashare / 腾讯（可插拔，未来 Wind/TickDB） |
| 调度 | APScheduler（抽象为 TaskManager，未来 Celery/Airflow） |
| 部署 | Nginx + uvicorn + Supervisor/systemd（未来 Docker Compose） |

## 目录结构

```
├── backend/          # FastAPI 后端（六大抽象层模块化）
│   ├── app/
│   │   ├── core/contracts/   # ★ 六大抽象接口（Protocol）
│   │   ├── providers/        # ① 数据源实现
│   │   ├── indicators/       # ② 指标引擎
│   │   ├── filters/          # ③ 筛选规则引擎
│   │   ├── tasks/            # ④ 调度实现
│   │   ├── repositories/     # ⑤ 持久化实现
│   │   ├── notifiers/        # ⑥ 通知器
│   │   ├── services/         # 业务层（只依赖抽象接口）
│   │   ├── api/v1/           # 版本化 API
│   │   └── db/               # ORM 基类 / 会话 / 模型
│   ├── alembic/              # 数据库迁移
│   ├── config.yaml           # 非敏感配置
│   ├── .env.example          # 敏感配置模板
│   └── tests/                # pytest 测试
├── frontend/         # Vue3 前端
├── deploy/           # Nginx / Supervisor 等部署配置
└── docs/             # PRD / AD 文档
```

## 快速开始（后端）

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env            # 首次：按需修改敏感配置
.venv/bin/alembic upgrade head  # 初始化数据库
.venv/bin/uvicorn app.main:app --reload
# 访问 http://127.0.0.1:8000/docs
```

## 快速开始（前端）

```bash
cd frontend
npm install
npm run dev
# 访问 http://127.0.0.1:5173（/api、/ws 已代理到后端 8000）
```

## 测试

```bash
cd backend
.venv/bin/python -m pytest tests/ -q
```

## 开发阶段进度

| 阶段 | 内容 | 状态 |
|------|------|------|
| 0 | 项目初始化与基础设施 | ✅ 完成 |
| 1 | 六大抽象层接口定义 | ✅ 完成 |
| 2 | 数据源抽象层实现（AKShare/Ashare） | ✅ 完成 |
| 3 | 指标计算引擎（RSI） | ✅ 完成 |
| 4 | 筛选规则引擎 | ✅ 完成 |
| 5 | 持久化层实现 | ✅ 完成 |
| 6 | 队列与调度器实现 | ✅ 完成 |
| 7 | 通知器 + WebSocket | ✅ 完成 |
| 8 | Service 业务层实现 | ✅ 完成 |
| 9 | 后台更新任务 | ✅ 完成 |
| 10 | API 路由层实现 | ✅ 完成 |
| 11 | 前端核心功能开发 | ✅ 完成 |
| 12 | WebSocket 前端 + 任务管理界面 | ✅ 完成 |
| 13 | 集成测试、部署与验收 | ✅ 完成 |

## 生产部署（一键）

```bash
# 1. 上传项目到服务器（排除本地依赖）
rsync -av --exclude node_modules --exclude .venv --exclude .env --exclude backend/app.db ./ root@<服务器IP>:/opt/stock/

# 2. 执行一键部署（依赖 python3/node/npm/nginx；自动：venv→依赖→.env→迁移→前端构建→systemd→Nginx→健康自检）
cd /opt/stock && bash deploy/deploy.sh

# 3. 修改敏感配置并加固
#    - /opt/stock/backend/.env 中的 ADMIN_PASSWORD（脚本已生成随机 APP_SECRET）
#    - /etc/nginx/conf.d/stock.conf 的 server_name 与 HTTPS 证书（可选）
```

部署产物：

| 文件 | 用途 |
|------|------|
| `deploy/deploy.sh` | 一键部署脚本（含健康自检） |
| `deploy/stock-market.service` | systemd 托管后端（首选） |
| `deploy/supervisor.conf` | Supervisor 托管（备选） |
| `deploy/nginx.conf` | 静态资源 / + REST 反代 /api/ + WS 代理 /ws/ + TLS 模板 |

## 验收标准核对（AC-1~AC-9）

| 编号 | 验收标准 | 落实位置 |
|------|----------|----------|
| AC-1 | 首屏 <3s；全市场列表；交易时段 3~5s 自动刷新延迟 <2s | `services/updater.py` + `/api/v1/quotes` + 前端 WS 增量合并 |
| AC-2 | 6 个预设一键可用；自定义 ≥3 条件 + AND/OR 组合并持久化 | `filters/presets.py`（7 个）+ `filters/engine.py` + `/api/v1/filters/custom` |
| AC-3 | 定时任务到点执行 + 应用内提醒；暂停/恢复/历史正常 | `services/alert_service.py` + APScheduler + WS `alert_result` |
| AC-4 | 三档字号全局生效并记忆；无障碍交互规范 | `/api/v1/settings` + 前端 styles |
| AC-5 | 仅改配置（`DATA_PROVIDER=ashare`）切换数据源，业务零改动 | `providers/factory.py`（`test_integration.py::test_ac5_switch_provider_by_config`） |
| AC-6 | 新增指标只需新增类并注册 | `indicators/registry.py` |
| AC-7 | 预设与自定义同一执行逻辑 | `filters/engine.py::filter_batch` |
| AC-8 | 调度/存储/通知走接口；替换实现不改业务 | `core/contracts/`（TaskManager/Repository/Notifier） |
| AC-9 | 敏感配置仅存 `.env`/config.yaml，无硬编码 | `app/config.py` + `.gitignore` |

## 架构约束（严格遵守）

- 依赖方向：`api/v1 → services → core/contracts ← 具体实现`，严禁反向或平级依赖。
- 配置：敏感配置仅 `.env`，非敏感配置 `config.yaml`，统一经 `app/config.py` 读取。
- API：统一 `/api/v1/` 前缀，破坏性变更开新版本。
