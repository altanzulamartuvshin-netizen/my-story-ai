"""Offline synthetic pilot backup/restore. Archive is NOT encrypted; store privately."""
from contextlib import closing
import argparse, hashlib, json, pathlib, zipfile, tempfile, shutil, sqlite3
from instance_lock import exclusive

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def backup(data,out):
    data=pathlib.Path(data).resolve();out=pathlib.Path(out).resolve()
    if out.exists() or data in out.parents:raise ValueError('New archive outside data directory required')
    with exclusive(data):
        if any(data.glob('cast-render-*')):raise ValueError('Interrupted private photo render data must be cleaned before backup')
        # Existing backup format is unencrypted; never export real child profiles in it.
        if (data/'studio.sqlite3').is_file():
            with closing(sqlite3.connect(data/'studio.sqlite3')) as c:
                if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='child_questionnaires'").fetchone() and c.execute('SELECT 1 FROM child_questionnaires WHERE fictional=0 LIMIT 1').fetchone():raise ValueError('Real child profiles require a separately approved encrypted backup; unencrypted archive blocked')
                if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='photo_cast_projects'").fetchone() and c.execute('SELECT 1 FROM photo_cast_projects LIMIT 1').fetchone():raise ValueError('Private photo cast requires a separately approved encrypted backup; unencrypted archive blocked')
        names=[p for p in data.rglob('*') if p.is_file() and p.name!='.instance.lock']
        if not {'studio.sqlite3','orders.sqlite3'}<=set(p.relative_to(data).as_posix() for p in names):raise ValueError('No initialized databases')
        if any(p.is_symlink() for p in names):raise ValueError('Symlinks unsupported')
        manifest={p.relative_to(data).as_posix():digest(p) for p in names}
        with zipfile.ZipFile(out,'x',zipfile.ZIP_DEFLATED) as z:
            for p in names:z.write(p,p.relative_to(data).as_posix())
            z.writestr('BACKUP_MANIFEST.json',json.dumps(manifest,indent=2))
    return manifest

def restore(archive,dest):
    dest=pathlib.Path(dest).resolve()
    if dest.exists():raise ValueError('Restore target must not exist')
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        root=pathlib.Path(tmp)/'restore';root.mkdir(mode=0o700)
        with zipfile.ZipFile(archive) as z:
            m=json.loads(z.read('BACKUP_MANIFEST.json'));names=z.namelist()
            if set(names)!=set(m)|{'BACKUP_MANIFEST.json'} or len(names)!=len(set(names)):raise ValueError('Manifest mismatch')
            if sum(i.file_size for i in z.infolist())>2*1024**3:raise ValueError('Archive size limit')
            for name,h in m.items():
                pp=pathlib.PurePosixPath(name)
                if pp.is_absolute() or '..' in pp.parts or '\\' in name or ':' in name:raise ValueError('Unsafe path')
                raw=z.read(name)
                if hashlib.sha256(raw).hexdigest()!=h:raise ValueError('Hash mismatch')
                f=root.joinpath(*pp.parts);f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(raw)
        for name in ('studio.sqlite3','orders.sqlite3'):
            p=root/name
            if not p.exists():raise ValueError('Missing database')
            with closing(sqlite3.connect(p)) as c:
                if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('DB integrity check failed')
        if dest.exists():raise ValueError('Restore target already exists')
        root.rename(dest)
    return len(m)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['backup','restore']);p.add_argument('source');p.add_argument('destination');a=p.parse_args()
    print(len(backup(a.source,a.destination)) if a.command=='backup' else restore(a.source,a.destination),'files verified')
