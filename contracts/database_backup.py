"""Verified online backup before a batch writes existing business records."""
from datetime import datetime
from pathlib import Path
import sqlite3
from django.conf import settings


def backup_before_oa_batch():
    database = settings.DATABASES["default"]
    if database["ENGINE"] != "django.db.backends.sqlite3":
        raise ValueError("批量导入的自动备份仅支持 SQLite，已停止导入")
    source = Path(database["NAME"]).resolve()
    if not source.is_file():
        raise ValueError("未找到实际数据库文件，已停止导入")
    folder = Path(settings.BASE_DIR) / "data" / "backups"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = folder / f"before-oa-batch-{datetime.now():%Y%m%d-%H%M%S-%f}.sqlite3"
    try:
        with sqlite3.connect(source) as original, sqlite3.connect(target) as backup:
            original.backup(backup)
            if backup.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("备份完整性检查失败")
        target.chmod(0o600)
    except Exception as exc:
        target.unlink(missing_ok=True)
        raise ValueError("数据库备份失败，未执行批量导入；请联系管理员检查备份目录") from exc
    return target
