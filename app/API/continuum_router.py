from typing import Literal
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from app.continuum.durable import Store, JobError

router=APIRouter(prefix="/continuum",tags=["CONTINUUM"])

class Task(BaseModel):
    goal:str=Field(min_length=3,max_length=4000)
    context:str=Field(default="",max_length=30000)
    kind:Literal["text","document","spreadsheet","code","meeting","music","logistics"]="document"
    sections:int=Field(default=3,ge=1,le=12)
    confirm:bool=False

def user(request):
    a=getattr(request.state,"account",None)
    if not a or a.get("age_group")!="adult": raise HTTPException(403,"Conta adulta autenticada necessária.")
    return str(a["user_id"])

def call(fn):
    try: return fn()
    except JobError as e: raise HTTPException(409,str(e)) from None
    except Exception: raise HTTPException(503,"CONTINUUM temporariamente indisponível.") from None

@router.get("/status")
def status(request:Request):
    user(request)
    return call(lambda:{"worker_online":Store().worker_online(),"sandbox":"logical_data_only","external_actions":False,"generated_code_execution":False})

@router.post("/tasks",status_code=201)
def create(data:Task,request:Request):
    uid=user(request)
    if not data.confirm: raise HTTPException(422,"Confirme o escopo e o consumo de chamadas ao modelo.")
    return call(lambda:Store().create(uid,data.goal,data.context,data.kind,data.sections))

@router.get("/tasks")
def items(request:Request):
    uid=user(request)
    return call(lambda:Store().list(uid))

@router.get("/tasks/{ident}")
def detail(ident:str,request:Request):
    uid=user(request)
    return call(lambda:Store().get(uid,ident))

@router.post("/tasks/{ident}/{action}")
def decide(ident:str,action:Literal["approve","discard","cancel","redo","delete"],request:Request):
    uid=user(request)
    return call(lambda:Store().decide(uid,ident,action))

@router.get("/tasks/{ident}/download")
def download(ident:str,request:Request,format:Literal["md","docx","xlsx"]="md"):
    uid=user(request)
    job=call(lambda:Store().get(uid,ident))
    if job["status"] not in {"review","approved"}: raise HTTPException(409,"Resultado ainda não disponível.")
    if format=="docx":
        from app.continuum.exports import docx
        body=call(lambda:docx(job))
        return Response(body,media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",headers={"Content-Disposition":"attachment; filename=continuum-"+ident+".docx"})
    if format=="xlsx":
        if job["kind"]!="spreadsheet": raise HTTPException(422,"Formato disponível apenas para planilhas.")
        from app.continuum.exports import xlsx
        body=call(lambda:xlsx(job))
        return Response(body,media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",headers={"Content-Disposition":"attachment; filename=continuum-"+ident+".xlsx"})
    parts=job["parts"]
    text="# "+job["goal"]+"\n\n"+"\n\n".join("## Parte "+str(i)+"\n\n"+part for i,part in enumerate(parts[1:-1],1))+"\n\n## Revisão\n\n"+parts[-1]
    return Response(text,media_type="text/plain; charset=utf-8",headers={"Content-Disposition":"attachment; filename=continuum-"+job["id"]+".md","X-Content-Type-Options":"nosniff"})
