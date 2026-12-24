from pydantic import BaseModel, Field

DICT_GROUPS = (
    "ip_type",
    "legal_status",
    "stage",
    "company",
    "center",
    "agency",
)


class DictOptionIn(BaseModel):
    id: int | None = None
    name: str = Field(min_length=1, max_length=64)
    color: str = Field(default="", max_length=16)
    hint: str = Field(default="", max_length=128)
    # 二级公司使用：指向所属一级公司名称；其它分组忽略该字段
    parent_name: str = Field(default="", max_length=64)
    enabled: bool = True


class DictGroupUpdate(BaseModel):
    items: list[DictOptionIn] = Field(min_length=1)


class AnnualFeeRule(BaseModel):
    enabled: bool = True
    warning_days: int = Field(default=30, ge=1, le=365)
    urgent_days: int = Field(default=7, ge=1, le=90)
    include_overdue: bool = True
    notify_email: str = Field(default="", max_length=128)


class OverdueCleanupRule(BaseModel):
    enabled: bool = False
    overdue_days: int = Field(default=30, ge=1, le=365)
    include_deadlines: bool = True
    include_todos: bool = True


class TemplateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=256)
    stages: list[str] = Field(min_length=1)


class TemplateUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=256)
    stages: list[str] = Field(min_length=1)


class UsefulLinkIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    desc: str = Field(default="", max_length=200)
    url: str = Field(default="", max_length=500)


class UsefulLinkGroupIn(BaseModel):
    key: str = Field(default="", max_length=64)
    title: str = Field(min_length=1, max_length=40)
    subtitle: str = Field(default="", max_length=120)
    icon: str = Field(default="doc", max_length=32)
    tone: str = Field(default="green", max_length=16)
    links: list[UsefulLinkIn] = Field(default_factory=list)


class UsefulLinksUpdate(BaseModel):
    groups: list[UsefulLinkGroupIn]


class WorkflowPolicy(BaseModel):
    admins: list[str] = Field(default_factory=list)
    current_operator: str = Field(default="", max_length=64)
    allow_back: bool = True
    require_note: bool = False
    # 阶段 -> 法律状态；法律状态完全由流程阶段推导
    stage_status_map: dict[str, str] = Field(default_factory=dict)


class LifecycleGroupIn(BaseModel):
    key: str = Field(default="", max_length=32)
    name: str = Field(default="", max_length=16)
    color: str = Field(default="", max_length=16)
    stages: list[str] = Field(default_factory=list)
    visible: bool = True


class LifecycleClosedIn(BaseModel):
    name: str = Field(default="", max_length=16)
    color: str = Field(default="", max_length=16)
    visible: bool = True


class LifecycleChartUpdate(BaseModel):
    groups: list[LifecycleGroupIn]
    closed: list[LifecycleClosedIn] = Field(default_factory=list)


class AssetColumnIn(BaseModel):
    key: str = Field(default="", max_length=64)
    label: str = Field(min_length=1, max_length=32)
    visible: bool = True
    fixed: bool = False
    builtin: bool = False
    field_type: str = Field(default="text", max_length=16)


class AssetColumnsUpdate(BaseModel):
    columns: list[AssetColumnIn]
