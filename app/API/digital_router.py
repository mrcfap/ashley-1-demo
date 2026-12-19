"""Multi-user digital task workflow. External writes remain user-controlled."""
from contextlib import contextmanager
import os
import hashlib
import json
import sqlite3
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

router = APIRouter(prefix='/action/digital', tags=['Agente digital'])
DB = Path(os.getenv('ASHLEY_DIGITAL_DB', str(Path(__file__).resolve().parents[2] / 'data' / 'digital_tasks.sqlite3')))

class TaskInput(BaseModel):
    objetivo: str = Field(min_length=3, max_length=1000)
    url: str = Field(min_length=12, max_length=2048)

class Consent(BaseModel):
    confirmar: bool


def owner(request):
    account = getattr(request.state, 'account', None)
    if not account or account.get('age_group') != 'adult':
        raise HTTPException(403, 'Conta adulta autenticada necessária.')
    return str(account['user_id'])


class PostgresTasks:
    def __init__(self, conn):
        self.conn = conn

    def execute(self, sql, params=()):
        return self.conn.execute(sql.replace('?', '%s').replace(' tasks ', ' ashley_private.digital_tasks ').replace(' digital_receipts ', ' ashley_private.digital_receipts '), params)


@contextmanager
def connect():
    url = os.getenv('DATABASE_URL')
    if url:
        import psycopg
        from psycopg.rows import dict_row
        with psycopg.connect(url, connect_timeout=10, row_factory=dict_row) as db:
            db.execute('CREATE SCHEMA IF NOT EXISTS ashley_private')
            db.execute('CREATE TABLE IF NOT EXISTS ashley_private.digital_tasks (id TEXT PRIMARY KEY, owner TEXT NOT NULL, objetivo TEXT NOT NULL, url TEXT NOT NULL, status TEXT NOT NULL, created BIGINT NOT NULL)')
            db.execute('ALTER TABLE ashley_private.digital_tasks ENABLE ROW LEVEL SECURITY')
            db.execute('CREATE INDEX IF NOT EXISTS digital_tasks_owner_created ON ashley_private.digital_tasks (owner, created DESC)')
            db.execute('CREATE TABLE IF NOT EXISTS ashley_private.digital_receipts (task_id TEXT PRIMARY KEY, owner TEXT NOT NULL, digest TEXT NOT NULL, observed BIGINT NOT NULL, status_http INTEGER)')
            db.execute('ALTER TABLE ashley_private.digital_receipts ENABLE ROW LEVEL SECURITY')
            yield PostgresTasks(db)
        return
    if os.getenv('RENDER'):
        raise HTTPException(503, 'Banco persistente não configurado.')
    DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute('CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, owner TEXT NOT NULL, objetivo TEXT NOT NULL, url TEXT NOT NULL, status TEXT NOT NULL, created INTEGER NOT NULL)')
            db.execute("CREATE TABLE IF NOT EXISTS digital_receipts (task_id TEXT PRIMARY KEY, owner TEXT NOT NULL, digest TEXT NOT NULL, observed INTEGER NOT NULL, status_http INTEGER)")
            yield db
    finally:
        db.close()


def public_url(url):
    try:
        p = urlsplit(url)
        if p.scheme != 'https' or not p.hostname or p.username or p.password or p.port not in (None,443) or any(c.isspace() or ord(c)<32 for c in url) or '\\' in url:
            raise ValueError()
    except ValueError:
        raise HTTPException(422, 'Informe um endereço HTTPS válido, sem credenciais.')
    return url


def get(db, uid, task_id):
    row = db.execute('SELECT id, objetivo, url, status, created FROM tasks WHERE owner=? AND id=?', (uid,task_id)).fetchone()
    if row is None:
        raise HTTPException(404, 'Tarefa não encontrada.')
    return dict(row)


@router.post('/tasks', status_code=201)
def create(data: TaskInput, request: Request):
    uid = owner(request)
    if len(data.objetivo.strip()) < 3:
        raise HTTPException(422, "Informe o objetivo da tarefa.")
    url = public_url(data.url)
    task_id = uuid.uuid4().hex
    with connect() as db:
        db.execute('INSERT INTO tasks (id, owner, objetivo, url, status, created) VALUES (?,?,?,?,?,?)', (task_id,uid,data.objetivo.strip(),url,'aguardando_autorizacao',int(time.time())))
        return get(db,uid,task_id)


@router.get('/capabilities')
def capabilities(request: Request):
    owner(request)
    domains = [d.strip() for d in os.getenv("ASHLEY_BROWSER_ALLOWED_DOMAINS", "").split(",") if d.strip()]
    return {"consulta_configurada": bool(domains),
            "modo": "supervisionado", "envio_externo": False,
            "armazenamento": "postgresql" if os.getenv("DATABASE_URL") else "local",
            "consulta_requer_autorizacao": True, "dominios_autorizados": len(domains)}


