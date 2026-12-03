from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from pathlib import Path
from functools import lru_cache
from app.security import auth
from app.operations.continuous import ContinuousStore, free_fall
router=APIRouter(prefix='/cognitivo/continuo')
@lru_cache(maxsize=1)
def store(): return ContinuousStore(Path(__file__).resolve().parents[2]/'data'/'continuous.sqlite3')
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
