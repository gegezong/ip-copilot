from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class AssetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=256)
    ip_type: str = "发明专利"
    company: str = ""
    center: str = ""
    agency: str = ""
    first_inventor: str = ""
    inventors: str = ""
    applicant: str = Field(default="", max_length=256)
    owner: str = ""
    application_no: str = ""
    grant_no: str = ""
    filed_on: date | None = None
    granted_on: date | None = None
    rd_code: str = ""
    pledge_status: str = "否"
    due_on: date | None = None
    note: str = ""
    stage: str | None = None
    # 法律状态与阶段解耦：创建时可不填（按阶段带出建议值），也可显式指定官方口径状态
    legal_status: str = Field(default="", max_length=32)
    template_id: int | None = None
    # 时间与费用：创建时可直接建立年费缴纳期限
    fee_due: date | None = None
    fee_amount: float = Field(default=0, ge=0)
    fee_status: str = Field(default="", pattern="^(|待处理|已完成)$")


class AssetUpdate(BaseModel):
    name: str | None = None
    ip_type: str | None = None
    company: str | None = None
    center: str | None = None
    agency: str | None = None
    first_inventor: str | None = None
    inventors: str | None = None
    applicant: str | None = None
    owner: str | None = None
    application_no: str | None = None
    grant_no: str | None = None
    filed_on: date | None = None
    granted_on: date | None = None
    rd_code: str | None = None
    pledge_status: str | None = None
    template_id: int | None = None
    # 阶段仍统一通过 /assets/{id}/transitions 变更；法律状态已解耦，允许编辑表单直接修改（服务层留痕）
    legal_status: str | None = Field(default=None, max_length=32)
    due_on: date | None = None
    note: str | None = None
    fee_due: date | None = None
    fee_status: str | None = None
    fee_amount: float | None = None


class TaskCreate(BaseModel):
    asset_id: int | None = None
    title: str = Field(min_length=1, max_length=128)
    assignee: str = ""
    priority: str = "普通"
    due_on: date | None = None
    kind: str = "材料准备"


class TaskUpdate(BaseModel):
    status: str | None = None


class AssetExportRequest(BaseModel):
    """按字段导出：fields 为空表示全部字段；筛选条件与列表页一致。"""

    fields: list[str] = Field(default_factory=list)
    search: str = ""
    stage: str = ""
    ip_type: str = ""
    company: str = ""
    center: str = ""
    owner: str = ""
    agency: str = ""
    # 与列表页一致的扩展筛选：法律状态 + 日期指定/范围
    legal_status: str = ""
    date_field: str = ""
    date_from: date | None = None
    date_to: date | None = None
    # 是否启用 AI 分析导出；关闭时不调用大模型，仅生成 Excel/HTML/PNG
    use_ai: bool = False
    # 可选：AI 分析的自定义要求，追加到默认分析规则之上；为空则仅按默认规则生成
    ai_prompt: str = ""

    @field_validator("date_from", "date_to", mode="before")
    @classmethod
    def _blank_date_as_none(cls, value: object) -> object:
        """列表页未选日期时会传空字符串，与 date | None 字段统一按「不限」处理。"""
        return None if value == "" else value


class AssetSelectionExportRequest(BaseModel):
    """局部导出：仅导出勾选的案件，生成不含图表与 AI 的纯 Excel 表格。"""

    ids: list[int] = Field(min_length=1)
    fields: list[str] = Field(default_factory=list)


class ReviewDecision(BaseModel):
    decision: str = Field(pattern="^(通过复核|退回修改)$")
    note: str = ""


class ConversationCreate(BaseModel):
    title: str = ""
    asset_id: int | None = None
    group: str = Field(default="", max_length=64)


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=128)
    group: str | None = Field(default=None, max_length=64)
    pinned: bool | None = None


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)
    model: str | None = Field(default=None, max_length=128)


class FilterParseRequest(BaseModel):
    """自然语言转视图筛选条件：携带当前页面的字段目录与动态选项。"""

    text: str = Field(min_length=1, max_length=500)
    fields: list[dict] = Field(default_factory=list)
    value_options: dict[str, list[str]] = Field(default_factory=dict)


FEE_DEADLINE_KINDS = frozenset({"年费缴纳", "官费缴纳"})


def _check_deadline_category(category: str | None, kind: str | None) -> None:
    if category == "fee" and kind not in FEE_DEADLINE_KINDS:
        raise ValueError("缴费期限的费用类别须为「年费缴纳」或「官费缴纳」")
    if category == "workflow" and kind in FEE_DEADLINE_KINDS:
        raise ValueError("案件流程的节点类型不能为缴费类别")


class DeadlineCreate(BaseModel):
    asset_id: int
    title: str = Field(min_length=1, max_length=128)
    kind: str = Field(default="内部节点", max_length=32)
    category: Literal["workflow", "fee"] | None = None
    due_on: date
    status: str = Field(default="待处理", pattern="^(待处理|已完成)$")
    amount: float = Field(default=0, ge=0)
    verified: bool = True
    note: str = Field(default="", max_length=256)

    @model_validator(mode="after")
    def validate_category(self):
        _check_deadline_category(self.category, self.kind)
        return self


class DeadlineUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=128)
    kind: str | None = Field(default=None, max_length=32)
    category: Literal["workflow", "fee"] | None = None
    due_on: date | None = None
    status: str | None = Field(default=None, pattern="^(待处理|已完成)$")
    amount: float | None = Field(default=None, ge=0)
    note: str | None = Field(default=None, max_length=256)
    operator: str = Field(default="", max_length=64)

    @model_validator(mode="after")
    def validate_category(self):
        if self.kind is not None:
            _check_deadline_category(self.category, self.kind)
        return self


