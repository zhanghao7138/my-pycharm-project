"""过期数据清理：后台任务，物理删除超过保留期的记录，幂等且可重复执行。"""

import asyncio
import logging
from typing import Any, cast

from sqlalchemy import delete
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import Goal, Memo, Project, Schedule, Task, TimeLog
from app.repositories.base import retention_cutoff

logger = logging.getLogger(__name__)
settings = get_settings()

# 需要按保留期清理的流水型实体（单值资源 note/message/setting 不清理）
EXPIRABLE_MODELS = (Task, Schedule, Goal, Memo, Project, TimeLog)


def purge_expired(db: Session) -> dict[str, int]:
    """同步执行一次清理，返回各表删除行数。可被测试直接调用。"""
    cutoff = retention_cutoff()
    deleted: dict[str, int] = {}
    for model in EXPIRABLE_MODELS:
        result = db.execute(delete(model).where(model.updated_at < cutoff))
        # execute(DELETE) 运行时返回 CursorResult，mypy 只能推断出宽泛的 Result，需显式收窄
        deleted[model.__tablename__] = cast(CursorResult[Any], result).rowcount or 0
    db.commit()
    return deleted


async def cleanup_loop() -> None:
    """常驻后台循环：启动即清理一次，之后按配置间隔重复。"""
    interval = settings.cleanup_interval_hours * 3600
    while True:
        try:
            with SessionLocal() as db:
                result = purge_expired(db)
            total = sum(result.values())
            if total:
                logger.info("过期数据清理完成", extra={"deleted": result, "total": total})
            else:
                logger.debug("过期数据清理：无过期记录")
        except Exception:
            logger.exception("过期数据清理失败，将在下个周期重试")
        await asyncio.sleep(interval)
