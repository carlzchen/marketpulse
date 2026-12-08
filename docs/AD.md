# 系统架构设计文档（AD）——A股实时行情监控系统 v2.0

## 1. 设计原则
- **高内聚低耦合**：六个能力域（数据源/指标/筛选/调度/存储/通知）各持一个抽象接口（Protocol），业务层只依赖抽象。
- **依赖倒置**：`services/` 不 import 任何具体实现类，只依赖 `core/contracts/`。
- **演进式架构**：先"单进程内模块边界正确"，再按需拆进程/服务；不做超前设计（详见 §7 演进路径）。
- **配置即代码**：连接串、Key、开关全部走环境变量 + `config.yaml`。

## 2. 总体架构分层图（ASCII）

```
┌──────────────────────────────────────────────────────────────────────────┐
│ 展示层 Presentation                                                       │
│   Vue3 SPA（无障碍主题：大字号/高对比度/大按钮）                            │
│   行情页 │ 筛选页 │ 提醒页 │ 设置页   ←→  WebSocket 增量推送(3~5s)          │
└──────────────────────────────────┬───────────────────────────────────────┘
                                   │ HTTPS/WSS
┌──────────────────────────────────▼───────────────────────────────────────┐
│ 接入层 Nginx（静态资源/TLS/反向代理 /api/v1/*、/ws/* / 限流）              │
└──────────────────────────────────┬───────────────────────────────────────┘
┌──────────────────────────────────▼───────────────────────────────────────┐
│ 业务层 Services（只依赖抽象接口）                                          │
│   MarketService │ FilterService │ AlertService │ SettingsService          │
│   DailyUpdater(盘后) │ Pipeline消费者 │ WSHub(广播)                       │
└──────┬───────────┬───────────┬───────────┬───────────┬───────────────────┘
       │           │           │           │           │
┌──────▼─────┐ ┌───▼──────┐ ┌──▼──────┐ ┌──▼───────┐ ┌─▼───────────────┐
│①数据源抽象 │ │②指标引擎  │ │③筛选规则 │ │④调度抽象 │ │⑥通知抽象        │
│ DataProvider│ │ Indicator│ │FilterEngine│ │TaskManager│ │Notifier       │
│ (Protocol) │ │ (Protocol)│ │(Protocol)│ │(Protocol) │ │(Protocol)      │
│ ┌────────┐ │ │ ┌──────┐ │ │          │ │ ┌───────┐ │ │ ┌────────────┐ │
│ │AKShare │ │ │ │RSI增量│ │ │          │ │ │APSched│ │ │ │WS(现)      │ │
│ │Provider│ │ │ │MACD(Pro)│ │ │          │ │ │uler   │ │ │ │邮件/短信/   │ │
│ │(现)    │ │ │ └──────┘ │ │          │ │ │(现)   │ │ │ │飞书(未来)   │ │
│ │Wind/   │ │ │          │ │          │ │ │Celery │ │ │ └────────────┘ │
│ │TickDB  │ │ │          │ │          │ │ │(未来) │ │ │               │ │
│ │(未来)  │ │ │          │ │          │ │ └───────┘ │ │               │ │
│ └────────┘ │ └──────────┘ │          │ │           │ │               │ │
│            │              │          │ └───────────┘ │               │ │
│            │              │          │               │               │ │
│            └──⑤持久化抽象 Repository（SQLAlchemy ORM，SQLite→PG）────┘ │
└──────────────────────────────────────┬───────────────────────────────────┘
                                       │
┌──────────────────────────────────────▼───────────────────────────────────┐
│ 基础设施层                                                               │
│  队列：asyncio.Queue(现) → Redis Streams(未来)                            │
│  存储：SQLite/WAL(现) → PostgreSQL/TimescaleDB(未来)                     │
│  数据源：AKShare/Ashare(现) → Wind/TickDB(未来)                          │
│  进程：Supervisor/systemd │ Nginx │ (未来) Docker Compose → K8s          │
└──────────────────────────────────────────────────────────────────────────┘
```

> 关键点：业务层位于"抽象接口层"之上，替换任何具体实现（数据源、指标、队列、存储、通知）时，业务层文件零改动。

## 3. 六大抽象层接口定义（Python Protocol）

