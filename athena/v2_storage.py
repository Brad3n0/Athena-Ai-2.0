"""Storage admission and reporting. No automatic deletion or relocation."""
from pathlib import Path
import os
import shutil

GIB=1024**3

def reserve(settings):
    try: return max(5,min(100,int(settings.get("custom_v2_disk_reserve",20))))
    except (TypeError,ValueError,OverflowError): return 20

def model_cap(settings):
    try: return max(10,min(200,int(settings.get("custom_v2_model_cap",35))))
    except (TypeError,ValueError,OverflowError): return 35

def existing_parent(path):
    path=Path(path).resolve()
    while not path.exists() and path!=path.parent:
        path=path.parent
    return path

def free_bytes(path):
    return shutil.disk_usage(existing_parent(path)).free

def fits(free, incoming, reserve_gib):
    return free>=max(0,incoming)+reserve_gib*GIB

def directory_bytes(path):
    total=0
    for root, dirs, files in os.walk(path,followlinks=False):
        dirs[:]=[d for d in dirs if not Path(root,d).is_symlink()]
        for name in files:
            file=Path(root,name)
            try:
                if not file.is_symlink(): total+=file.stat().st_size
            except OSError:
                continue
    return total

def check_download(path, remaining, settings, brain_root=None, projected_brain=None):
    keep=reserve(settings)
    if not fits(free_bytes(path),remaining,keep):
        raise OSError(f"StorageGuard: download would leave less than {keep} GiB free")
    if brain_root is not None:
        used=directory_bytes(brain_root) if projected_brain is None else projected_brain
        if used+max(0,remaining)>model_cap(settings)*GIB:
            raise OSError(f"StorageGuard: built-in brain storage budget of {model_cap(settings)} GiB exceeded")

def snapshot(root,data,settings,scan=False):
    root,data=Path(root),Path(data)
    result={"reserve_gib":reserve(settings),"model_cap_gib":model_cap(settings),"volumes":[],"folders":{}}
    for label,path in [("Application / built-in models",root),("User data / Studio",data)]:
        try:
            usage=shutil.disk_usage(existing_parent(path))
            result["volumes"].append({"label":label,"path":str(path),"free_gib":round(usage.free/GIB,1),"total_gib":round(usage.total/GIB,1),
                                      "low":not fits(usage.free,0,reserve(settings))})
        except OSError:
            result["volumes"].append({"label":label,"path":str(path),"free_gib":None,"total_gib":None,"low":True})
    if scan:
        for name,path in [("Built-in brains",root/"brain"),("Engine",root/"engine"),("Voice and other models",root/"models"),
                          ("Data and exports",data),("Backups",root/"backups")]:
            result["folders"][name]=round(directory_bytes(path)/GIB,2)
    return result