@router.get('/tasks/{task_id}/plan')
def task_plan(task_id: str, request: Request):
    uid = owner(request)
    with connect() as db:
        task = get(db, uid, task_id)
    return {"objetivo": task["objetivo"], "status": task["status"],
            "etapas": [
                {"titulo": "Objetivo e site registrados", "estado": "concluido"},
                {"titulo": "Consultar página com autorização", "estado": "concluido" if task["status"] == "consultado" else "opcional"},
                {"titulo": "Revisar informações e abrir site", "estado": "concluido" if task["status"] in ("encaminhado", "concluido_manual") else "pendente"},
                {"titulo": "Confirmar conclusão pelo usuário", "estado": "concluido" if task["status"] == "concluido_manual" else "pendente"},
            ], "envio_externo": False}


@router.post('/tasks/{task_id}/complete')
def complete(task_id: str, data: Consent, request: Request):
    uid = owner(request)
    if not data.confirmar:
        raise HTTPException(400, "Confirme a conclusão manual.")
    with connect() as db:
        get(db, uid, task_id)
        changed = db.execute("UPDATE tasks SET status='concluido_manual' WHERE owner=? AND id=? AND status='encaminhado'", (uid, task_id))
        if changed.rowcount != 1:
            raise HTTPException(409, "Abra o site antes de confirmar a conclusão.")
        return get(db, uid, task_id)


@router.get('/tasks')
def list_tasks(request: Request):
    uid = owner(request)
    with connect() as db:
        return [dict(r) for r in db.execute('SELECT id, objetivo, url, status, created FROM tasks WHERE owner=? ORDER BY created DESC LIMIT 100',(uid,))]


@router.post('/tasks/{task_id}/inspect')
async def inspect(task_id: str, data: Consent, request: Request):
    uid = owner(request)
    if not data.confirmar:
        raise HTTPException(400,'Autorize a consulta ao site.')
    with connect() as db:
        task = get(db,uid,task_id)
        if task['status'] not in ('aguardando_autorizacao','consultado'):
            raise HTTPException(409,'Tarefa encerrada.')
    from app.services.navegacao_segura import consultar_pagina
    try:
        result = await consultar_pagina(task['url'])
    except (ValueError, OSError):
        raise HTTPException(400,'Site não permitido pela política de navegação.')
    except Exception:
        raise HTTPException(503,'Navegador ou site indisponível.')
    with connect() as db:
        changed = db.execute("UPDATE tasks SET status='consultado' WHERE owner=? AND id=? AND status IN ('aguardando_autorizacao','consultado')",(uid,task_id))
        if changed.rowcount != 1:
            raise HTTPException(409, 'A tarefa mudou durante a consulta.')
        receipt = {'task_id': task_id, 'digest': hashlib.sha256(json.dumps(result, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest(), 'observed': int(time.time()), 'status_http': result.get('status_http')}
        db.execute("INSERT INTO digital_receipts AS receipts (task_id, owner, digest, observed, status_http) VALUES (?,?,?,?,?) ON CONFLICT(task_id) DO UPDATE SET digest=excluded.digest, observed=excluded.observed, status_http=excluded.status_http WHERE receipts.owner=excluded.owner", (task_id, uid, receipt["digest"], receipt["observed"], receipt["status_http"]))
    return {'consulta':result,'envio_externo':False,'comprovante':receipt}


@router.get('/tasks/{task_id}/receipt')
def receipt(task_id: str, request: Request):
    uid = owner(request)
    with connect() as db:
        get(db,uid,task_id)
        row = db.execute('SELECT task_id, digest, observed, status_http FROM digital_receipts WHERE owner=? AND task_id=?',(uid,task_id)).fetchone()
        if row is None:
            raise HTTPException(404, 'Consulta ainda não comprovada.')
        return dict(row)


@router.post('/tasks/{task_id}/handoff')
def handoff(task_id: str, data: Consent, request: Request):
    uid = owner(request)
    if not data.confirmar:
        raise HTTPException(400,'Confirme a abertura do site.')
    with connect() as db:
        task = get(db,uid,task_id)
        if task['status'] in ('cancelado', 'concluido_manual'):
            raise HTTPException(409,'Tarefa encerrada.')
        db.execute("UPDATE tasks SET status='encaminhado' WHERE owner=? AND id=?",(uid,task_id))
    return {'url':task['url'],'status':'encaminhado','envio_externo':False}


@router.delete('/tasks/{task_id}')
def cancel(task_id: str, request: Request):
    uid = owner(request)
    with connect() as db:
        get(db,uid,task_id)
        db.execute('DELETE FROM digital_receipts WHERE owner=? AND task_id=?',(uid,task_id))
        db.execute('DELETE FROM tasks WHERE owner=? AND id=?',(uid,task_id))
    return {'apagado':True}