### 3.1 ① 数据源抽象层 `core/contracts/provider.py`
```python
from typing import Protocol, runtime_checkable, TypedDict, Optional

class Quote(TypedDict):            # 统一行情 DTO（各数据源适配后输出此结构）
    code: str; name: str
    price: float; change_pct: float; change_amt: float   # 最新价/涨跌幅/涨跌额
    turnover: float; vol_ratio: float                    # 换手率/量比
    volume: int; amount: float; amplitude: float         # 成交量/成交额/振幅
    open: float; high: float; low: float; prev_close: float
    updated_at: str

class KlineBar(TypedDict):         # 统一 K 线 DTO
    code: str; date: str           # 'YYYY-MM-DD'
    open: float; high: float; low: float; close: float; volume: int

@runtime_checkable
class DataProvider(Protocol):
    name: str                      # 用于日志/监控，如 "akshare"

    def fetch_realtime_quotes(self) -> list[Quote]: ...
    def fetch_history_kline(self, code: str, period: str = "daily",
                            days: int = 15) -> list[KlineBar]: ...
    def health_check(self) -> bool: ...
```
- 实现：`providers/akshare_provider.py`、`providers/ashare_provider.py`；未来 `providers/wind_provider.py`。
- **切换即配置**：`DATA_PROVIDER=wind` 时 `providers/factory.py` 返回对应实例，业务层零改动。
- **缓存策略（防限流）**：Provider 内嵌双缓存——实时快照 TTL=3~5s（内存）、历史 K 线 TTL=24h（SQLite）；连续失败指数退避（1s→30s），失败期间服务端继续供上一次有效快照并标记 `stale`。

### 3.2 ② 指标计算引擎 `core/contracts/indicator.py`
```python
class Indicator(Protocol):         # 策略模式：每个指标一个独立类
    name: str                      # "rsi" / "macd" / "kdj"

    def calculate(self, bars: list[KlineBar],
                  params: Optional[dict] = None) -> dict: ...
        # 全量计算，返回 {"value": 68.5, "seed": {...}} 等

    def update_incremental(self, state: dict, bar: KlineBar) -> dict:
        """增量更新：传入上一状态(seed)与最新bar，返回新状态+指标值，
        避免每次收到tick都全量重算（O(1) vs O(n)）"""
        ...
```
- RSI(14)（Wilder 平滑）：`diff[i]=close[i]-close[i-1]`；初始 `AvgGain/AvgLoss=前14期均值`；`RS=AvgGain/AvgLoss`（AvgLoss=0 时 RSI=100）；`RSI=100-100/(1+RS)`。增量递推：`AvgGain=(AvgGain*13+newGain)/14`。
- 盘中实时值 = 最近 13 个历史日收盘 + 当前最新价套用递推；收盘后由盘后任务固化种子。
- 注册表 `indicators/registry.py`：`REGISTRY = {"rsi": RsiIndicator, "macd": MacdIndicator}`，新增指标只需加类 + 注册。

### 3.3 ③ 筛选规则引擎 `core/contracts/filter.py`
```python
from typing import Callable, Optional

class Condition(TypedDict):        # 单条件：{"field":"turnover","op":">","val":3}
    field: str                     # turnover | vol_ratio | rsi | price | ...
    op: str                        # '>'|'>='|'<'|'<='|'=='|'between'|'in'
    val: float | tuple            # between 时为 (min, max)

class RuleGroup(TypedDict):        # 组：组内 AND；多个组之间 OR
    and_: list[Condition]
    or_: list[Condition]           # 支持嵌套(Pro)

class FilterEngine(Protocol):      # 解释器模式
    def evaluate(self, quote: Quote, groups: list[RuleGroup]) -> bool: ...
    def filter_batch(self, quotes: list[Quote],
                     groups: list[RuleGroup]) -> list[Quote]: ...
    def register_field(self, name: str,
                       getter: Callable[[Quote], Optional[float]]) -> None: ...
```
- 字段注册表 `filters/fields.py` 统一维护"字段名 → 取值函数 + 单位/精度"，白名单校验防注入。
- 预设方案（如"早盘放量异动"= 换手率>3 且 量比>3）与自定义方案**走同一引擎**，逻辑唯一。

### 3.4 ④ 调度抽象层 `core/contracts/scheduler.py`
```python
from typing import Callable

class TaskManager(Protocol):
    def schedule(self, task_id: str, cron_expr: str,
                 callback: Callable[[], None]) -> None: ...
    def unschedule(self, task_id: str) -> None: ...
    def run_now(self, task_id: str) -> None: ...
    def pending_jobs(self) -> list[str]: ...
```
- 实现：`tasks/apscheduler_impl.py`（当前，作业存 SQLite `SQLAlchemyJobStore`，崩溃/重启自动恢复，`misfire_grace_time=300` 补执行）。
- 未来：`tasks/celery_impl.py`（Celery Beat 分布式）或接入 Airflow，业务层不变。
- 交易日判断：周一~五 + 节假日表（`ak.tool_trade_date_hist_sina()` 盘后缓存到库）。

