"""Persistent jobs with per-account isolation, leases and checkpoint fencing."""
import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

TABLE = """CREATE TABLE IF NOT EXISTS continuum_jobs (
id TEXT PRIMARY KEY, owner TEXT NOT NULL, goal TEXT NOT NULL, context TEXT NOT NULL,
kind TEXT NOT NULL, sections INTEGER NOT NULL, status TEXT NOT NULL, stage INTEGER NOT NULL,
parts TEXT NOT NULL, lease TEXT NOT NULL, lease_until BIGINT NOT NULL,
attempts INTEGER NOT NULL, created BIGINT NOT NULL, updated BIGINT NOT NULL,
error TEXT NOT NULL, parent TEXT NOT NULL)"""


class JobError(Exception):
    pass


class Store:
    def __init__(self, path=None, url=None, clock=time.time):
        self.url = url if url is not None else os.getenv("DATABASE_URL", "")
        self.path = Path(path or os.getenv("CONTINUUM_LOCAL_DB", "data/continuum_jobs.sqlite3"))
        self.clock = clock
        if not self.url and os.getenv("RENDER") and path is None:
            raise JobError("Banco persistente não configurado.")

    @contextmanager
    def db(self, write=False):
        if self.url:
            import psycopg
            from psycopg.rows import dict_row
            with psycopg.connect(self.url, connect_timeout=10, row_factory=dict_row) as conn:
                conn.execute("CREATE SCHEMA IF NOT EXISTS ashley_private")
                conn.execute(TABLE.replace("continuum_jobs", "ashley_private.continuum_jobs"))
                conn.execute("ALTER TABLE ashley_private.continuum_jobs ENABLE ROW LEVEL SECURITY")
                conn.execute("CREATE TABLE IF NOT EXISTS ashley_private.continuum_worker (id INTEGER PRIMARY KEY, seen BIGINT NOT NULL)")
                conn.execute("ALTER TABLE ashley_private.continuum_worker ENABLE ROW LEVEL SECURITY")
                def query(sql, args=()):
                    return conn.execute(sql.replace("continuum_jobs", "ashley_private.continuum_jobs").replace("continuum_worker", "ashley_private.continuum_worker").replace("?", "%s"), args)
                yield query
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self.path, timeout=10)
            conn.row_factory = sqlite3.Row
            try:
                with conn:
                    if write:
                        conn.execute("BEGIN IMMEDIATE")
                    conn.execute(TABLE)
                    conn.execute("CREATE TABLE IF NOT EXISTS continuum_worker (id INTEGER PRIMARY KEY, seen BIGINT NOT NULL)")
                    yield conn.execute
            finally:
                conn.close()

    @staticmethod
    def public(row, details=False):
        d = dict(row)
        result = {k:d[k] for k in ("id","goal","kind","sections","status","stage","created","updated","error","parent")}
        result["total_stages"] = d["sections"] + 2
        if details:
            result["parts"] = json.loads(d["parts"])
        return result

    def create(self, owner, goal, context, kind, sections, parent=""):
        if kind not in {"text","document","spreadsheet","code","meeting","music","logistics"} or not 1 <= sections <= 12 or not 3 <= len(goal.strip()) <= 4000 or len(context)>30000:
            raise JobError("Escopo inválido.")
        now = int(self.clock()); ident = uuid.uuid4().hex
        with self.db(True) as q:
            if self.url:
                q("SELECT pg_advisory_xact_lock(hashtext(?))", (owner,))
            if q("SELECT COUNT(*) AS n FROM continuum_jobs WHERE owner=? AND status IN ('queued','running')", (owner,)).fetchone()["n"] >= 2:
                raise JobError("Limite de duas tarefas ativas por conta.")
            if q("SELECT COUNT(*) AS n FROM continuum_jobs WHERE owner=?", (owner,)).fetchone()["n"] >= 50:
                raise JobError("Limite de 50 tarefas; descarte e remova tarefas antigas.")
            q("INSERT INTO continuum_jobs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
              (ident,owner,goal.strip(),context,kind,sections,"queued",0,"[]","",0,0,now,now,"",parent))
        return self.get(owner, ident)

    def get(self, owner, ident):
        with self.db() as q:
            row = q("SELECT * FROM continuum_jobs WHERE owner=? AND id=?", (owner,ident)).fetchone()
        if row is None:
            raise JobError("Tarefa não encontrada.")
        return self.public(row, True)

    def list(self, owner):
        with self.db() as q:
            return [self.public(r) for r in q("SELECT * FROM continuum_jobs WHERE owner=? ORDER BY created DESC LIMIT 50",(owner,))]

    def beat(self):
        with self.db(True) as q:
            q("INSERT INTO continuum_worker (id,seen) VALUES (1,?) ON CONFLICT(id) DO UPDATE SET seen=excluded.seen", (int(self.clock()),))

    def worker_online(self):
        with self.db() as q:
            row=q("SELECT seen FROM continuum_worker WHERE id=1").fetchone()
        return bool(row and self.clock()-row["seen"] < 180)

    def claim(self):
        now=int(self.clock()); lease=uuid.uuid4().hex
        with self.db(True) as q:
            q("UPDATE continuum_jobs SET status='failed', error='Limite de tentativas excedido.', updated=? WHERE status='running' AND lease_until<=? AND attempts>=3", (now,now))
            sql="SELECT * FROM continuum_jobs WHERE (status='queued' OR (status='running' AND lease_until<=?)) AND attempts<3 ORDER BY updated ASC, created ASC LIMIT 1"
            if self.url: sql += " FOR UPDATE SKIP LOCKED"
            row=q(sql,(now,)).fetchone()
            if row is None: return None
            q("UPDATE continuum_jobs SET status='running',lease=?,lease_until=?,attempts=attempts+1,updated=? WHERE id=?", (lease,now+150,now,row["id"]))
            job=dict(row);job["lease"]=lease;job["attempts"]+=1
            job["parts"]=json.loads(job["parts"])
            return job

    def checkpoint(self, job, value):
        if not isinstance(value,str) or not value.strip() or len(value)>30000:
            raise JobError("Resultado vazio ou acima do limite.")
        parts=job["parts"]+[value]
        stage=job["stage"]+1
        status="review" if stage==job["sections"]+2 else "queued"
        with self.db(True) as q:
            return q("UPDATE continuum_jobs SET parts=?,stage=?,status=?,lease='',lease_until=0,attempts=0,updated=?,error='' WHERE id=? AND status='running' AND lease=? AND stage=?",
              (json.dumps(parts,ensure_ascii=False),stage,status,int(self.clock()),job["id"],job["lease"],job["stage"])).rowcount==1

    def fail(self, job):
        status="failed" if job["attempts"]>=3 else "queued"
        with self.db(True) as q:
            q("UPDATE continuum_jobs SET status=?,lease='',lease_until=0,updated=?,error='Falha na etapa; verifique provedor e limites.' WHERE id=? AND status='running' AND lease=?",
              (status,int(self.clock()),job["id"],job["lease"]))

    def decide(self, owner, ident, action):
        allowed={"approve":("review","approved"),"discard":("review","discarded"),"cancel":("queued","cancelled")}
        with self.db(True) as q:
            row=q("SELECT * FROM continuum_jobs WHERE owner=? AND id=?", (owner,ident)).fetchone()
            if row is None: raise JobError("Tarefa não encontrada.")
            if action=="delete" and row["status"] in {"discarded","cancelled","failed"}:
                q("DELETE FROM continuum_jobs WHERE owner=? AND id=? AND status=?", (owner,ident,row["status"]))
                return {"deleted":True}
            if action=="redo" and row["status"] in {"review","approved","discarded","failed"}:
                retry=dict(row)
            else:
                retry=None
                pair=allowed.get(action)
                if action=="cancel" and row["status"]=="running": pair=("running","cancelled")
                if not pair or row["status"]!=pair[0]:
                    raise JobError("Transição não permitida.")
                if q("UPDATE continuum_jobs SET status=?,lease='',lease_until=0,updated=? WHERE owner=? AND id=? AND status=?",
                     (pair[1],int(self.clock()),owner,ident,pair[0])).rowcount!=1: raise JobError("Estado alterado; atualize a página.")
        if retry is not None:
            return self.create(owner,retry["goal"],retry["context"],retry["kind"],retry["sections"],ident)
        return self.get(owner,ident)
