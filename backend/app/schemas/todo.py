"""待办中心请求 Schema。响应结构由 todo_service 直接返回 dict，前端类型见 types/todo.ts。"""

from datetime import date

from pydantic import BaseModel, Field


class TodoCreate(BaseModel):
    title: str = Field(min_length=1, max_length=128)
    asset_id: int | None = None
    assignee: str = Field(default="", max_length=64)  # 内部跟进人（选填）
    external_owner: str = Field(default="", max_length=64)  # 外部对接人（选填）
    priority: str = Field(default="普通", pattern="^(高|普通|低)$")
    due_on: date | None = None
    tags: list[str] = Field(default_factory=list)
    note: str = Field(default="", max_length=512)
    # 到期闹钟：None=跟随系统默认；开启时可指定提前天数与具体时刻
    reminder_enabled: bool | None = None
    reminder_days_before: int | None = Field(default=None, ge=0, le=90)
    reminder_time: str | None = Field(
        default=None, pattern=r"^$|^([01]\d|2[0-3]):[0-5]\d$"
    )


ALLOWED_PATCH = {
    "status", "starred", "priority", "due_on", "assignee", "external_owner",
    "title", "note", "tags",
    "reminder_enabled", "reminder_days_before", "reminder_time",
}
TASK_STATUSES = "^(待处理|处理中|待复核|稍后处理|已完成|已取消)$"


class TodoPatch(BaseModel):
    status: str | None = Field(default=None, pattern=TASK_STATUSES)
    starred: bool | None = None
    priority: str | None = Field(default=None, pattern="^(高|普通|低)$")
    due_on: date | None = None
    assignee: str | None = Field(default=None, max_length=64)
    external_owner: str | None = Field(default=None, max_length=64)
    title: str | None = Field(default=None, max_length=128)
    note: str | None = Field(default=None, max_length=512)
    tags: list[str] | None = None
    # 到期闹钟覆盖：None=跟随系统默认
    reminder_enabled: bool | None = None
    reminder_days_before: int | None = Field(default=None, ge=0, le=90)
    reminder_time: str | None = Field(
        default=None, pattern=r"^$|^([01]\d|2[0-3]):[0-5]\d$"
    )

    def changed_fields(self) -> dict:
        return self.model_dump(exclude_unset=True)


class TodoBatch(BaseModel):
    ids: list[int] = Field(min_length=1)
    op: str = Field(
        pattern="^(complete|star|unstar|later|tag|untag|cancel|assign|todo)$"
    )
    value: str = Field(default="", max_length=64)


class TodoDecision(BaseModel):
    decision: str = Field(pattern="^(通过复核|退回修改)$")
    note: str = Field(default="", max_length=512)
    checklist_checked: list[bool] = Field(default_factory=list)


class TodoTagIn(BaseModel):
    name: str = Field(min_length=1, max_length=32)
    color: str = Field(default="", max_length=16)
    sort_order: int = Field(default=0)
    enabled: bool = True
