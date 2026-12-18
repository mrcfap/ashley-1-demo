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
    # Render não oferece persistência SQLite por padrão: requer configuração explícita.
    default = '0' if os.getenv('RENDER') else '1'
    return os.getenv('ASHLEY_CONTINUOUS_ENABLED', default) == '1' and (
        not os.getenv('RENDER') or bool(os.getenv('ASHLEY_CONTINUOUS_DB'))
    )

@lru_cache(maxsize=4)
def _store(path):
    return ContinuousStore(Path(path))

def store():
    if not continuous_enabled():
        raise HTTPException(503, 'Motor contínuo desativado ou sem armazenamento persistente configurado.')
    return _store(os.getenv('ASHLEY_CONTINUOUS_DB') or str(Path(__file__).resolve().parents[2]/'data'/'continuous.sqlite3'))

async def process_pending():
    """Autonomia limitada: calcula simulações previamente solicitadas; nunca opera serviços externos."""
    while True:
        try:
            processed = await asyncio.to_thread(lambda: store().tick())
        except Exception:
            logging.getLogger('ashley.continuous').exception('Falha no processamento de cenário')
            processed = False
        await asyncio.sleep(0.25 if processed else 2)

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