### 3.5 ⑤ 持久化抽象层 `core/contracts/repository.py`
```python
from typing import Generic, TypeVar, Optional
T = TypeVar("T")

class BaseRepository(Protocol, Generic[T]):        # 泛型基础仓储
    def get(self, id: int) -> Optional[T]: ...
    def list_all(self) -> list[T]: ...
    def save(self, entity: T) -> T: ...
    def delete(self, id: int) -> None: ...

class FilterRepository(BaseRepository): ...        # filters 表
class AlertRepository(BaseRepository): ...         # alerts 表
class AlertResultRepository(BaseRepository): ...   # alert_results 表
class DailyBarRepository(BaseRepository): ...      # stock_daily（时序）
```
- 实现全部基于 SQLAlchemy 2.0 ORM；业务层只操作实体，不写 SQL 方言，保证 SQLite→PostgreSQL 无缝切换。

### 3.6 ⑥ 通知抽象层 `core/contracts/notifier.py`
```python
class NotificationMessage(TypedDict):
    title: str; body: str; level: str      # info | warning
    payload: dict                          # 如筛选结果 {alert_id, top: [...]}

class Notifier(Protocol):
    def send(self, user_id: str, message: NotificationMessage) -> bool: ...
    def health_check(self) -> bool: ...
```
- 当前：`notifiers/ws_notifier.py`（应用内横幅）。
- 未来可插拔：`email_notifier.py`、`sms_notifier.py`（阿里/腾讯云）、`dingtalk_notifier.py`、`wechat_notifier.py`（微信服务号模板消息）。
- `notifiers/factory.py` 按配置组合多个通道（如 app+email）。

### 3.7 装配方式（依赖注入）
- 简单工厂 + FastAPI `Depends` 注入（当前，零依赖）。
- Pro 可选引入 `dependency-injector` 容器统一装配，不改变契约。

## 4. 数据流时序设计（含队列/批量处理机制）

### 4.1 为什么需要队列
A 股每 3~5s 产生一轮全市场脉冲（5000+ 条）。若让"数据源拉取 → 指标计算 → 缓存 → 推送"同步串行，任一环节变慢都会阻塞主线程。因此引入**管道（Pipeline）+ 队列**：采集与消费解耦，未来只需把队列实现从"内存队列"换成"Redis Streams"，即可支持多消费者/多服务。

```python
# queue/pipeline.py
class Pipeline(Protocol):                      # 队列抽象（未来可替换实现）
    async def publish(self, quotes: list[Quote]) -> None: ...
    async def consume(self) -> AsyncIterator[list[Quote]]: ...
# MVP: InMemoryPipeline(asyncio.Queue)   Pro: RedisStreamPipeline / KafkaPipeline
```

### 4.2 交易时段主链路（每 3~5s，T+0）
```
① 采集 ticker（仅交易时段 9:30-11:30/13:00-15:00 触发）
② Provider.fetch_realtime_quotes()  →  适配器规范化为 Quote[]
③ Pipeline.publish(quotes)          →  asyncio.Queue（Pro: Redis Streams）
④ 消费者出队 → 去重/校验 → 更新 MarketCache（内存 dict；Pro: Redis Hash）
⑤ IndicatorEngine.update_incremental() 增量更新每只股票 RSI（O(1)）
⑥ 与上一轮快照 diff：得到变更行集合（通常几十~几百条，>500 则退化全量）
⑦ WSHub.broadcast(diff) → 前端按 code 增量更新虚拟列表 + "刷新于"时间
```

### 4.3 定时提醒链路（如 09:35，T+1）
```
① TaskManager 到点触发 AlertService.run(alert_id)
② 交易日校验 → FilterEngine.filter_batch(最新缓存快照, 方案groups)
③ 结果写入 alert_results（match_count + 前10条）
④ Notifier.send(user_id, {title, body, payload})
⑤ 前端收到 WS 推送 → 顶部大横幅"9:35 早盘放量异动：共23只"→ 点击进结果页
```

