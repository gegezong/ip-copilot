"""命令行备份工具（无需启动服务即可操作）。

用法（在 backend 目录下）：
    python scripts/backup.py create
    python scripts/backup.py list
    python scripts/backup.py restore <备份文件名>
    python scripts/backup.py delete <备份文件名>
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services import backup_service  # noqa: E402
from app.services.backup_service import BackupError  # noqa: E402


def _print_list() -> None:
    items = backup_service.list_backups()
    if not items:
        print("暂无备份")
        return
    for item in items:
        size_mb = item["size_bytes"] / 1024 / 1024
        print(f"{item['name']}  {size_mb:.2f} MB  {item['created_at']}")


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1
    command = argv[0]
    try:
        if command == "create":
            item = backup_service.create_backup()
            print(f"已创建备份：{item['name']}（{item['size_bytes']} 字节）")
        elif command == "list":
            _print_list()
        elif command == "restore" and len(argv) == 2:
            print(backup_service.restore_backup(argv[1]))
        elif command == "delete" and len(argv) == 2:
            backup_service.delete_backup(argv[1])
            print(f"已删除：{argv[1]}")
        else:
            print(__doc__)
            return 1
    except BackupError as exc:
        print(f"失败：{exc}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
