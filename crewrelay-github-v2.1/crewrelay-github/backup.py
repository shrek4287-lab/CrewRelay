"""Offline backup: stop application first; archive database and attachments together."""
import os, shutil, argparse
from pathlib import Path
from datetime import datetime, timezone
p=argparse.ArgumentParser(); p.add_argument('--stopped',action='store_true',required=True); p.add_argument('--output',default='backups'); a=p.parse_args()
source=Path(os.getenv('DATA_DIR',str(Path(__file__).parent/'data'))).resolve()
if not (source/'crewrelay.db').is_file(): raise SystemExit('Database not found')
out=Path(a.output).resolve()
if out==source or source in out.parents: raise SystemExit('Backup destination must be outside data directory')
out.mkdir(parents=True,exist_ok=True)
print(shutil.make_archive(str(out/('crewrelay-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))),'zip',source))
