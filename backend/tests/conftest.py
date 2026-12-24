"""测试夹具：独立的 pytest.db + 带管理员会话的测试客户端。

接口默认需要登录，统一在这里签发管理员会话令牌并写入 Cookie，
各测试模块直接用 `client` 夹具即可，无需各自建表与登录。
"""

import hashlib
import json
import os
from copy import deepcopy
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_db = Path(__file__).resolve().parents[2] / "runtime" / "data" / "pytest.db"
_db.parent.mkdir(parents=True, exist_ok=True)
if _db.exists():
    _db.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_db.resolve().as_posix()}"

from app.core.time import utcnow  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.auth import User, UserSession  # noqa: E402
from app.models.system import SystemConfig  # noqa: E402
from app.services import auth_service, settings_service  # noqa: E402

_ADMIN_TOKEN = "pytest-admin-token"


@pytest.fixture()
def client():
    """建表 + 管理员会话；测试结束后清表。

    规则引擎测试需要覆盖全部规则，因此测试库显式启用所有默认规则，
    不受运行库「默认仅保留 3 条核心规则」收敛策略的影响。
    """
    Base.metadata.create_all(bind=engine)
    token_hash = hashlib.sha256(_ADMIN_TOKEN.encode("utf-8")).hexdigest()
    with SessionLocal() as session:
        all_enabled = deepcopy(settings_service.DEFAULT_TODO_RULES)
        for rule in all_enabled["rules"]:
            rule["enabled"] = True
        session.merge(
            SystemConfig(
                key=settings_service.TODO_RULES_KEY,
                value=json.dumps(all_enabled, ensure_ascii=False),
            )
        )
        user = User(
            username="pytest_admin",
            password_hash=auth_service.hash_password("PytestAdmin#1"),
            display_name="测试管理员",
            role="admin",
            active=True,
        )
        session.add(user)
        session.flush()
        session.add(
            UserSession(
                user_id=user.id,
                token_hash=token_hash,
                expires_at=utcnow() + timedelta(hours=1),
            )
        )
        session.commit()
    with TestClient(app) as test_client:
        test_client.cookies.set(auth_service.COOKIE_NAME, _ADMIN_TOKEN)
        yield test_client
    Base.metadata.drop_all(bind=engine)
