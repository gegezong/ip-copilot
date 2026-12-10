import os
from pathlib import Path

_db = Path(__file__).resolve().parents[2] / "runtime" / "data" / "pytest.db"
_db.parent.mkdir(parents=True, exist_ok=True)
if _db.exists():
    _db.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_db.resolve().as_posix()}"
