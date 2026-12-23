"""Preview or remove historical OA subtotal rows after a verified SQLite backup."""

import sqlite3
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from contracts.models import AuditEvent, LineItem, is_oa_subtotal_line


class Command(BaseCommand):
    help = "Preview amount-only OA subtotal rows; --apply backs up SQLite before deleting them."

    def add_arguments(self, parser):
        parser.add_argument("--contract", help="Only inspect one contract number")
        parser.add_argument("--apply", action="store_true", help="Back up the database and delete identified rows")
        parser.add_argument("--backup-dir", help="Required with --apply; directory outside the project for SQLite backup")

    def handle(self, *args, **options):
        rows = LineItem.objects.exclude(oa_source_sha256="").filter(
            oa_source_position__isnull=False, line_amount__isnull=False,
        ).select_related("contract").order_by("contract__contract_number", "position", "pk")
        if options["contract"]:
            rows = rows.filter(contract__contract_number=options["contract"])
        candidates = [row for row in rows if is_oa_subtotal_line(row)]
        for row in candidates:
            self.stdout.write(f"{row.contract.contract_number}: Line item #{row.pk}, 行号 {row.position}, 金额 {row.line_amount}")
        self.stdout.write(f"候选错误行：{len(candidates)} 条")
        if not options["apply"] or not candidates:
            return
        if not options["backup_dir"]:
            raise CommandError("执行删除必须指定 --backup-dir")
        if settings.DATABASES["default"]["ENGINE"] != "django.db.backends.sqlite3":
            raise CommandError("此命令只支持 SQLite 在线备份")
        source = Path(settings.DATABASES["default"]["NAME"]).resolve()
        if not source.is_file():
            raise CommandError(f"数据库文件不存在：{source}")
        destination_dir = Path(options["backup_dir"]).resolve()
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = destination_dir / f"contracts-before-oa-cleanup-{datetime.now():%Y%m%d-%H%M%S}.sqlite3"
        try:
            with sqlite3.connect(source) as original, sqlite3.connect(destination) as backup:
                original.backup(backup)
                result = backup.execute("PRAGMA integrity_check").fetchone()[0]
            if result != "ok":
                raise CommandError(f"备份完整性校验失败：{result}")
        except Exception:
            destination.unlink(missing_ok=True)
            raise
        self.stdout.write(f"备份并校验成功：{destination}")
        deleted = 0
        with transaction.atomic():
            for candidate in candidates:
                row = LineItem.objects.filter(pk=candidate.pk).select_related("contract").first()
                if row is None or not is_oa_subtotal_line(row):
                    continue
                contract = row.contract
                detail = f"清理旧版 OA 导入的小计行 #{row.pk}；行号 {row.position}；金额 {row.line_amount}；备份 {destination.name}"
                row.delete()
                AuditEvent.objects.create(contract=contract, actor=None, action="清理OA小计行", detail=detail)
                deleted += 1
        self.stdout.write(self.style.SUCCESS(f"已删除 {deleted} 条错误行；合同金额已重算。"))