### 4.4 盘后日线链路（15:30 异步，T+2）
```
① TaskManager 触发 DailyUpdater
② Provider.fetch_history_kline(code) 线程池(20~30并发)+限速，失败断点重试
③ IndicatorEngine.calculate() 计算 RSI 种子（AvgGain/AvgLoss）
④ DailyBarRepository.save() → SQLite（Pro: TimescaleDB hypertable）
⑤ 全部完成后标记"日线数据日期"，供次日盘中增量计算使用
```

### 4.5 一致性说明
- 队列消费为**串行单消费者**（MVP），保证写入缓存有序；未来拆多消费者时按 `code` hash 分区消费，保证单股顺序一致。
- 缓存更新 + diff 计算在同一协程内完成，无并发写竞争。

## 5. 数据库 ER 图与迁移策略

### 5.1 ER 图（ASCII）
```
┌──────────────┐        ┌─────────────────┐        ┌──────────────────┐
│    users     │1    1..n│     filters     │1    1..n│     alerts       │
│──────────────│────────│─────────────────│────────│──────────────────│
│ id PK        │<───────│ id PK           │<───────│ id PK            │
│ username UNIQ│        │ user_id FK      │        │ user_id FK       │
│ password_hash│        │ name            │        │ filter_id FK     │
│ created_at   │        │ groups_json     │        │ time('09:35')    │
└──────────────┘        │ created_at      │        │ weekdays         │
         │1             └─────────────────┘        │ notify_app/email │
         │                                         │ enabled          │
         └────────── 1..n ┌───────────┐            └────────┬─────────┘
                          │ settings  │                     │1     1..n
                          │───────────│                     ▼
                          │ user_id FK│          ┌──────────────────────┐
                          │ font_size │          │   alert_results      │
                          │ refresh_sec│         │──────────────────────│
                          └───────────┘         │ id PK                │
                                                 │ alert_id FK          │
┌───────────────────────────────┐                │ executed_at          │
│      stock_daily（时序表）      │                │ match_count          │
│───────────────────────────────│                │ top_codes_json       │
│ code PK ←分区键1               │                └──────────────────────┘
│ time PK ←分区键2（预留!）       │
│ open/high/low/close/volume    │
│ avg_gain/avg_loss/rsi         │
└───────────────────────────────┘
```

### 5.2 SQLAlchemy 模型要点
```python
# db/models.py（节选）
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String, Integer, Float, Boolean, JSON, DateTime, func

class Base(DeclarativeBase): pass                 # 统一 BaseModel

class TimestampMixin:                             # 所有表统一审计字段
    created_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(DateTime, onupdate=func.now())

class DailyBar(Base, TimestampMixin):
    __tablename__ = "stock_daily"
    code: Mapped[str] = mapped_column(String(6), primary_key=True)   # 分区键1
    time: Mapped[DateTime] = mapped_column(DateTime, primary_key=True)  # 分区键2(预留)
    open_: Mapped[float]; high: Mapped[float]; low: Mapped[float]
    close: Mapped[float]; volume: Mapped[int]
    avg_gain: Mapped[float | None]; avg_loss: Mapped[float | None]
    rsi: Mapped[float | None]

class Filter(Base, TimestampMixin):
    __tablename__ = "filters"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int]; name: Mapped[str]
    groups_json: Mapped[dict] = mapped_column(JSON)   # SQLite存TEXT/PG存JSONB
```

### 5.3 SQLite → PostgreSQL 平滑迁移策略
1. **从第一天就用 Alembic**（即使库是 SQLite），迁移历史与方言解耦：`alembic init` → 写初始迁移 → `alembic upgrade head`。
2. **类型兼容约定**：日期统一 `DateTime`（存本地时间，避免 SQLite/PG 时区差异）；JSON 用 `sqlalchemy.JSON`（两端自动兼容）；主键统一 `Integer` 自增，不依赖方言特性（如 `AUTOINCREMENT` 与 `SERIAL` 差异由 ORM 屏蔽）。
3. **迁移步骤（停机窗口约 10 分钟）**：
   1. 修改 `DATABASE_URL=postgresql+psycopg://user:pass@host:5432/stock`；
   2. `alembic upgrade head` 在 PG 建表；
   3. 用 `pgloader`（或一次性脚本）迁移存量业务数据（filters/alerts 等）；
   4. 重启应用，业务代码零改动。
4. **TimescaleDB 预留**：`stock_daily` 已含 `code + time` 复合主键；未来转时序库时在 PG 上执行 `create_hypertable('stock_daily','time')` 按时间分区，查询层继续用 `time BETWEEN ... AND code = ...`，SQL 不变。

