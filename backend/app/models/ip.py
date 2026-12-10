from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TeamMember(Base):
    __tablename__ = "team_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(128), default="")
    role: Mapped[str] = mapped_column(String(32), default="专利代理师")
    system_role: Mapped[str] = mapped_column(String(16), default="operator")
    roles: Mapped[str] = mapped_column(String(256), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_active: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class BusinessRole(Base):
    __tablename__ = "business_roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    desc: Mapped[str] = mapped_column(String(128), default="")
    kind: Mapped[str] = mapped_column(String(16), default="internal")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    builtin: Mapped[bool] = mapped_column(Boolean, default=False)


class BusinessRoleMember(Base):
    """业务角色下挂载的独立业务人员，与系统账号解耦。

    一条业务人员记录只属于一个业务角色（如"案件负责人"角色下挂林悦/陈思远等）。
    姓名是案件列表负责人候选、筛选下拉、详情页负责人下拉的唯一真相源；
    历史案件 owner 字段的 DISTINCT 仅作兜底兼容。
    """

    __tablename__ = "business_role_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    role_id: Mapped[int] = mapped_column(Integer, ForeignKey("business_roles.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    company: Mapped[str] = mapped_column(String(64), default="")
    department: Mapped[str] = mapped_column(String(64), default="")
    function: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class IpAsset(Base):
    __tablename__ = "ip_assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_no: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(256), index=True)
    ip_type: Mapped[str] = mapped_column(String(32), default="发明专利", index=True)
    company: Mapped[str] = mapped_column(String(64), default="", index=True)
    center: Mapped[str] = mapped_column(String(64), default="")
    agency: Mapped[str] = mapped_column(String(128), default="")
    first_inventor: Mapped[str] = mapped_column(String(64), default="")
    inventors: Mapped[str] = mapped_column(String(256), default="")
    applicant: Mapped[str] = mapped_column(String(256), default="")
    application_no: Mapped[str] = mapped_column(String(128), default="")
    grant_no: Mapped[str] = mapped_column(String(128), default="")
    filed_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    granted_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    stage: Mapped[str] = mapped_column(String(32), default="撰写中", index=True)
    legal_status: Mapped[str] = mapped_column(String(32), default="待核实", index=True)
    template_id: Mapped[int | None] = mapped_column(
        ForeignKey("workflow_templates.id"), nullable=True
    )
    owner: Mapped[str] = mapped_column(String(64), default="", index=True)
    due_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    rd_code: Mapped[str] = mapped_column(String(64), default="")
    pledge_status: Mapped[str] = mapped_column(String(8), default="否")
    note: Mapped[str] = mapped_column(Text, default="")
    source_sheet: Mapped[str] = mapped_column(String(128), default="")
    source_row: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class Deadline(Base):
    __tablename__ = "deadlines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("ip_assets.id"), index=True)
    title: Mapped[str] = mapped_column(String(128))
    kind: Mapped[str] = mapped_column(String(32), default="年费缴纳")
    due_on: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[str] = mapped_column(String(16), default="待处理")
    amount: Mapped[float] = mapped_column(Float, default=0)
    verified: Mapped[bool] = mapped_column(Boolean, default=True)
    note: Mapped[str] = mapped_column(String(256), default="")


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int | None] = mapped_column(ForeignKey("ip_assets.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(128))
    assignee: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(16), default="待处理", index=True)
    priority: Mapped[str] = mapped_column(String(8), default="普通")
    due_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    kind: Mapped[str] = mapped_column(String(32), default="材料准备")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ReviewItem(Base):
    __tablename__ = "review_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("ip_assets.id"), index=True)
    title: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(16), default="待复核", index=True)
    checklist: Mapped[str] = mapped_column(Text, default="[]")
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Activity(Base):
    __tablename__ = "activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int | None] = mapped_column(ForeignKey("ip_assets.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(128))
    detail: Mapped[str] = mapped_column(String(256), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class AssetTransition(Base):
    """专利管理员对案件阶段 / 法律状态的结构化变更记录（可审计）。"""

    __tablename__ = "asset_transitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("ip_assets.id"), index=True)
    action: Mapped[str] = mapped_column(String(24), default="set_stage", index=True)
    from_stage: Mapped[str] = mapped_column(String(32), default="")
    to_stage: Mapped[str] = mapped_column(String(32), default="")
    from_status: Mapped[str] = mapped_column(String(32), default="")
    to_status: Mapped[str] = mapped_column(String(32), default="")
    operator: Mapped[str] = mapped_column(String(64), default="")
    note: Mapped[str] = mapped_column(String(256), default="")
    due_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    follow_up: Mapped[str] = mapped_column(String(64), default="")
    contact: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class IpDocument(Base):
    __tablename__ = "ip_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("ip_assets.id"), index=True)
    name: Mapped[str] = mapped_column(String(128))
    category: Mapped[str] = mapped_column(String(32), default="技术交底书")
    version: Mapped[str] = mapped_column(String(16), default="v1")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class CommunicationLog(Base):
    """沟通留痕：与外部人员对接时的聊天记录、截图等证据。"""

    __tablename__ = "communication_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("ip_assets.id"), index=True)
    kind: Mapped[str] = mapped_column(String(24), default="微信", index=True)
    contact: Mapped[str] = mapped_column(String(64), default="")
    happened_on: Mapped[date] = mapped_column(Date, index=True)
    summary: Mapped[str] = mapped_column(String(200), default="")
    content: Mapped[str] = mapped_column(Text, default="")
    file_name: Mapped[str] = mapped_column(String(200), default="")
    mime_type: Mapped[str] = mapped_column(String(100), default="")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
