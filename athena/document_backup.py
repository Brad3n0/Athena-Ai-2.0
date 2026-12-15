"""User-requested, bounded local copies of explicitly selected documents.
No schedules, deletion, overwrite, symlink traversal or external transfer.
"""
import os
import tempfile
import zipfile
from pathlib import Path
from datetime import datetime
from . import files

LIMIT=100*1024*1024
EXT=set().union(*(files.CATEGORIES[x] for x in ("Documents","Spreadsheets","Presentations")))

def backup(source):
    base=files.resolve(source)
    docs=files.resolve("Documents")
    dest=docs/"Athena_Backups"
    if dest.is_symlink() or not files._inside(dest.resolve(),[docs]):
        raise files.FileError("Backup folder is not a safe local destination.")
    if files._inside(base,[dest.resolve()]):
        raise files.FileError("Choose original documents rather than the backup folder.")
    if base.is_file():
        candidates=[base]
        root=base.parent
    else:
        root=base
        candidates=[]
        visited=0
        for directory,dirs,names in os.walk(base,followlinks=False):
            current=Path(directory)
            dirs[:]=[d for d in dirs if not d.startswith(".") and not (current/d).is_symlink() and (current/d).resolve()!=dest.resolve()]
            for name in names:
                visited+=1
                if visited>10000:raise files.FileError("Choose a smaller folder.")
                p=current/name
                if not name.startswith((".","~$")) and not p.is_symlink() and p.suffix.lower() in EXT:
                    candidates.append(p)
                    if len(candidates)>200:raise files.FileError("Choose at most 200 documents.")
    selected=[];size=0
    for p in candidates:
        if p.is_symlink() or not p.is_file() or p.suffix.lower() not in EXT:continue
        resolved=files.resolve(str(p))
        if not files._inside(resolved,[root.resolve()]):raise files.FileError("Document moved outside the selected folder.")
        size+=resolved.stat().st_size
        if size>LIMIT:raise files.FileError("Choose documents totaling at most 100 MiB.")
        selected.append((resolved,p.relative_to(root).as_posix()))
    if not selected:raise files.FileError("No supported documents found.")
    dest.mkdir(exist_ok=True)
    if dest.is_symlink() or not files._inside(dest.resolve(),[docs]):raise files.FileError("Unsafe backup destination.")
    fd,temp=tempfile.mkstemp(prefix="Athena-",suffix=".tmp",dir=dest)
    os.close(fd)
    try:
        with zipfile.ZipFile(temp,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for p,name in selected:
                if p.is_symlink() or files.resolve(str(p))!=p:raise files.FileError("Document changed during backup.")
                z.write(p,name)
        final=dest/("Documents-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")+".zip")
        # Exclusive destination: never overwrite a prior backup.
        with open(temp,"rb") as src,final.open("xb") as out:
            import shutil
            try:shutil.copyfileobj(src,out)
            except Exception:
                out.close();final.unlink(missing_ok=True);raise
        return {"saved_to":str(final),"documents":len(selected),"source_bytes":size,"originals_unchanged":True}
    finally:
        Path(temp).unlink(missing_ok=True)
