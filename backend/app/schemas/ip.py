from datetime import date

from datetime import date

from pydantic import BaseModel, Field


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
    # 阶段与法律状态统一通过 /assets/{id}/transitions 变更，避免绕过审计与权限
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
    # 是否启用 AI 分析导出；关闭时不调用大模型，仅生成 Excel/HTML/PNG
    use_ai: bool = False
    # 可选：AI 分析的自定义要求，追加到默认分析规则之上；为空则仅按默认规则生成
    ai_prompt: str = ""


class ReviewDecision(BaseModel):
    decision: str = Field(pattern="^(通过复核|退回修改)$")
    note: str = ""


class ConversationCreate(BaseModel):
    title: str = ""
    asset_id: int | None = None


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


class DeadlineCreate(BaseModel):
    asset_id: int
    title: str = Field(min_length=1, max_length=128)
    kind: str = Field(default="内部节点", max_length=32)
    due_on: date
    status: str = Field(default="待处理", pattern="^(待处理|已完成)$")
    amount: float = Field(default=0, ge=0)
    verified: bool = True
    note: str = Field(default="", max_length=256)


class TeamMemberCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    username: str = Field(min_length=1, max_length=64)
    # 初始密码必填（至少 8 位），不再提供任何默认口令
    password: str = Field(min_length=8, max_length=128)
    email: str = Field(default="", max_length=128)
    role: str = Field(default="专利代理师", max_length=32)
    system_role: str = Field(default="viewer", pattern="^(admin|operator|viewer)$")
    roles: list[str] = Field(default_factory=list)


class TeamMemberUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    email: str = Field(default="", max_length=128)
    system_role: str = Field(pattern="^(admin|operator|viewer)$")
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
    action: str = Field(pattern="^(advance|back|set_stage|set_type|close|reopen)$")
    target: str = Field(default="", max_length=64)
    ip_type: str = Field(default="", max_length=32)
    operator: str = Field(default="", max_length=64)
    note: str = Field(default="", max_length=256)
    due_on: date | None = None
    follow_up: str = Field(default="", max_length=64)
    contact: str = Field(default="", max_length=64)


class BatchTransitionCreate(TransitionCreate):
    asset_ids: list[int] = Field(min_length=1, max_length=100)


class ImportCommitPayload(BaseModel):
    """导入向导第二步提交：前端勾选的解析行 + 重复处理策略。"""

    rows: list[dict] = Field(default_factory=list, max_length=2000)
    on_duplicate: str = Field(default="skip", pattern="^(skip|update)$")
