"""Online SQLite backup; restrict destination permissions and encrypt off-host."""
import os,sqlite3,sys
from pathlib import Path
src=Path(os.getenv('EQUITYIQ_DB','data/equityiq.db')).resolve(); dst=Path(sys.argv[1]).resolve()
if not src.is_file() or dst.exists(): raise SystemExit('Source missing or destination exists')
dst.parent.mkdir(parents=True,exist_ok=True)
with sqlite3.connect(f'{src.as_uri()}?mode=ro',uri=True) as a,sqlite3.connect(dst) as b:
    a.backup(b); assert b.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
os.chmod(dst,0o600); print(dst)
