import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from app.API import digital_router
from app.axiom_v95_v100 import core

@pytest.fixture
def storage(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.delenv('RENDER', raising=False)
    monkeypatch.setattr(core, 'DB_PATH', tmp_path/'records.db')
    monkeypatch.setattr(digital_router, 'DB', tmp_path/'digital.db')
    return tmp_path

def test_status_isolation_and_persistence(storage):
    row=core._record('1','passagem_turno',{'resumo':'Teste','pendencias':'Revisar','status':'pendente'})
    assert core.update_status('2','passagem_turno',row['id'],'resolvido',{'resolvido'}) is None
    assert core.update_status('1','passagem_turno',row['id'],'resolvido',{'resolvido'})['status']=='resolvido'
    assert core._items('1','passagem_turno')[0]['pendencias']=='Revisar'
    assert core._items('2','passagem_turno')==[]
    assert core._items('1','passagem_turno')[0]['status']=='resolvido'

def test_suggestion_cannot_be_reapproved(storage):
    row=core.proactive('1', {'consent':True,'context':'Contexto','suggested_action':'Melhorar'})
    assert core.proposal_review('1',row['id'],True)['executed'] is False
    with pytest.raises(ValueError):
        core.proposal_review('1',row['id'],False)

def test_no_ephemeral_render_fallback(storage, monkeypatch):
    monkeypatch.setenv('RENDER','true')
    with pytest.raises(RuntimeError):
        with core.connect(): pass

def test_postgres_query_adapter():
    from unittest.mock import Mock
    db=Mock()
    core._PostgresRecords(db).execute('SELECT * FROM records WHERE user_id=?',('1',))
    db.execute.assert_called_once_with('SELECT * FROM ashley_private.v100_records WHERE user_id=%s',('1',))

def test_digital_manual_completion_is_explicit(storage):
    app=FastAPI();app.include_router(digital_router.router)
    @app.middleware('http')
    async def identity(request:Request,call_next):
        request.state.account={'user_id':request.headers.get('x-user','1'),'age_group':'adult'}
        return await call_next(request)
    client=TestClient(app);base='/action/digital/tasks'
    task=client.post(base,json={'objetivo':'Consultar inscrição','url':'https://example.org'}).json();path=base+'/'+task['id']
    assert client.get(path+'/plan').json()['envio_externo'] is False
    assert client.post(path+'/complete',json={'confirmar':True}).status_code==409
    assert client.post(path+'/handoff',json={'confirmar':True}).status_code==200
    assert client.post(path+'/complete',json={'confirmar':False}).status_code==400
    assert client.post(path+'/complete',headers={'x-user':'2'},json={'confirmar':True}).status_code==404
    assert client.post(path+'/complete',json={'confirmar':True}).json()['status']=='concluido_manual'
    assert client.post(path+'/handoff',json={'confirmar':True}).status_code==409

def test_initiative_api_isolation(storage,monkeypatch):
    from importlib import import_module
    api=import_module('app.API.app')
    monkeypatch.setattr(api,'DB',str(storage/'legacy.db'))
    monkeypatch.setattr(api.ashley_auth,'identity',lambda token:int(token))
    monkeypatch.setattr(api.ashley_auth,'profile',lambda uid:{'age_group':'adult','access_ready':True})
    client=TestClient(api.app);h={'Authorization':'Bearer 1'};other={'Authorization':'Bearer 2'}
    base='/api/v1/iniciativa'
    shift=client.post(base+'/turnos',headers=h,json={'resumo':'Feito','pendencias':'Revisar'})
    alert=client.post(base+'/alertas',headers=h,json={'titulo':'Teste','descricao':'Revisar','prioridade':5})
    assert shift.status_code==201 and alert.status_code==201
    path=base+'/alertas/'+alert.json()['id']
    assert client.patch(path,headers=other,json={'status':'resolvido'}).status_code==404
    assert client.patch(path,headers=h,json={'status':'resolvido'}).status_code==200
    d=client.get(base+'/resumo',headers=h).json()
    assert d['contagem']['turnos_abertos']==1 and d['contagem']['alertas_abertos']==0
    assert client.get(base+'/resumo',headers=other).json()['turnos']==[]
