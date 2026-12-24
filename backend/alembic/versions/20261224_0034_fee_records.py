"""fee records ledger

Revision ID: 0034_fee_records
Revises: 0033_asset_custom_fields
Create Date: 2026-12-24

说明：
- 新增 fee_records 费用台账表，作为「费用管理」页面的持久化数据源；
- 从现有 kind ∈ (年费缴纳, 官费缴纳) 的 deadlines 回填费用记录，并把 deadline_id 关联起来，
  使费用管理与期限管理（缴费期限）形成一一对应的闭环。
"""

import sqlalchemy as sa
from alembic import op

revision = "0034_fee_records"
down_revision = "0033_asset_custom_fields"
branch_labels = None
depends_on = None


def _default_annual_fee(annuity_year: int) -> float:
    """发明专利年费参考标准（元/年），仅用于回填金额缺失的既有年费期限。"""
    if annuity_year <= 3:
        return 900.0
    if annuity_year <= 6:
        return 1200.0
    if annuity_year <= 9:
        return 2000.0
    if annuity_year <= 12:
        return 4000.0
    if annuity_year <= 15:
        return 6000.0
    return 8000.0


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "fee_records" not in tables:
        op.create_table(
            "fee_records",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "asset_id",
                sa.Integer(),
                sa.ForeignKey("ip_assets.id"),
                nullable=False,
            ),
            sa.Column("deadline_id", sa.Integer(), nullable=True),
            sa.Column("title", sa.String(length=128), nullable=False),
            sa.Column("fee_type", sa.String(length=32), nullable=False, server_default="专利年费"),
            sa.Column("patent_no", sa.String(length=128), nullable=False, server_default=""),
            sa.Column("department", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("fee_year", sa.Integer(), nullable=False),
            sa.Column("annuity_year", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("due_on", sa.Date(), nullable=False),
            sa.Column("original_amount", sa.Float(), nullable=False, server_default="0"),
            sa.Column("saved_amount", sa.Float(), nullable=False, server_default="0"),
            sa.Column("status", sa.String(length=16), nullable=False, server_default="待缴费"),
            sa.Column("paid_on", sa.Date(), nullable=True),
            sa.Column("remark", sa.String(length=256), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
        )
        for column in ("asset_id", "deadline_id", "fee_type", "patent_no", "department", "fee_year", "due_on", "status"):
            op.create_index(f"ix_fee_records_{column}", "fee_records", [column])

    # 回填：现有缴费类期限 → 费用记录
    existing = bind.execute(sa.text("SELECT COUNT(*) FROM fee_records")).scalar() or 0
    if existing == 0:
        rows = bind.execute(
            sa.text(
                """
                SELECT d.id AS deadline_id, d.asset_id, d.title, d.kind, d.due_on, d.status,
                       d.amount, d.note,
                       a.case_no, a.grant_no, a.application_no, a.center, a.owner, a.filed_on
                FROM deadlines d
                JOIN ip_assets a ON a.id = d.asset_id
                WHERE d.kind IN ('年费缴纳', '官费缴纳')
                ORDER BY d.id
                """
            )
        ).mappings().all()
        for row in rows:
            due_on = row["due_on"]
            fee_year = due_on.year if hasattr(due_on, "year") else int(str(due_on)[:4])
            filed_on = row["filed_on"]
            annuity_year = 1
            if filed_on is not None:
                filed_year = filed_on.year if hasattr(filed_on, "year") else int(str(filed_on)[:4])
                annuity_year = max(1, fee_year - filed_year + 1)
            patent_no = row["grant_no"] or row["application_no"] or row["case_no"] or ""
            fee_type = "专利年费" if row["kind"] == "年费缴纳" else "专利授权费"
            status = "已缴费" if row["status"] == "已完成" else "待缴费"
            original_amount = float(row["amount"] or 0)
            if original_amount <= 0 and fee_type == "专利年费":
                original_amount = _default_annual_fee(annuity_year)
            bind.execute(
                sa.text(
                    """
                    INSERT INTO fee_records (
                        asset_id, deadline_id, title, fee_type, patent_no, department,
                        fee_year, annuity_year, due_on, original_amount, saved_amount,
                        status, paid_on, remark
                    ) VALUES (
                        :asset_id, :deadline_id, :title, :fee_type, :patent_no, :department,
                        :fee_year, :annuity_year, :due_on, :original_amount, 0,
                        :status, NULL, :remark
                    )
                    """
                ),
                {
                    "asset_id": row["asset_id"],
                    "deadline_id": row["deadline_id"],
                    "title": row["title"],
                    "fee_type": fee_type,
                    "patent_no": patent_no,
                    "department": row["center"] or row["owner"] or "",
                    "fee_year": fee_year,
                    "annuity_year": annuity_year,
                    "due_on": due_on,
                    "original_amount": original_amount,
                    "status": status,
                    "remark": (row["note"] or "")[:256],
                },
            )


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "fee_records" in tables:
        op.drop_table("fee_records")
