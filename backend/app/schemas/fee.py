"""费用管理（费用台账）请求模型。"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

FeeTypeValue = Literal["专利年费", "专利授权费", "软著登记费", "商标注册费", "其他费用"]
FeeStatusValue = Literal["待缴费", "已缴费", "已终止"]


class FeeRecordCreate(BaseModel):
    asset_id: int
    title: str = Field(min_length=1, max_length=128)
    fee_type: FeeTypeValue = "专利年费"
    patent_no: str = Field(default="", max_length=128)
    department: str = Field(default="", max_length=64)
    annuity_year: int = Field(default=1, ge=1, le=50)
    due_on: date
    original_amount: float = Field(ge=0, le=100_000_000)
    saved_amount: float = Field(default=0, ge=0, le=100_000_000)
    status: FeeStatusValue = "待缴费"
    paid_on: date | None = None
    remark: str = Field(default="", max_length=256)
    operator: str = Field(default="", max_length=64)

    @model_validator(mode="after")
    def validate_amounts(self):
        if self.saved_amount > self.original_amount:
            raise ValueError("节约费用不能大于原价")
        if self.status == "已缴费":
            if self.paid_on is None:
                self.paid_on = date.today()
        else:
            self.paid_on = None
        return self


class FeeRecordUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=128)
    fee_type: FeeTypeValue | None = None
    patent_no: str | None = Field(default=None, max_length=128)
    department: str | None = Field(default=None, max_length=64)
    annuity_year: int | None = Field(default=None, ge=1, le=50)
    due_on: date | None = None
    original_amount: float | None = Field(default=None, ge=0, le=100_000_000)
    saved_amount: float | None = Field(default=None, ge=0, le=100_000_000)
    status: FeeStatusValue | None = None
    paid_on: date | None = None
    remark: str | None = Field(default=None, max_length=256)
    operator: str = Field(default="", max_length=64)


class FeePayPayload(BaseModel):
    """确认缴费 / 撤销缴费：与期限管理联动。"""

    paid: bool = True
    paid_on: date | None = None
    operator: str = Field(default="", max_length=64)


class FeePlanGeneratePayload(BaseModel):
    source_year: int = Field(ge=2000, le=2100)
    target_year: int = Field(ge=2000, le=2100)
    ids: list[int] = Field(default_factory=list)
    growth_percent: float = Field(default=0, ge=-50, le=100)
    operator: str = Field(default="", max_length=64)

    @model_validator(mode="after")
    def validate_years(self):
        if self.target_year <= self.source_year:
            raise ValueError("目标年度必须晚于来源年度")
        return self
