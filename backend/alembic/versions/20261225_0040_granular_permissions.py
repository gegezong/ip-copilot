"""取消角色分层并落地三维细粒度权限

Revision ID: 0040_granular_permissions
Revises: 0035_simple_deadline_todos
Create Date: 2026-12-25

说明：
- 账户类型收敛为 admin / operator / viewer 三种，原只读审计员统一转为只读用户；
- 删除业务角色字典、业务角色人员及旧 team_members 表，删除 users.business_roles 列；
- 用户个性化权限由功能数组升级为「页面 / 功能 / 案件字段 / 脱敏字段 / 列表条数」策略对象；
- 补充操作员默认策略配置项，并补齐权限模板的新维度字段。
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "0040_granular_permissions"
down_revision = "0035_simple_deadline_todos"
branch_labels = None
depends_on = None

DEFAULT_PAGES = [
    "dashboard", "activities", "assistant", "assets", "asset_create",
    "asset_import", "asset_flow", "deadlines", "fees", "todos",
]
DEFAULT_VIEWER_PAGES = [
    "dashboard", "activities", "assistant", "assets", "deadlines", "fees", "todos",
]
DEFAULT_FEATURES = [
    "asset_create", "asset_edit", "asset_export", "workflow_ops",
    "deadline_manage", "todo_manage", "progress_map",
]
DEFAULT_FIELDS = [
    "name", "case_no", "ip_type", "stage", "legal_status", "application_no",
    "grant_no", "filed_on", "granted_on", "due_on", "fee_due", "fee_amount",
    "fee_status", "company", "center", "agency", "owner", "first_inventor",
    "inventors", "applicant", "pledge_status", "rd_code", "document_count",
    "note", "custom_fields",
]


def _set_config(bind, key: str, value: str) -> None:
    exists = bind.execute(
        sa.text("SELECT 1 FROM system_configs WHERE key = :key"), {"key": key}
    ).fetchone()
    if exists:
        bind.execute(
            sa.text("UPDATE system_configs SET value = :value WHERE key = :key"),
            {"value": value, "key": key},
        )
    else:
        bind.execute(
            sa.text("INSERT INTO system_configs (key, value) VALUES (:key, :value)"),
            {"value": value, "key": key},
        )


def _get_config(bind, key: str):
    row = bind.execute(
        sa.text("SELECT value FROM system_configs WHERE key = :key"), {"key": key}
    ).fetchone()
    return row[0] if row else None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())

    # 1) 账户类型收敛
    bind.execute(sa.text("UPDATE users SET role = 'viewer' WHERE role = 'auditor'"))

    # 2) 历史权限数组升级为策略对象
    raw_defaults = _get_config(bind, "feature_permissions_default")
    try:
        features_default = json.loads(raw_defaults) if raw_defaults else DEFAULT_FEATURES
        if not isinstance(features_default, list):
            features_default = DEFAULT_FEATURES
    except (TypeError, ValueError):
        features_default = DEFAULT_FEATURES
    for (user_id, role, raw) in bind.execute(
        sa.text("SELECT id, role, permissions FROM users")
    ).fetchall():
        if not raw:
            continue
        try:
            parsed = json.loads(raw)
        except (TypeError, ValueError):
            parsed = None
        if isinstance(parsed, list):
            policy = {
                "pages": list(DEFAULT_VIEWER_PAGES if role == "viewer" else DEFAULT_PAGES),
                "features": ["asset_export"] if role == "viewer" else parsed,
                "case_fields": list(DEFAULT_FIELDS),
                "case_masked_fields": [],
                "case_list_limit": 0,
            }
            bind.execute(
                sa.text("UPDATE users SET permissions = :value WHERE id = :id"),
                {"value": json.dumps(policy, ensure_ascii=False), "id": user_id},
            )

    # 3) 补齐默认策略配置
    _set_config(bind, "page_permissions_default", json.dumps(DEFAULT_PAGES, ensure_ascii=False))
    _set_config(bind, "case_field_permissions_default", json.dumps(DEFAULT_FIELDS, ensure_ascii=False))
    _set_config(bind, "case_masked_fields_default", "[]")
    _set_config(bind, "case_list_limit_default", "0")

    # 4) 权限模板补齐新维度
    raw_templates = _get_config(bind, "feature_permission_templates")
    if raw_templates:
        try:
            templates = json.loads(raw_templates)
            if isinstance(templates, list):
                for item in templates:
                    if isinstance(item, dict):
                        item.setdefault("pages", list(DEFAULT_PAGES))
                        item.setdefault("case_fields", list(DEFAULT_FIELDS))
                        item.setdefault("case_masked_fields", [])
                        item.setdefault("case_list_limit", 0)
                _set_config(bind, "feature_permission_templates", json.dumps(templates, ensure_ascii=False))
        except (TypeError, ValueError):
            pass

    # 5) 删除业务角色相关表与列
    if "business_roles" in tables:
        if "business_role_members" in tables:
            op.drop_table("business_role_members")
        op.drop_table("business_roles")
    elif "business_role_members" in tables:
        op.drop_table("business_role_members")
    if "team_members" in tables:
        op.drop_table("team_members")

    cols = {row[1] for row in bind.execute(sa.text("PRAGMA table_info(users)")).fetchall()}
    if "business_roles" in cols:
        with op.batch_alter_table("users") as batch:
            batch.drop_column("business_roles")


def downgrade() -> None:
    # 角色分层与业务角色数据已移除，降级仅恢复列结构
    bind = op.get_bind()
    cols = {row[1] for row in bind.execute(sa.text("PRAGMA table_info(users)")).fetchall()}
    if "business_roles" not in cols:
        with op.batch_alter_table("users") as batch:
            batch.add_column(sa.Column("business_roles", sa.String(256), nullable=False, server_default=""))
