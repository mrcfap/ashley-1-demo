"""Regression coverage — authorized autonomy and isolation, no external providers."""
import asyncio
import importlib
import json
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.API import continuous_router
from app.evolution.self_coding_engine import SelfCodingEngine
from app.evolution.evolution_engine_v11 import EvolutionEngineV11
from app.operations.continuous import ContinuousStore

@pytest.fixture
def authenticated(tmp_path, monkeypatch):
    api = importlib.import_module('app.API.app')
    auth = api.ashley_auth
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.delenv('RENDER', raising=False)
    monkeypatch.setenv('ASHLEY_COMMERCIAL_MODE','0')
    monkeypatch.setenv('ASHLEY_CONTINUOUS_ENABLED','1')
    monkeypatch.setenv('ASHLEY_CONTINUOUS_DB',str(tmp_path/'continuous.db'))
    monkeypatch.setattr(auth,'DB',tmp_path/'auth.db')
    uid=auth.create('owner@example.test','a-test-password-1','Test Owner','1980-01-01')
    other=auth.register_user('other@example.test','a-test-password-2','Test User','1985-01-01')['user_id']
    monkeypatch.setenv('ASHLEY_EVOLUTION_OWNER_USER_ID',str(uid))
    def headers(email, password):
        return {'Authorization':'Bearer '+auth.login(email,password)['access_token']}
    return api,uid,other,headers('owner@example.test','a-test-password-1'),headers('other@example.test','a-test-password-2')

def test_query_isolation_in_noncommercial_mode(authenticated):
    api,uid,other,a,b=authenticated
    c=TestClient(api.app)
    assert c.get('/auth/me',headers=a).status_code==200
    assert c.post('/memoria/guardar',params={'user_id':other},headers=a,json={'categoria':'x','chave':'y','conteudo':'z'}).status_code==403
    assert c.get(f'/memoria/buscar/{other}',headers=a).status_code==403
    assert c.get(f'/evolucao/{uid}',headers=b).status_code==403

def test_continuous_consent_and_owner_isolation(authenticated):
    api,uid,other,a,b=authenticated
    c=TestClient(api.app)
    base='/cognitivo/continuo'
    fact={'subject':'Teste','relation':'e','object':'exemplo'}
    assert c.post(base+'/memory',json=fact,headers=a).status_code==422
    r=c.post(base+'/memory',json={**fact,'consent':True},headers=a)
    assert r.status_code==200,r.text
    assert c.get(base+'/memory',params={'q':'Teste'},headers=b).json()==[]
    assert len(c.get(base+'/memory',params={'q':'Teste'},headers=a).json())==1
    assert c.delete(base+'/memory/'+r.json()['id'],headers=b).json()['deleted']==0
    assert c.get(base+'/memory',params={'q':'Teste'}).status_code==401

@pytest.mark.asyncio
async def test_worker_processes_authorized_job(tmp_path,monkeypatch):
    monkeypatch.delenv('RENDER',raising=False)
    monkeypatch.setenv('ASHLEY_CONTINUOUS_ENABLED','1')
    monkeypatch.setenv('ASHLEY_CONTINUOUS_DB',str(tmp_path/'continuous.db'))
    db=continuous_router.store()
    ident=db.enqueue(1,{'baseline':{'x':1,'y':2},'edges':[['x','y',2]],'interventions':{'x':3}})
    worker=asyncio.create_task(continuous_router.process_pending())
    try:
        for _ in range(40):
            if db.job(1,ident)['status']=='done':
                break
            await asyncio.sleep(.05)
        job=db.job(1,ident)
        assert job['status']=='done'
        assert json.loads(job['result'])['values']['y']==6
        assert db.job(2,ident) is None
    finally:
        worker.cancel()
        with pytest.raises(asyncio.CancelledError):
            await worker

def test_hosted_continuous_requires_explicit_persistent_path(monkeypatch):
    monkeypatch.setenv('RENDER','true')
    monkeypatch.setenv('ASHLEY_CONTINUOUS_ENABLED','1')
    monkeypatch.delenv('ASHLEY_CONTINUOUS_DB',raising=False)
    monkeypatch.delenv('DATABASE_URL',raising=False)
    assert not continuous_router.continuous_enabled()

