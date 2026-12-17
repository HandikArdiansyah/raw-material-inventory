"""Backup harian MySQL dengan mysqldump; menyimpan 7 hari terakhir (spesifikasi 8.1).
Jadwalkan dengan cron (Linux) atau Task Scheduler (Windows):  python scripts/backup_db.py
Butuh `mysqldump` di PATH. Kredensial dibaca dari DATABASE_URL di .env (jangan commit .env)."""
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlparse

from dotenv import load_dotenv

KEEP_DAYS = 7
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
url = urlparse(os.environ["DATABASE_URL"].replace("mysql+pymysql", "mysql"))
out_dir = Path(os.getenv("BACKUP_DIR", Path(__file__).resolve().parent.parent / "backups"))
out_dir.mkdir(parents=True, exist_ok=True)
target = out_dir / f"rmims-{datetime.now():%Y%m%d-%H%M%S}.sql"
cmd = ["mysqldump", f"--host={url.hostname}", f"--port={url.port or 3306}", f"--user={unquote(url.username)}",
       "--single-transaction", "--routines", "--default-character-set=utf8mb4", url.path.lstrip("/")]
with open(target, "wb") as fh:
    result = subprocess.run(cmd, stdout=fh, env={**os.environ, "MYSQL_PWD": unquote(url.password or "")})
if result.returncode != 0:
    target.unlink(missing_ok=True)
    sys.exit("mysqldump gagal.")
for old in out_dir.glob("rmims-*.sql"):
    if time.time() - old.stat().st_mtime > KEEP_DAYS * 86400:
        old.unlink()
print(f"Backup tersimpan: {target}")
