# A股实时行情监控系统

面向适老化场景的 A 股全市场实时行情监控与筛选工具：先服务父亲个人使用，远期可演进为 SaaS / 量化工具。

- 需求文档：[docs/PRD.md](docs/PRD.md)
- 架构文档：[docs/AD.md](docs/AD.md)

## 技术栈

| 层 | 选型 |
|----|------|
| 前端 | Vue 3 + Vant 4 + Pinia + Vite（适老化设计） |
| 后端 | Python 3.11+ / FastAPI（异步） |
| 存储 | SQLAlchemy 2.0 异步 + SQLite(WAL) → 未来 PostgreSQL |
| 迁移 | Alembic |
| 数据源 | AKShare / Ashare（可插拔，未来 Wind/TickDB） |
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
| 12 | WebSocket 前端 + 任务管理界面 | ⬜ 待开始 |
| 13 | 集成测试、部署与验收 | ⬜ |

## 架构约束（严格遵守）

- 依赖方向：`api/v1 → services → core/contracts ← 具体实现`，严禁反向或平级依赖。
- 配置：敏感配置仅 `.env`，非敏感配置 `config.yaml`，统一经 `app/config.py` 读取。
- API：统一 `/api/v1/` 前缀，破坏性变更开新版本。