class DeadlineOverdueHandle(BaseModel):
    """期限级逾期处理：延期 / 标记已处理 / 指派跟进（转失效属于案件级操作）。"""

    action: str = Field(pattern="^(延期|已处理|指派跟进)$")
    new_due_on: date | None = None
    assignee: str = Field(default="", max_length=64)
    note: str = Field(default="", max_length=256)
    operator: str = Field(default="", max_length=64)


class DeadlineHandle(BaseModel):
    """期限办理：办结 / 延期 / 指派跟进（不要求已逾期，覆盖今天到期与临近到期）。"""

    action: str = Field(pattern="^(办结|延期|指派跟进)$")
    new_due_on: date | None = None
    assignee: str = Field(default="", max_length=64)
    note: str = Field(default="", max_length=256)
    operator: str = Field(default="", max_length=64)


class OverdueHandle(BaseModel):
    action: str = Field(pattern="^(延期|已处理|转失效|指派跟进)$")
    new_due_on: date | None = None
    assignee: str = Field(default="", max_length=64)
    note: str = Field(default="", max_length=256)
    operator: str = Field(default="", max_length=64)


class TeamMemberCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    username: str = Field(min_length=1, max_length=64)
    # 留空时由系统生成一次性临时密码；兼容旧调用仍可显式传入（至少 8 位）
    password: str = Field(default="", max_length=128)
    email: str = Field(default="", max_length=128)
    dingtalk_mobile: str = Field(default="", max_length=32)
    role: str = Field(default="专利代理师", max_length=32)
    system_role: str = Field(
        default="viewer", pattern="^(admin|auditor|operator|viewer)$"
    )
    roles: list[str] = Field(default_factory=list)

    @field_validator("password")
    @classmethod
    def _validate_password(cls, value: str) -> str:
        if value and len(value) < 8:
            raise ValueError("初始密码长度至少 8 位")
        return value


class TeamMemberUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    email: str = Field(default="", max_length=128)
    dingtalk_mobile: str = Field(default="", max_length=32)
    system_role: str = Field(pattern="^(admin|auditor|operator|viewer)$")
    roles: list[str] = Field(default_factory=list)
    active: bool = True


class BusinessRoleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=32)
    desc: str = Field(default="", max_length=128)
    kind: str = Field(default="internal", pattern="^(internal|external)$")


class BusinessRoleUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=32)
    desc: str = Field(default="", max_length=128)
    kind: str = Field(pattern="^(internal|external)$")
    active: bool = True


class BusinessRoleMemberCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    company: str = Field(default="", max_length=64)
    department: str = Field(default="", max_length=64)
    function: str = Field(default="", max_length=64)


class BusinessRoleMemberUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    company: str = Field(default="", max_length=64)
    department: str = Field(default="", max_length=64)
    function: str = Field(default="", max_length=64)


TRANSITION_ACTIONS = ("advance", "back", "set_stage", "close", "reopen", "set_type")


class TransitionCreate(BaseModel):
    # 法律状态与阶段解耦：任意流转动作均可显式指定目标法律状态；
    # action=set_status 表示仅修改法律状态、不动阶段
    action: str = Field(
        pattern="^(advance|back|set_stage|set_type|close|reopen|set_status)$"
    )
    target: str = Field(default="", max_length=64)
    ip_type: str = Field(default="", max_length=32)
    legal_status: str = Field(default="", max_length=32)
    operator: str = Field(default="", max_length=64)
    note: str = Field(default="", max_length=256)
    due_on: date | None = None
    follow_up: str = Field(default="", max_length=64)
    contact: str = Field(default="", max_length=64)


class BatchTransitionCreate(TransitionCreate):
    # 上限放宽到 1000：配合列表页「全选列表」，一次批量操作可覆盖全部筛选结果
    asset_ids: list[int] = Field(min_length=1, max_length=1000)


class ImportCommitPayload(BaseModel):
    """导入向导第二步提交：前端勾选的解析行 + 重复处理策略。"""

    rows: list[dict] = Field(default_factory=list, max_length=2000)
    on_duplicate: str = Field(default="skip", pattern="^(skip|update)$")


class ProgressEventCreate(BaseModel):
    """进展地图事件表单：字段尽量详尽且保留自定义自由度。"""

    event_type: str = Field(min_length=1, max_length=48)
    # ISO 8601（前端按本地时区转 UTC 提交）
    occurred_at: datetime
    source: str = Field(default="内部记录", max_length=24)
    source_detail: str = Field(default="", max_length=128)
    handler: str = Field(default="", max_length=64)
    # 目标阶段；空字符串表示本次事件不涉及阶段变更
    stage_to: str = Field(default="", max_length=32)
    content: str = Field(default="", max_length=4000)
    materials: list[str] = Field(default_factory=list, max_length=30)


class ProgressEventUpdate(BaseModel):
    event_type: str | None = Field(default=None, min_length=1, max_length=48)
    occurred_at: datetime | None = None
    source: str | None = Field(default=None, max_length=24)
    source_detail: str | None = Field(default=None, max_length=128)
    handler: str | None = Field(default=None, max_length=64)
    stage_to: str | None = Field(default=None, max_length=32)
    content: str | None = Field(default=None, max_length=4000)
    materials: list[str] | None = Field(default=None, max_length=30)
