"""逾期未处理期限与待办的自动清理（由管理员在「系统设置」中启用与配置）。

口径：截止日期早于或等于 today - overdue_days 且仍未完成的记录；已完成记录、
无截止日期的待办与未逾期记录均不受影响。所有删除均写入 activities 留痕。
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ip import Activity, Deadline, ReviewItem, Task
from app.services import ip_service, settings_service, todo_service

AUTO_OPERATOR = "系统自动清理"


def _deadline_stmt(cutoff: date):
    return select(Deadline).where(
        Deadline.status != "已完成",
        Deadline.due_on.is_not(None),
        Deadline.due_on <= cutoff,
    )


def _task_stmt(cutoff: date):
    return select(Task).where(
        Task.status.in_(todo_service.ACTIVE_TASK_STATUSES),
        Task.due_on.is_not(None),
        Task.due_on <= cutoff,
    )


def preview(session: Session, rule: dict | None = None) -> dict:
    """统计当前规则下将被清理的记录数，不改动数据。"""
    rule = rule or settings_service.get_overdue_cleanup(session)
    cutoff = settings_service.overdue_cutoff(rule)
    deadlines = 0
    if rule["include_deadlines"]:
        stmt = _deadline_stmt(cutoff)
        deadlines = (
            session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        )
    todos = 0
    if rule["include_todos"]:
        stmt = _task_stmt(cutoff)
        todos = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    return {
        "cutoff": cutoff.isoformat(),
        "deadlines": deadlines,
        "todos": todos,
        "total": deadlines + todos,
    }


def run(session: Session, rule: dict | None = None, *, operator: str = AUTO_OPERATOR) -> dict:
    """执行一次清理；返回实际删除数量，可重复调用（幂等）。"""
    rule = rule or settings_service.get_overdue_cleanup(session)
    cutoff = settings_service.overdue_cutoff(rule)
    result = {
        "cutoff": cutoff.isoformat(),
        "deleted_deadlines": 0,
        "deleted_todos": 0,
        "total": 0,
    }
    if not rule["include_deadlines"] and not rule["include_todos"]:
        return result

    # 先删待办，再删期限：避免期限删除时把关联提醒待办仅标记为「已完成」而残留
    if rule["include_todos"]:
        tasks = session.scalars(_task_stmt(cutoff).order_by(Task.id.asc())).all()
        for task in tasks:
            for review in session.scalars(
                select(ReviewItem).where(ReviewItem.todo_id == task.id)
            ).all():
                if review.status == "待复核":
                    session.delete(review)
                else:
                    review.todo_id = None
            session.add(
                Activity(
                    asset_id=task.asset_id,
                    title="自动清理",
                    detail=f"逾期超过 {rule['overdue_days']} 天自动删除待办：{task.title[:120]}",
                    operator=operator,
                )
            )
            session.delete(task)
            result["deleted_todos"] += 1
        session.flush()

    if rule["include_deadlines"]:
        deadline_ids = list(
            session.scalars(
                select(Deadline.id)
                .where(
                    Deadline.status != "已完成",
                    Deadline.due_on.is_not(None),
                    Deadline.due_on <= cutoff,
                )
                .order_by(Deadline.id.asc())
            ).all()
        )
        for deadline_id in deadline_ids:
            if ip_service.delete_deadline(session, deadline_id, operator):
                result["deleted_deadlines"] += 1
            # delete_deadline 会提交事务，长批次中保持会话干净
            session.expire_all()

    result["total"] = result["deleted_todos"] + result["deleted_deadlines"]
    return result


def run_if_due(session: Session) -> dict | None:
    """每日定时任务入口：仅在管理员启用时执行，未启用返回 None。"""
    rule = settings_service.get_overdue_cleanup(session)
    if not rule["enabled"]:
        return None
    return run(session, rule)
