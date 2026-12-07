"""Resource-aware scheduling primitives for Athena 2.0; no automatic PC actions."""
from dataclasses import dataclass
from contextlib import contextmanager
from pathlib import Path
import sqlite3
import json
import time
import uuid

@dataclass(frozen=True)
class Resources:
    gaming: bool = False
    voice_call: bool = False
    cpu_percent: float = 0
    ram_percent: float = 0
    free_vram_gb: float | None = None

@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str
    model_tier: str | None = None

class GameGuard:
    """Conservative admission control. Integrator supplies measured resource state."""
    def decide(self, task: str, state: Resources) -> Decision:
        if task not in {'light', 'render', 'fast', 'normal', 'heavy'}:
            raise ValueError('Unknown task tier')
        if task == 'light':
            return Decision(True, 'No model required')
        if state.gaming or state.voice_call:
            return Decision(False, 'Deferred to protect gaming or voice calls')
        if state.cpu_percent >= 75 or state.ram_percent >= 80:
            return Decision(False, 'System load is high')
        if task == 'render':
            return Decision(True, 'CPU-only document generation')
        need = {'fast': 6, 'normal': 10, 'heavy': 15}[task]
        if state.free_vram_gb is None or state.free_vram_gb < need:
            return Decision(False, 'Insufficient or unknown free VRAM')
        return Decision(True, 'Resource budget available', task)

class EchoQueue:
    """Local durable queue. Jobs are data, never automatically executed by this module."""
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as c:
            c.execute('''CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, payload TEXT NOT NULL,
              tier TEXT NOT NULL, status TEXT NOT NULL, due REAL NOT NULL, lease REAL, result TEXT)''')

    @contextmanager
    def db(self):
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        try:
            with c:
                yield c
        finally:
            c.close()

    def add(self, payload: dict, tier='normal', due=None):
        if tier not in {'light','render','fast','normal','heavy'}: raise ValueError('Invalid tier')
        job = uuid.uuid4().hex
        with self.db() as c:
            c.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?)', (job,json.dumps(payload),tier,'queued',time.time() if due is None else due,None,None))
        return job

    def claim(self, guard: GameGuard, resources: Resources, lease_seconds=300):
        if lease_seconds <= 0: raise ValueError('Invalid lease')
        now = time.time()
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            # An expired execution needs review, not an automatic retry of a possibly completed action.
            c.execute("UPDATE jobs SET status='review' WHERE status='running' AND lease<=?",(now,))
            if c.execute("SELECT 1 FROM jobs WHERE status='running'").fetchone(): return None
            for row in c.execute("SELECT * FROM jobs WHERE status='queued' AND due<=? ORDER BY due,id",(now,)).fetchall():
                if guard.decide(row['tier'],resources).allowed:
                    c.execute("UPDATE jobs SET status='running',lease=? WHERE id=?",(now+lease_seconds,row['id']))
                    return {'id':row['id'],'tier':row['tier'],'payload':json.loads(row['payload'])}
        return None

    def finish(self, job_id, result, success=True):
        with self.db() as c:
            changed=c.execute("UPDATE jobs SET status=?,result=?,lease=NULL WHERE id=? AND status='running' AND lease>?",('done' if success else 'review',json.dumps(result),job_id,time.time())).rowcount
            if changed!=1: raise ValueError('Job is not currently leased')

    def defer(self, job_id, seconds=60):
        with self.db() as c:
            c.execute("UPDATE jobs SET status='queued',due=?,lease=NULL WHERE id=? AND status='running'", (time.time()+seconds,job_id))

    def cancel(self, job_id):
        with self.db() as c:
            return c.execute("UPDATE jobs SET status='cancelled' WHERE id=? AND status='queued'", (job_id,)).rowcount == 1

    def list(self):
        with self.db() as c: return [dict(r) for r in c.execute('SELECT * FROM jobs ORDER BY due,id')]