def test_invalid_scenario_not_queued(tmp_path):
    db=ContinuousStore(tmp_path/'nested'/'continuous.db')
    with pytest.raises(ValueError):
        db.enqueue(1,{'baseline':{'x':1},'edges':[['x','x',1]],'interventions':{}})
    assert not db.tick()

def test_candidate_never_executes_and_workspace_excludes_data(tmp_path,monkeypatch):
    p=tmp_path/'code'
    (p/'app').mkdir(parents=True)
    (p/'data').mkdir()
    (p/'data'/'private.txt').write_text('synthetic private file')
    (p/'app'/'sample.py').write_text('raise RuntimeError("must not run")')
    e=SelfCodingEngine(p)
    ws=e.criar_workspace('candidate')
    assert not (ws/'data').exists()
    assert e.executar_testes(ws)['isolamento']=='analise_estatica_sem_execucao'
    monkeypatch.setenv('RENDER','true')
    with pytest.raises(PermissionError):
        e.executar_testes(ws, [[sys.executable,'app/sample.py']])
    with pytest.raises(PermissionError):
        e.aplicar_conteudo_candidato(ws,'app/security/auth.py','VALUE=1')

def test_v11_validates_bounds_and_never_enables_promotion(tmp_path):
    engine=EvolutionEngineV11(tmp_path/'evolution.db',None,None)
    with pytest.raises(PermissionError):
        engine.definir_politica(1,auto_promover_producao=True)
    with pytest.raises(ValueError):
        engine.definir_politica(1,min_ocorrencias=-1)
    assert not engine.definir_politica(1,min_ocorrencias=3)['auto_promover_producao']

def test_health_is_not_provider_homologation(authenticated):
    api,*_=authenticated
    r=TestClient(api.app).get('/health')
    assert r.status_code==200
    assert r.json()['scope']=='liveness_only'
    assert not r.json()['provider_tests_performed']

def test_legacy_patch_import_has_no_side_effects(monkeypatch,tmp_path):
    monkeypatch.chdir(tmp_path)
    module=importlib.import_module('app.memory.patch_contexto_recente')
    assert callable(module.main)
    assert list(tmp_path.iterdir())==[]

def test_audit_maps_transitive_package_imports():
    from app.architecture_integration_audit import auditar_integracoes
    r=auditar_integracoes()
    assert 0 < r['alcancaveis_por_import_estatico'] <= r['total']
    assert r['alcancaveis_por_import_estatico'] + r['sem_caminho_de_import_estatico'] == r['total']
    assert all('dependencias_internas' in c for c in r['componentes'])
    assert not any(c['funcionamento_comprovado'] for c in r['componentes'])

def test_v71_v72_router_owner_consent_and_audit(authenticated,tmp_path,monkeypatch):
    api,uid,other,a,b=authenticated
    from app.integrations import v71_v72_api
    monkeypatch.setattr(v71_v72_api,'DATA',tmp_path)
    c=TestClient(api.app)
    route='/api/v1/engines/v71/milestones'
    assert c.post(route,headers=a,json={'label':'synthetic'}).status_code==403
    assert c.post(route,headers=a,json={'label':'synthetic','consent':True}).status_code==201
    assert c.get(route,headers=b).json()=={'milestones':[]}
    plan=c.post('/api/v1/engines/v72/response-plan',headers=a,json={'preference':'quiet'})
    assert plan.status_code==200 and plan.json()['mode']=='quiet'
    assert c.get('/arquitetura/integracoes',headers=b).status_code==403
    assert c.get('/arquitetura/integracoes',headers=a).status_code==200


def test_postgres_precedes_ephemeral_sqlite(monkeypatch):
    from app.operations.postgres_continuous import PostgresContinuousStore, PostgresAnamnesis
    from app.integrations.v71_v72_api import memory
    monkeypatch.setenv('RENDER', 'true')
    monkeypatch.setenv('DATABASE_URL', 'postgresql://fake.invalid/test')
    monkeypatch.delenv('ASHLEY_CONTINUOUS_ENABLED', raising=False)
    assert continuous_router.continuous_enabled()
    assert isinstance(continuous_router.store(), PostgresContinuousStore)
    assert isinstance(memory(), PostgresAnamnesis)
    monkeypatch.setenv('ASHLEY_CONTINUOUS_ENABLED', '0')
    assert not continuous_router.continuous_enabled()


