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
            c.execute("""CREATE TABLE IF NOT EXISTS echo_profiles(
                id TEXT PRIMARY KEY, payload TEXT NOT NULL, tier TEXT NOT NULL,
                interval_seconds INTEGER NOT NULL, next_due REAL NOT NULL,
                enabled INTEGER NOT NULL, last_job TEXT, memory TEXT NOT NULL DEFAULT '')""")
            c.execute("CREATE INDEX IF NOT EXISTS jobs_status_due ON jobs(status,due)")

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

    def create_profile(self, payload, tier, interval_minutes, due, memory=""):
        if tier not in {'light','render','fast','normal','heavy'}:
            raise ValueError('Invalid tier')
        if not 15 <= interval_minutes <= 525600 or len(memory) > 2000:
            raise ValueError('Invalid schedule or memory')
        ident = uuid.uuid4().hex
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT count(*) FROM echo_profiles').fetchone()[0] >= 30:
                raise ValueError('Maximum 30 Echo profiles')
            c.execute('INSERT INTO echo_profiles VALUES(?,?,?,?,?,?,?,?)',
                      (ident,json.dumps(payload),tier,interval_minutes*60,due,1,None,memory))
        return ident

    def profiles(self):
        with self.db() as c:
            return [dict(r) for r in c.execute(
                """SELECT p.*, j.status AS last_status FROM echo_profiles p
                   LEFT JOIN jobs j ON j.id=p.last_job ORDER BY p.next_due,p.id""")]

    def configure_profile(self, ident, action, memory=None):
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            p = c.execute('SELECT * FROM echo_profiles WHERE id=?',(ident,)).fetchone()
            if p is None:
                raise ValueError('Echo not found')
            if action in ('pause','delete'):
                # Do not cancel an in-flight operation. A paused queued occurrence will not start.
                if p['last_job']:
                    c.execute("UPDATE jobs SET status='cancelled' WHERE id=? AND status='queued'",(p['last_job'],))
                if action == 'delete':
                    c.execute('DELETE FROM echo_profiles WHERE id=?',(ident,))
                else:
                    c.execute('UPDATE echo_profiles SET enabled=0 WHERE id=?',(ident,))
            elif action in ('resume','run_now'):
                last = c.execute('SELECT status FROM jobs WHERE id=?',(p['last_job'],)).fetchone()
                if last and last['status']=='review':
                    c.execute('UPDATE echo_profiles SET last_job=NULL WHERE id=?',(ident,))
                c.execute('UPDATE echo_profiles SET enabled=1,next_due=? WHERE id=?',
                          (time.time() if action=='run_now' else time.time()+p['interval_seconds'],ident))
            elif action=='memory':
                if not isinstance(memory,str) or len(memory)>2000:
                    raise ValueError('Memory must be text, at most 2000 characters')
                c.execute('UPDATE echo_profiles SET memory=? WHERE id=?',(memory,ident))
            else:
                raise ValueError('Unknown action')

    def schedule_profiles(self, now=None):
        """Create at most one outstanding occurrence per Echo, in a single transaction.
        Missed intervals are coalesced. Review states pause the profile instead of retrying.
        """
        now=time.time() if now is None else now
        created=0
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            pending=c.execute("SELECT count(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0]
            profiles=c.execute("""SELECT p.*,j.status AS last_status,j.result AS last_result
                FROM echo_profiles p LEFT JOIN jobs j ON j.id=p.last_job WHERE p.enabled=1
                ORDER BY p.next_due,p.id""").fetchall()
            for p in profiles:
                if p['last_status']=='review':
                    c.execute('UPDATE echo_profiles SET enabled=0 WHERE id=?',(p['id'],))
                    continue
                if p['next_due']>now or p['last_status'] in ('queued','running') or pending>=100:
                    continue
                payload=json.loads(p['payload'])
                payload.update(echo_id=p['id'],echo_memory=p['memory'])
                if p['last_status']=='done' and p['last_result'] and payload.get('kind')=='draft':
                    previous=json.loads(p['last_result'])
                    payload['echo_previous']=str(previous.get('message',''))[:1000] if not previous.get('file') else ''
                jid=uuid.uuid4().hex
                c.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?)',
                          (jid,json.dumps(payload),p['tier'],'queued',now,None,None))
                c.execute('UPDATE echo_profiles SET last_job=?,next_due=? WHERE id=?',
                          (jid,now+p['interval_seconds'],p['id']))
                pending+=1
                created+=1
        return created

    def claim(self, guard: GameGuard, resources: Resources, lease_seconds=300, admit=None):
        if lease_seconds <= 0: raise ValueError('Invalid lease')
        now = time.time()
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            # An expired execution needs review, not an automatic retry of a possibly completed action.
            c.execute("UPDATE jobs SET status='review' WHERE status='running' AND lease<=?",(now,))
            if c.execute("SELECT 1 FROM jobs WHERE status='running'").fetchone(): return None
            for row in c.execute("SELECT * FROM jobs WHERE status='queued' AND due<=? ORDER BY due,id",(now,)).fetchall():
                if (admit is None or admit(json.loads(row['payload']))) and guard.decide(row['tier'],resources).allowed:
                    c.execute("UPDATE jobs SET status='running',lease=? WHERE id=?",(now+lease_seconds,row['id']))
                    return {'id':row['id'],'tier':row['tier'],'payload':json.loads(row['payload'])}
        return None

    def claim_render(self, job_id, lease_seconds=600):
        """Claim an explicitly requested, one-time CPU render without starting AI."""
        now = time.time()
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("UPDATE jobs SET status='review' WHERE status='running' AND lease<=?", (now,))
            if c.execute("SELECT 1 FROM jobs WHERE status='running'").fetchone():
                return None
            row = c.execute("SELECT * FROM jobs WHERE id=? AND status='queued' AND tier='render' AND due<=?", (job_id, now)).fetchone()
            if not row:
                return None
            payload = json.loads(row["payload"])
            if payload.get("kind") != "studio" or payload.get("echo_id"):
                return None
            c.execute("UPDATE jobs SET status='running',lease=? WHERE id=?", (now+lease_seconds,job_id))
            return {"id":job_id,"tier":"render","payload":payload}

    def finish(self, job_id, result, success=True):
        with self.db() as c:
            changed=c.execute("UPDATE jobs SET status=?,result=?,lease=NULL WHERE id=? AND status='running' AND lease>?",('done' if success else 'review',json.dumps(result),job_id,time.time())).rowcount
            if changed!=1: raise ValueError('Job is not currently leased')

    def defer(self, job_id, seconds=60):
        with self.db() as c:
            job=c.execute("SELECT payload FROM jobs WHERE id=? AND status='running'",(job_id,)).fetchone()
            if not job: return
            profile=json.loads(job["payload"]).get("echo_id")
            if profile:
                row=c.execute("SELECT enabled FROM echo_profiles WHERE id=?",(profile,)).fetchone()
                if not row or not row["enabled"]:
                    c.execute("UPDATE jobs SET status='cancelled',lease=NULL WHERE id=?",(job_id,))
                    return
            c.execute("UPDATE jobs SET status='queued',due=?,lease=NULL WHERE id=? AND status='running'", (time.time()+seconds,job_id))

    def cancel(self, job_id):
        with self.db() as c:
            return c.execute("UPDATE jobs SET status='cancelled' WHERE id=? AND status='queued'", (job_id,)).rowcount == 1

    def pending_count(self):
        with self.db() as c:
            return c.execute("SELECT count(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0]

    def has_due_ai(self):
        with self.db() as c:
            return bool(c.execute("SELECT 1 FROM jobs WHERE status='queued' AND due<=? AND tier IN ('fast','normal','heavy') LIMIT 1",(time.time(),)).fetchone())

    def counts(self):
        with self.db() as c:
            return {r[0]:r[1] for r in c.execute("SELECT status,count(*) FROM jobs GROUP BY status")}

    def get(self, job_id):
        with self.db() as c:
            row=c.execute("SELECT * FROM jobs WHERE id=?",(job_id,)).fetchone()
            return dict(row) if row else None

    def recent(self, limit=100):
        # Active jobs must remain visible even after a long recurring history.
        with self.db() as c:
            rows=c.execute("""SELECT * FROM jobs ORDER BY CASE WHEN status IN ('queued','running') THEN 0 ELSE 1 END,
                due DESC,id DESC LIMIT ?""",(max(1,min(limit,200)),)).fetchall()
            return sorted((dict(r) for r in rows),key=lambda r:(r["due"],r["id"]))

    def list(self):
        with self.db() as c: return [dict(r) for r in c.execute('SELECT * FROM jobs ORDER BY due,id')]
