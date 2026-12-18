"""Bounded, opt-in cognitive utilities. No arbitrary execution or implicit learning."""
import math, re, sqlite3, time, json, uuid
from pathlib import Path
from contextlib import closing
from collections import Counter
from app.operations.causal_scenario import simulate

class ContinuousStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.executescript('''CREATE TABLE IF NOT EXISTS episodes(uid INTEGER, id TEXT PRIMARY KEY, subject TEXT, relation TEXT, object TEXT, created REAL);
            CREATE TABLE IF NOT EXISTS jobs(uid INTEGER, id TEXT PRIMARY KEY, payload TEXT, status TEXT, result TEXT, created REAL);
            CREATE TABLE IF NOT EXISTS watches(uid INTEGER, id TEXT PRIMARY KEY, metric TEXT, threshold REAL, active INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS alerts(uid INTEGER, id TEXT PRIMARY KEY, watch TEXT, value REAL, created REAL);
            CREATE TABLE IF NOT EXISTS decisions(uid INTEGER, id TEXT PRIMARY KEY, action TEXT, outcome TEXT, created REAL);''')
    def connect(self):
        db=sqlite3.connect(self.path, timeout=10)
        db.row_factory=sqlite3.Row
        return db
    def remember(self, uid, subject, relation, obj, consent):
        if not consent: raise ValueError('Consentimento necessário')
        if any(not isinstance(x,str) or not x.strip() or len(x)>500 for x in (subject,relation,obj)): raise ValueError('Fato inválido')
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT count(*) AS n FROM episodes WHERE uid=?',(uid,)).fetchone()['n']>=5000: raise ValueError('Limite de memória')
            ident=uuid.uuid4().hex
            db.execute('INSERT INTO episodes VALUES(?,?,?,?,?,?)',(uid,ident,subject,relation,obj,time.time()))
        return ident
    def recall(self, uid, query):
        def vec(s): return Counter(re.findall(r'\w+',s.casefold()))
        q=vec(query)
        def score(s):
            v=vec(s); return sum(q[k]*v[k] for k in q)/(math.sqrt(sum(x*x for x in q.values())*sum(x*x for x in v.values())) or 1)
        with closing(self.connect()) as db:
            rows=[dict(r) for r in db.execute('SELECT id,subject,relation,object,created FROM episodes WHERE uid=? ORDER BY created DESC LIMIT 5000',(uid,))]
        for r in rows: r['score']=score(' '.join(r[k] for k in ('subject','relation','object')))
        return sorted((r for r in rows if r['score']>0),key=lambda r:r['score'],reverse=True)[:10]
    def forget(self,uid,ident):
        with closing(self.connect()) as db, db: return db.execute('DELETE FROM episodes WHERE uid=? AND id=?',(uid,ident)).rowcount
    def enqueue(self,uid,payload):
        if len(json.dumps(payload))>30000: raise ValueError('Cenário grande demais')
        simulate(**payload)  # rejeita entradas inválidas antes de ocupar fila

        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute("SELECT count(*) AS n FROM jobs WHERE uid=? AND status='queued'",(uid,)).fetchone()['n']>=20: raise ValueError('Fila cheia')
            ident=uuid.uuid4().hex; db.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?)',(uid,ident,json.dumps(payload),'queued',None,time.time())); return ident
    def tick(self):
        # Transaction serializes workers; bounded deterministic computation only.
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created LIMIT 1").fetchone()
            if not row: return False
            try:
                result=simulate(**json.loads(row['payload'])); status='done'
            except (ValueError,TypeError,OverflowError,KeyError): result={'error':'invalid_scenario'}; status='failed'
            db.execute('UPDATE jobs SET status=?,result=? WHERE id=?',(status,json.dumps(result),row['id']))
            db.execute('INSERT INTO decisions VALUES(?,?,?,?,?)',(row['uid'],uuid.uuid4().hex,'causal_simulation',status,time.time()))
            return True
    def job(self,uid,ident):
        with closing(self.connect()) as db:
            r=db.execute('SELECT id,status,result FROM jobs WHERE uid=? AND id=?',(uid,ident)).fetchone()
            return dict(r) if r else None
    def watch(self,uid,metric,threshold):
        if metric not in ('latency_ms','error_rate','queue_depth') or not math.isfinite(threshold) or threshold<0: raise ValueError('Métrica inválida')
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT count(*) AS n FROM watches WHERE uid=?',(uid,)).fetchone()['n']>=1000: raise ValueError('Limite de monitoramento')
            ident=uuid.uuid4().hex; db.execute('INSERT INTO watches(uid,id,metric,threshold) VALUES(?,?,?,?)',(uid,ident,metric,threshold)); return ident
    def observe(self,uid,metric,value):
        if not math.isfinite(value) or value<0: raise ValueError('Valor inválido')
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE'); alerts=[]
            for r in db.execute('SELECT * FROM watches WHERE uid=? AND metric=?',(uid,metric)).fetchall():
                active=int(value>r['threshold'])
                if active and not r['active']:
                    ident=uuid.uuid4().hex; db.execute('INSERT INTO alerts VALUES(?,?,?,?,?)',(uid,ident,r['id'],value,time.time())); alerts.append(ident)
                db.execute('UPDATE watches SET active=? WHERE id=?',(active,r['id']))
            return alerts
    def alerts(self,uid):
        with closing(self.connect()) as db: return [dict(r) for r in db.execute('SELECT id,watch,value,created FROM alerts WHERE uid=? ORDER BY created DESC LIMIT 50',(uid,))]

def free_fall(seconds, gravity=9.80665):
    if not all(math.isfinite(v) and 0<=v<=1000 for v in (seconds,gravity)): raise ValueError('Parâmetros inválidos')
    return {'distance_m':gravity*seconds**2/2,'velocity_m_s':gravity*seconds,'assumptions':'repouso inicial, gravidade constante, sem resistência do ar'}
