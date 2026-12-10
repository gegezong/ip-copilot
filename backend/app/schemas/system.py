from pydantic import BaseModel, Field

DICT_GROUPS = ("ip_type", "legal_status", "stage")


class DictOptionIn(BaseModel):
    id: int | None = None
    name: str = Field(min_length=1, max_length=64)
    color: str = Field(default="", max_length=16)
    hint: str = Field(default="", max_length=128)
    enabled: bool = True


class DictGroupUpdate(BaseModel):
    items: list[DictOptionIn] = Field(min_length=1)


class AnnualFeeRule(BaseModel):
    enabled: bool = True
    warning_days: int = Field(default=30, ge=1, le=365)
    urgent_days: int = Field(default=7, ge=1, le=90)
    include_overdue: bool = True
    notify_email: str = Field(default="", max_length=128)


class TemplateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=256)
    stages: list[str] = Field(min_length=1)


class TemplateUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=256)
    stages: list[str] = Field(min_length=1)


class WorkflowPolicy(BaseModel):
    admins: list[str] = Field(default_factory=list)
    current_operator: str = Field(default="", max_length=64)
    allow_back: bool = True
    require_note: bool = False
    # 阶段 -> 法律状态；法律状态完全由流程阶段推导
    stage_status_map: dict[str, str] = Field(default_factory=dict)