## 6. 模块物理结构（项目文件夹树）

```
stock-market/
├── backend/
│   ├── app/
│   │   ├── main.py                 # 应用入口：注册路由/WS/调度器/Pipeline
│   │   ├── config.py               # pydantic-settings：env + config.yaml
│   │   ├── core/contracts/         # ★ 六大抽象接口（只放 Protocol）
│   │   │   ├── provider.py         #   ① 数据源
│   │   │   ├── indicator.py        #   ② 指标
│   │   │   ├── filter.py           #   ③ 筛选规则
│   │   │   ├── scheduler.py        #   ④ 调度
│   │   │   ├── repository.py       #   ⑤ 持久化
│   │   │   └── notifier.py         #   ⑥ 通知
│   │   ├── providers/              # ① 实现（可插拔）
│   │   │   ├── akshare_provider.py
│   │   │   ├── ashare_provider.py
│   │   │   ├── cache.py            #    防限流缓存策略
│   │   │   └── factory.py
│   │   ├── indicators/             # ② 实现
│   │   │   ├── rsi.py              #    增量 RSI(Wilder)
│   │   │   ├── macd.py             #    Pro
│   │   │   └── registry.py
│   │   ├── filters/                # ③ 实现
│   │   │   ├── engine.py           #    解释器执行
│   │   │   ├── fields.py           #    字段白名单注册表
│   │   │   └── presets.py          #    内置预设方案
│   │   ├── tasks/                  # ④ 实现
│   │   │   ├── manager.py          #    TaskManager 门面
│   │   │   ├── apscheduler_impl.py
│   │   │   └── jobs.py             #    具体任务(定时筛股/盘后日线)
│   │   ├── repositories/           # ⑤ 实现（SQLAlchemy）
│   │   │   ├── base.py
│   │   │   ├── filter_repo.py / alert_repo.py / daily_bar_repo.py
│   │   ├── notifiers/              # ⑥ 实现
│   │   │   ├── ws_notifier.py
│   │   │   ├── email_notifier.py   #    Pro
│   │   │   └── factory.py
│   │   ├── queue/                  # 队列抽象与实现
│   │   │   ├── pipeline.py         #    Protocol
│   │   │   └── memory_queue.py     #    MVP：asyncio.Queue
│   │   ├── services/               # 业务层（只 import core/contracts）
│   │   │   ├── market_service.py / filter_service.py
│   │   │   ├── alert_service.py / indicator_service.py
│   │   │   └── daily_updater.py
│   │   ├── api/v1/                 # 版本化路由
│   │   │   ├── market.py / filters.py / alerts.py
│   │   │   ├── settings.py / auth.py / health.py
│   │   ├── ws.py                   # WebSocket 连接管理 + 广播
│   │   └── db/ (session.py, models.py)
│   ├── config.yaml                 # 非敏感配置
│   ├── .env.example                # 敏感配置模板（.env 不入库）
│   ├── alembic/                    # 迁移（SQLite 时代即启用）
│   └── tests/
├── frontend/                       # Vue3 + Vant
│   └── src/ (api/ store/ views/ components/ styles/)
└── deploy/ (nginx.conf, supervisor.conf, 备份脚本)
```

依赖方向（严格单向）：
```
api/v1 → services → core/contracts ← providers|indicators|filters|tasks|repositories|notifiers
                ↓                        ↑
                └────── 具体实现按配置装配 ┘
```

## 7. 部署与演进路径

### 7.1 Phase 0：MVP 单机（现在，1C2G 即可）
```
[iPhone Safari]
     │ HTTPS/WSS
[Nginx 80/443 + Let's Encrypt]
     │ /api/v1/*、/ws/*
[uvicorn 单进程(supervisor 托管) ]──▶ SQLite(WAL) + asyncio.Queue(内存)
```
- 部署：`deploy/supervisor.conf`（或 systemd）；`env` 注入 `.env`；数据源 `DATA_PROVIDER=akshare`。
- 特点：零中间件、零容器，成本最低；模块边界已在单进程内就绪，为拆分留好切口。

### 7.2 Phase 1：SaaS 单机增强（用户量到百级）
- 引入 **PostgreSQL**（Alembic 一键迁移，见 §5.3）+ **Redis**（缓存/队列/WS pub-sub）。
- Pipeline 换 `RedisStreamPipeline`；WS 广播改 Redis pub/sub，支持多 worker。
- 部署升级为 Docker Compose（app + nginx + postgres + redis），同一代码库。
- 通知扩展到邮件/短信，用户注册与订阅计费（Pro 功能上线）。