def test_postgres_adapter_no_implicit_ddl(monkeypatch):
    from unittest.mock import Mock
    from app.operations import postgres_continuous as pg
    client = Mock()
    monkeypatch.setattr(pg.psycopg, 'connect', Mock(return_value=client))
    conn = pg.Connection('not-a-real-url')
    conn.execute('BEGIN IMMEDIATE')
    client.execute.assert_called_with('SELECT pg_catalog.pg_advisory_xact_lock(%s)', (pg.LOCK,))
    conn.execute('SELECT * FROM episodes WHERE uid=?', (123,))
    client.execute.assert_called_with('SELECT * FROM episodes WHERE uid=%s', (123,))
    conn.close()
    client.close.assert_called_once()


def test_owner_diagnostics_require_owner_and_no_execution(authenticated, monkeypatch):
    api, uid, other, a, b = authenticated
    c = TestClient(api.app)
    url = '/agentes/operacoes'
    assert c.get(url+'/providers').status_code == 401
    assert c.get(url+'/sandbox', headers=b).status_code == 403
    sandbox = c.get(url+'/sandbox', headers=a).json()
    assert sandbox['owner_approval_required'] and not sandbox['os_isolation_verified']
    assert not sandbox['candidate_execution'] and not sandbox['production_write']
    assert c.get(url+'/providers', headers=b).status_code == 403
    monkeypatch.setenv('GROQ_API_KEY', 'internal-test-key')
    r = c.get(url+'/providers', headers=a)
    assert r.status_code == 200 and r.json()['groq']['configured']
    assert 'internal-test-key' not in r.text
    assert c.post(url+'/providers/probe',json={'provider':'groq'},headers=a).status_code == 422
    path = 'app/operations/continuous.py'
    goal = {'goal':'Revisar localmente', 'files':[path]}
    assert c.post(url+'/plan',json=goal,headers=a).json()['production_changes_allowed'] is False
    assert c.post(url+'/plan',json={**goal,'files':['app/security/auth.py']},headers=a).status_code == 422
    r = c.post(url+'/review',json={**goal,'changes':{path:'exec("raise Exception()")'}},headers=a)
    assert r.status_code==200 and not r.json()['executed']
    assert r.json()['review']['static_findings']
    assert not r.json()['darwin']['eligible_for_manual_review']
    r = c.post(url+'/policy',json={'tool_name':'deploy.production'},headers=a).json()
    assert r['approval_required'] and not r['executed']
    assert c.post(url+'/policy',json={'tool_name':'unknown'},headers=a).json()['status']=='BLOQUEADO'
    assert c.post(url+'/metrics',json={'indicators':{'quality':0.3},'thresholds':{'quality':0.5}},headers=a).json()['passed'] is False
    assert c.post(url+'/impact',json={'metric':'latency','baseline':10,'observed':5,'evidence_ref':'synthetic'},headers=a).json()['delta']==-5
    assert c.post(url+'/scenarios',json={'base':100,'changes':{'a':0.2}},headers=a).json()['scenarios']['a']==120
    assert c.get('/cognitivo/continuo/status',headers=a).json()['storage']=='sqlite'


def test_provider_probe_mocked_explicit_consent(authenticated, monkeypatch):
    from app.API import agent_operations_router as ops
    api, uid, other, a, b = authenticated
    monkeypatch.setenv('GROQ_API_KEY', 'dummy')
    calls = []
    async def fake(name):
        calls.append(name)
        return True, 'mock-model'
    monkeypatch.setattr(ops,'provider_probe',fake)
    c=TestClient(api.app)
    assert c.post('/agentes/operacoes/providers/probe',json={'provider':'groq','confirm':True},headers=b).status_code==403
    assert calls==[]
    r=c.post('/agentes/operacoes/providers/probe',json={'provider':'groq','confirm':True},headers=a)
    assert r.json()['status']=='responded' and calls==['groq']
