"""Multi-user digital task workflow. External writes remain user-controlled."""
from contextlib import contextmanager
import os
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
        return self.conn.execute(sql.replace('?', '%s').replace(' tasks ', ' ashley_private.digital_tasks '), params)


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
    url = public_url(data.url)
    task_id = uuid.uuid4().hex
    with connect() as db:
        db.execute('INSERT INTO tasks (id, owner, objetivo, url, status, created) VALUES (?,?,?,?,?,?)', (task_id,uid,data.objetivo,url,'aguardando_autorizacao',int(time.time())))
        return get(db,uid,task_id)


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
        db.execute("UPDATE tasks SET status='consultado' WHERE owner=? AND id=? AND status IN ('aguardando_autorizacao','consultado')",(uid,task_id))
    return {'consulta':result,'envio_externo':False}


@router.post('/tasks/{task_id}/handoff')
def handoff(task_id: str, data: Consent, request: Request):
    uid = owner(request)
    if not data.confirmar:
        raise HTTPException(400,'Confirme a abertura do site.')
    with connect() as db:
        task = get(db,uid,task_id)
        if task['status'] == 'cancelado':
            raise HTTPException(409,'Tarefa cancelada.')
        db.execute("UPDATE tasks SET status='encaminhado' WHERE owner=? AND id=?",(uid,task_id))
    return {'url':task['url'],'status':'encaminhado','envio_externo':False}


@router.delete('/tasks/{task_id}')
def cancel(task_id: str, request: Request):
    uid = owner(request)
    with connect() as db:
        get(db,uid,task_id)
        db.execute('DELETE FROM tasks WHERE owner=? AND id=?',(uid,task_id))
    return {'apagado':True}
