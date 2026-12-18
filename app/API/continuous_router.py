"""Utilidades cognitivas opt-in e processamento local de cenários limitados."""
import asyncio
import logging
import os
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from pathlib import Path
from functools import lru_cache
from app.security import auth
from app.operations.continuous import ContinuousStore, free_fall
router=APIRouter(prefix='/cognitivo/continuo')
def continuous_enabled():
    persistent = bool(os.getenv('DATABASE_URL') or os.getenv('ASHLEY_CONTINUOUS_DB'))
    default = '1' if not os.getenv('RENDER') or persistent else '0'
    return os.getenv('ASHLEY_CONTINUOUS_ENABLED', default) == '1' and (
        not os.getenv('RENDER') or persistent
    )

@lru_cache(maxsize=4)
def _store(path):
    return ContinuousStore(Path(path))

@lru_cache(maxsize=2)
def _postgres_store(url):
    from app.operations.postgres_continuous import PostgresContinuousStore
    return PostgresContinuousStore(url)

def store():
    if not continuous_enabled():
        raise HTTPException(503, 'Motor contínuo desativado ou sem armazenamento persistente configurado.')
    if os.getenv('DATABASE_URL'):
        return _postgres_store(os.environ['DATABASE_URL'])
    return _store(os.getenv('ASHLEY_CONTINUOUS_DB') or str(Path(__file__).resolve().parents[2]/'data'/'continuous.sqlite3'))

async def process_pending():
    """Somente simulações previamente solicitadas; nenhuma ferramenta externa."""
    log = logging.getLogger('ashley.continuous')
    ready = False
    while True:
        try:
            backend = store()
            if not ready:
                if hasattr(backend, 'ping'):
                    await asyncio.to_thread(backend.ping)
                log.warning('CONTINUOUS_STORAGE_READY backend=%s', 'postgres' if hasattr(backend, 'ping') else 'sqlite')
                ready = True
            processed = await asyncio.to_thread(backend.tick)
            await asyncio.sleep(0.25 if processed else (20 if os.getenv('RENDER') else 2))
        except Exception as exc:
            if ready:
                log.warning('CONTINUOUS_STORAGE_UNAVAILABLE type=%s', type(exc).__name__)
            else:
                log.warning('CONTINUOUS_STORAGE_WAIT type=%s', type(exc).__name__)
            ready = False
            await asyncio.sleep(30)

@router.get('/status')
def status(authorization:str=Header(default='')):
    uid(authorization)
    backend = store()
    if hasattr(backend, 'ping'):
        backend.ping()
    return {'enabled': True, 'storage': 'postgres' if hasattr(backend, 'ping') else 'sqlite',
            'storage_checked': True, 'worker_scope': 'bounded_scenarios_only',
            'always_on_guaranteed': False}

def uid(token): return int(auth.identity(token.removeprefix('Bearer ').strip()))
def checked(fn,*args):
    try: return fn(*args)
    except ValueError as e: raise HTTPException(422,str(e)) from e
class Fact(BaseModel):
    subject:str=Field(max_length=500)
    relation:str=Field(max_length=500)
    object:str=Field(max_length=500)
    consent:bool=False
class Scenario(BaseModel):
    baseline:dict[str,float]
    edges:list[tuple[str,str,float]]=Field(max_length=500)
    interventions:dict[str,float]
class Watch(BaseModel):
    metric:str
    threshold:float
class Observation(BaseModel):
    metric:str
    value:float
@router.post('/memory')
def remember(data:Fact,authorization:str=Header(default='')):
    return {'id':checked(store().remember,uid(authorization),data.subject,data.relation,data.object,data.consent)}
@router.get('/memory')
def recall(q:str,authorization:str=Header(default='')): return checked(store().recall,uid(authorization),q[:2000])
@router.delete('/memory/{ident}')
def forget(ident:str,authorization:str=Header(default='')): return {'deleted':store().forget(uid(authorization),ident)}
@router.post('/scenario')
def scenario(data:Scenario,authorization:str=Header(default='')): return {'id':checked(store().enqueue,uid(authorization),data.model_dump())}
@router.get('/scenario/{ident}')
def job(ident:str,authorization:str=Header(default='')):
    result=store().job(uid(authorization),ident)
    if result is None: raise HTTPException(404)
    return result
@router.post('/watch')
def watch(data:Watch,authorization:str=Header(default='')): return {'id':checked(store().watch,uid(authorization),data.metric,data.threshold)}
@router.post('/observe')
def observe(data:Observation,authorization:str=Header(default='')): return {'alerts':checked(store().observe,uid(authorization),data.metric,data.value)}
@router.get('/alerts')
def alerts(authorization:str=Header(default='')): return store().alerts(uid(authorization))
@router.get('/physics/free-fall')
def physics(seconds:float,authorization:str=Header(default='')):
    uid(authorization); return checked(free_fall,seconds)