### 7.3 Phase 2：微服务拆分（用户量到千级以上，仅当需要时）
```
[Nginx / API 网关(如 traefik)]
   ├── market-api 服务（认证/业务API/WS接入）
   ├── collector 服务 （定时拉数据 → Redis Streams/Kafka）        ← 原 providers/
   ├── indicator 服务（消费 → 增量计算 → 写 Redis/TSDB）          ← 原 indicators/
   └── notifier 服务（消费提醒事件 → 多通道发送）                  ← 原 notifiers/
   └── 共享库：core/contracts + repositories（抽成 pip 包或子模块）
```
- **过渡原则**：拆分顺序 = 负载与团队边界，而不是猜。先拆"collector"（IO 重、易抖动），再拆"notifier"（多通道、独立发布），最后视需要拆 indicator。每次拆分只是"把一个包 + 它的队列消费循环"搬进独立进程，接口零改动——这正是六大抽象层的价值。
- 数据库：PG + TimescaleDB（行情时序），Redis Cluster；调度迁 Celery Beat / Airflow。

### 7.4 各阶段技术选型理由（低成本启动 vs 远期商用）

| 选型 | 为什么现在这样（低成本） | 为什么能走向商用 |
|------|--------------------------|------------------|
| SQLite | 零部署、单文件、1C2G 足够 | ORM+Alembic 屏蔽方言，一行配置切 PG |
| AKShare | 免费、一次调用返回全市场快照 | Provider 接口隔离，平滑切 Wind/TickDB |
| asyncio.Queue | 无中间件，进程内解耦 | 同 Pipeline 契约，换成 Redis Streams 即可 |
| APScheduler | 轻量随进程，作业存 SQLite 自动恢复 | TaskManager 抽象，换 Celery Beat/Airflow |
| WebSocket 直推 | 20 并发下最简单高效 | Notifier 抽象 + WS 网关，可扩展多通道 |
| Supervisor/systemd | 免容器、免学习成本 | 阶段 1 换 Docker Compose 成本极低 |

## 8. 配置即代码与 API 版本控制

### 8.1 配置分层
```
config.yaml（入库，非敏感）      .env（不入库，敏感）
├─ data_provider: akshare       ├─ DATABASE_URL=sqlite:///app.db
├─ poll_seconds: 5              ├─ APP_SECRET=xxx
├─ trading_hours: [9:30-11:30, 13:00-15:00]   ├─ ADMIN_PASSWORD=xxx
├─ notify: {app: true, email: false}          ├─ SMTP_HOST/PORT/USER/PASSWORD=...
└─ font_sizes: [...]            └─ (Pro) WIND_API_KEY / REDIS_URL / SMS_KEYS
```
- 读取统一走 `config.py`（pydantic-settings），业务代码中禁止直接读取环境变量。
- `.env.example` 提交、`.env` 进 `.gitignore`，杜绝 Key 泄漏。

### 8.2 API 版本控制
```python
# api/v1/router.py
api_v1 = APIRouter(prefix="/api/v1")
# 未来新增 v2 时新建 api/v2/，前缀 /api/v2，旧路由保留，双版本共存
```
- 接口契约（`/market/snapshot`、`/filters/run`、`/alerts` 等）见 v1.0 文档 §5，本版不变，仅强化"字段校验 + 版本共存"策略：破坏性变更一律开新版本，不修改旧响应。

## 9. 风险与对策

| 风险 | 影响 | 对策 |
|------|------|------|
| 免费数据源限流/封禁/接口变更 | 行情中断 | Provider 内缓存 + 退避重试 + 备用源切换；接口变更时只需改一个 Provider 类 |
| 免费源数据字段不全（RSI 需自算） | 指标缺失 | 指标引擎独立计算，与数据源字段解耦 |
| 上游请求过频被拒 | 定时任务失败 | 3~5s 轮询一次快照（全市场一次调用），不做逐股高频请求；盘后任务限速并发 |
| 父辈误操作/误触 | 体验受损 | 最小路径 + 撤销/恢复默认设置 + 大字确认弹窗 |
| 商业阶段数据合规 | 商用受阻 | 阶段 A 数据仅个人使用；商业化前评估数据授权/合规（作为 B 阶段前置事项立项） |
