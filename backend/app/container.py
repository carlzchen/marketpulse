"""组合根：装配全部服务与后台任务。

依赖方向：仅此处（以及 main）允许 import 具体实现；
业务层保持只依赖 core/contracts 抽象。
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from sqlalchemy.ext.asyncio import AsyncSession

from app.cache import market_cache
from app.config import get_settings
from app.db.session import get_session_factory
from app.filters.engine import create_filter_engine
from app.notifiers.factory import get_notifiers
from app.providers.factory import get_provider
from app.queue.memory_queue import InMemoryPipeline
from app.repositories.alert_repo import AlertRepository
from app.repositories.alert_result_repo import AlertResultRepository
from app.repositories.daily_bar_repo import DailyBarRepository
from app.repositories.filter_repo import FilterRepository
from app.services.alert_service import AlertService
from app.services.daily_updater import DailyUpdater
from app.services.filter_service import FilterService
from app.services.indicator_service import IndicatorService
from app.services.market_service import MarketService
from app.services.updater import MarketUpdater
from app.tasks.manager import get_task_manager
from app.ws import connection_manager


@dataclass
class AppContext:
    """装配结果：各 Service + 后台任务 + 会话。"""

    session: AsyncSession
    market: MarketService
    filters: FilterService
    indicators: IndicatorService
    alerts: AlertService
    daily_updater: DailyUpdater
    updater: MarketUpdater


@lru_cache
def build_app_context() -> AppContext:
    """构建应用上下文（单例；MVP 单后台会话）。"""
    settings = get_settings()
    session = get_session_factory()()

    engine = create_filter_engine()
    filter_repo = FilterRepository(session)
    alert_repo = AlertRepository(session)
    result_repo = AlertResultRepository(session)
    daily_repo = DailyBarRepository(session)

    provider = get_provider()
    indicators = IndicatorService(daily_repo)
    alerts = AlertService(
        alert_repo=alert_repo,
        alert_result_repo=result_repo,
        filter_repo=filter_repo,
        engine=engine,
        market=market_cache,
        scheduler=get_task_manager(),
        notifiers=list(get_notifiers()),
    )

    return AppContext(
        session=session,
        market=MarketService(market_cache),
        filters=FilterService(engine, filter_repo, market_cache),
        indicators=indicators,
        alerts=alerts,
        daily_updater=DailyUpdater(provider=provider, daily_bars=daily_repo),
        updater=MarketUpdater(
            provider=provider,
            pipeline=InMemoryPipeline(),
            indicators=indicators,
            cache=market_cache,
            hub=connection_manager,
            interval=float(settings.poll_seconds),
        ),
    )
