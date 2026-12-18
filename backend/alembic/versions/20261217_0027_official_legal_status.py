"""align legal_status dictionary with CNIPA official statuses

Revision ID: 0027_official_legal_status
Revises: 0026_drop_phantom_documents
Create Date: 2026-12-17

法律状态与流程阶段解耦，并对齐国知局官方公示口径：
- ip_assets.legal_status 旧内部值映射到官方口径
  （待核实→未提交、有效→授权、被驳回→驳回、失效→未缴年费终止）；
- dict_options.legal_status 重建为官方 12 项 + 内部「未提交」共 13 项；
- system_configs.workflow_policy.stage_status_map 语义改为「阶段建议值」，
  旧存储值按新口径重置为空（默认映射在服务层合并）。
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "0027_official_legal_status"
down_revision = "0026_drop_phantom_documents"
branch_labels = None
depends_on = None

# 旧内部值 -> 官方口径
STATUS_MAP = {
    "待核实": "未提交",
    "有效": "授权",
    "被驳回": "驳回",
    "失效": "未缴年费终止",
}

OLD_DICT_NAMES = ("待核实", "申请中", "已受理", "有效", "被驳回", "失效")

# (name, color, hint)；与 settings_service.DEFAULT_DICTS 保持一致
NEW_DICT_ROWS = (
    ("未提交", "#94a298", "尚未递交官方，内部在办"),
    ("申请中", "#c2a878", "申请文件已递交待受理"),
    ("已受理", "#4a7796", "官方已受理待审"),
    ("公开", "#5f8fae", "发明专利申请公布"),
    ("实质审查", "#6f7fae", "发明专利实质审查中"),
    ("授权", "#3f8a63", "授予专利权且维持有效"),
    ("驳回", "#b4544a", "审查未通过"),
    ("视为撤回", "#b4845c", "未缴费或未答复视为撤回"),
    ("主动撤回", "#a08c78", "申请人主动撤回申请"),
    ("放弃", "#8f8a80", "声明放弃专利权"),
    ("未缴年费终止", "#c9cdc4", "年费逾期专利权终止"),
    ("期限届满终止", "#9aa39b", "保护期限届满自然终止"),
    ("无效", "#8b5e52", "无效宣告成立"),
)


def upgrade() -> None:
    bind = op.get_bind()

    # 1) 案件数据按映射迁移（未提交保持不变）
    for old, new in STATUS_MAP.items():
        bind.execute(
            sa.text(
                "UPDATE ip_assets SET legal_status = :new WHERE legal_status = :old"
            ),
            {"old": old, "new": new},
        )

    # 2) 字典：删除旧 6 项，插入官方 13 项（自定义扩展项保留）
    placeholders = ", ".join(f":old{i}" for i in range(len(OLD_DICT_NAMES)))
    params = {f"old{i}": name for i, name in enumerate(OLD_DICT_NAMES)}
    params["grp"] = "legal_status"
    bind.execute(
        sa.text(
            f"DELETE FROM dict_options WHERE \"group\" = :grp AND name IN ({placeholders})"
        ),
        params,
    )
    existing = {
        row[0]
        for row in bind.execute(
            sa.text("SELECT name FROM dict_options WHERE \"group\" = 'legal_status'")
        ).fetchall()
    }
    for order, (name, color, hint) in enumerate(NEW_DICT_ROWS):
        if name in existing:
            continue
        bind.execute(
            sa.text(
                "INSERT INTO dict_options (\"group\", name, color, hint, parent_name,"
                " sort_order, enabled) VALUES ('legal_status', :name, :color, :hint,"
                " '', :sort_order, 1)"
            ),
            {"name": name, "color": color, "hint": hint, "sort_order": order},
        )

    # 3) 流程策略：旧存储映射值为旧口径，重置为空以启用新的「建议值」默认映射
    row = bind.execute(
        sa.text("SELECT value FROM system_configs WHERE \"key\" = 'workflow_policy'")
    ).fetchone()
    if row:
        try:
            policy = json.loads(row[0])
        except (TypeError, ValueError):
            policy = None
        if isinstance(policy, dict):
            policy["stage_status_map"] = {}
            bind.execute(
                sa.text(
                    "UPDATE system_configs SET value = :v WHERE \"key\" = 'workflow_policy'"
                ),
                {"v": json.dumps(policy, ensure_ascii=False)},
            )


def downgrade() -> None:
    # 数据口径不可逆（官方细项无法可靠还原为旧粗粒度值），不做还原
    pass
