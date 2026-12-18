"""Restore a trusted offline CrewRelay backup to a fresh directory; never overwrite live data."""
import argparse, sqlite3, zipfile
from pathlib import Path, PurePosixPath
p=argparse.ArgumentParser()
p.add_argument('archive')
p.add_argument('--destination',required=True)
a=p.parse_args()
dst=Path(a.destination).resolve()
if dst.exists(): raise SystemExit('Destination already exists. Choose a new directory.')
with zipfile.ZipFile(a.archive) as z:
    paths=[PurePosixPath(i.filename) for i in z.infolist()]
    if any(x.is_absolute() or '..' in x.parts or '\\' in str(x) or ':' in str(x) for x in paths):
        raise SystemExit('Backup contains unsafe paths')
    if 'crewrelay.db' not in z.namelist(): raise SystemExit('Backup has no CrewRelay database')
    dst.mkdir(parents=True)
    z.extractall(dst)
with sqlite3.connect(dst/'crewrelay.db') as c:
    if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
        raise SystemExit('Database integrity check failed. Do not deploy this restore.')
print('Restore verified at',dst,'— point DATA_DIR here only after separate validation.')
