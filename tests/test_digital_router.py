from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from app.API import digital_router as m

def test_isolation_and_consent(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.delenv('RENDER', raising=False)
    monkeypatch.setattr(m,'DB',tmp_path/'tasks.db')
    app=FastAPI(); app.include_router(m.router)
    @app.middleware('http')
    async def identity(request: Request, call_next):
        request.state.account={'user_id':request.headers.get('x-test-user','1'),'age_group':'adult'}
        return await call_next(request)
    c=TestClient(app); base='/action/digital/tasks'
    r=c.post(base,json={'objetivo':'Inscrição em evento','url':'https://example.org'}); assert r.status_code==201
    tid=r.json()['id']; other={'x-test-user':'2'}
    assert c.get(base,headers=other).json()==[]
    assert c.post(base+'/'+tid+'/handoff',headers=other,json={'confirmar':True}).status_code==404
    assert c.post(base+'/'+tid+'/handoff',json={'confirmar':False}).status_code==400
    assert c.post(base+'/'+tid+'/handoff',json={'confirmar':True}).json()['envio_externo'] is False
    assert c.delete(base+'/'+tid).status_code==200
    assert c.get(base).json()==[]
    assert c.post(base,json={'objetivo':'teste','url':'https://user:pass@example.org'}).status_code==422


def test_render_requires_persistent_database(monkeypatch):
    import pytest
    from fastapi import HTTPException
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('RENDER', 'true')
    with pytest.raises(HTTPException) as exc:
        with m.connect():
            pass
    assert exc.value.status_code == 503

def test_postgres_query_adapter():
    class Connection:
        def execute(self, sql, params):
            return sql, params
    db = m.PostgresTasks(Connection())
    assert db.execute('SELECT id FROM tasks WHERE owner=? AND id=?', ('a','b')) == ('SELECT id FROM ashley_private.digital_tasks WHERE owner=%s AND id=%s', ('a','b'))
