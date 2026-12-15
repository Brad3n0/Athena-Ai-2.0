"""Durable, user-managed learning paths; no background inference or invented progress."""
import threading
from . import store

_lock = threading.RLock()

def _file():
    return store.DATA_DIR / "learning_paths.json"

def paths():
    with _lock:
        return store._read(_file(), [])

def create(title, lessons):
    title = title.strip() if isinstance(title, str) else ""
    if not title or len(title)>120 or not isinstance(lessons,list) or not 1<=len(lessons)<=30:
        raise ValueError("Enter a title and 1–30 lessons.")
    if any(not isinstance(x,str) or not x.strip() or len(x)>240 for x in lessons):
        raise ValueError("Each lesson needs a title of up to 240 characters.")
    with _lock:
        items=paths()
        if len(items)>=50:
            raise ValueError("Maximum 50 learning paths.")
        item={"id":store.new_id(),"title":title,"lessons":[{"title":x.strip(),"done":False} for x in lessons]}
        items.append(item)
        store._write(_file(),items)
        return item

def update(ident, index=None, done=None, delete=False):
    with _lock:
        items=paths()
        path=next((x for x in items if x["id"]==ident),None)
        if path is None:
            raise ValueError("Learning path not found.")
        if delete is True:
            items.remove(path)
        elif type(index) is int and 0<=index<len(path["lessons"]) and type(done) is bool:
            path["lessons"][index]["done"]=done
        else:
            raise ValueError("Choose a valid lesson and completion state.")
        store._write(_file(),items)
        return path
