import os
from pathlib import Path
import shutil
import sqlite3
import subprocess

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone


class Command(BaseCommand):
    help = 'Create a database backup (PostgreSQL pg_dump or SQLite online backup) and prune old backups.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--output-dir',
            default=str(settings.BASE_DIR / 'backups'),
            help='Directory to store backup files (default: <BASE_DIR>/backups).',
        )
        parser.add_argument(
            '--keep',
            type=int,
            default=10,
            help='Number of most recent backups to retain (default: 10).',
        )

    def handle(self, *args, **options):
        db_cfg = settings.DATABASES['default']
        engine = db_cfg['ENGINE']
        out_dir = Path(options['output_dir'])
        out_dir.mkdir(parents=True, exist_ok=True)
        keep = max(1, options['keep'])
        timestamp = timezone.localtime().strftime('%Y%m%d_%H%M%S_%f')

        if 'postgresql' in engine:
            pg_dump_bin = shutil.which('pg_dump')
            if not pg_dump_bin:
                raise CommandError('pg_dump is required for PostgreSQL backups. Install postgresql-client.')

            # Prefer direct Neon connection string for pg_dump
            db_url = (
                os.environ.get('DATABASE_URL_UNPOOLED')
                or os.environ.get('DIRECT_DATABASE_URL')
                or os.environ.get('DATABASE_URL')
            )
            if not db_url:
                raise CommandError('DIRECT_DATABASE_URL or DATABASE_URL must be set for PostgreSQL backup.')

            backup_path = out_dir / f'milk_hisab_{timestamp}.sql'
            res = subprocess.run(
                [pg_dump_bin, '--no-owner', '--no-acl', '-f', str(backup_path), db_url],
                capture_output=True,
                text=True,
                check=False,
            )
            if res.returncode != 0:
                raise CommandError(f'pg_dump failed: {res.stderr.strip()}')

            existing = sorted(out_dir.glob('milk_hisab_*.sql'), key=lambda p: p.stat().st_mtime, reverse=True)
            for old_file in existing[keep:]:
                old_file.unlink(missing_ok=True)
            self.stdout.write(self.style.SUCCESS(f'PostgreSQL backup created: {backup_path}'))
            return

        if 'sqlite3' in engine:
            db_path = Path(db_cfg['NAME'])
            if not db_path.exists():
                raise CommandError(f'Database file not found: {db_path}')

            backup_path = out_dir / f'milk_hisab_{timestamp}.sqlite3'
            src_conn = sqlite3.connect(str(db_path))
            dst_conn = sqlite3.connect(str(backup_path))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
                src_conn.close()

            existing = sorted(out_dir.glob('milk_hisab_*.sqlite3'), key=lambda p: p.stat().st_mtime, reverse=True)
            for old_file in existing[keep:]:
                old_file.unlink(missing_ok=True)
            self.stdout.write(self.style.SUCCESS(f'Backup created: {backup_path}'))
            return

        raise CommandError(f'Unsupported database engine: {engine}')
