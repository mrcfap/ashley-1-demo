import pytest
from types import SimpleNamespace
from app.services.personal_facts import resolve
from app.services.pesquisa_chat import pesquisar_no_chat,search_target,explicit_search
from app.services.institutional_context import resolve_institution
from app.memory.memoria_longa import MemoriaLongoPrazo
from app.evolution.self_coding_engine import SelfCodingEngine

@pytest.fixture
def memory(tmp_path,monkeypatch):
    monkeypatch.delenv('DATABASE_URL',raising=False)
    from app.triad import persistencia
    monkeypatch.setattr(persistencia,'DB_PATH',tmp_path/'triad.db')
    from app.security import auth
    monkeypatch.setattr(auth,'profile',lambda uid:{'full_name':'Marcelo Teste' if str(uid)=='51' else 'Outro Usuário','age_group':'adult','is_admin':str(uid)=='51','access_ready':True})
    monkeypatch.setenv('ASHLEY_EVOLUTION_OWNER_USER_ID','51')
    monkeypatch.setenv('ASHLEY_EVOLUTION_OWNER_PEN_NAME','Richards Marcells')
    return MemoriaLongoPrazo(tmp_path/'memory.db')

def test_profile_and_owner_alias_are_account_scoped(memory):
    memory.guardar(51,'preferencia','nome_do_cachorro','Pitu')
    assert 'Pitu' in resolve(memory,51,'Fale sobre mim')
    assert 'Marcelo Teste' in resolve(memory,51,'Fale sobre mim')
    assert 'Richards Marcells' in resolve(memory,51,'Fale sobre mim')
    assert resolve(memory,51,'Quem é Richards Marcells?')=='É o seu pseudônimo literário.'
    assert resolve(memory,52,'Quem é Richards Marcells?') is None
    assert 'Pitu' not in resolve(memory,52,'Fale sobre mim')
    assert 'Richards Marcells' not in resolve(memory,52,'Fale sobre mim')
    assert 'proprietário' in resolve_institution(51,'eu sou quem desenvolveu a axyntora')[0]
    assert 'Não consigo confirmar' in resolve_institution(52,'eu sou quem desenvolveu a axyntora')[0]

def test_marketing_has_no_invented_cases(memory):
    history=[{'role':'user','content':'Eu desenvolvi a Axyntora.'}]
    reply=resolve_institution(51,'faça um post',history)
    assert 'TRIAD' in reply[0]
    assert '48' not in reply[0] and 'WebSockets' not in reply[0]
    assert 'https://ashley-1-demo.onrender.com' in reply[0]

@pytest.mark.asyncio
async def test_search_reformats_and_rejects_excel():
    query='Pesquise de novo e tambem busque em sua memoria Richards Marcells'
    assert search_target(query)=='Richards Marcells'
    assert explicit_search(query)
    calls=[]
    async def search(q):
        calls.append(q)
        return SimpleNamespace(sucesso=True,dados=[{'titulo':'Excel shortcuts','url':'https://example.org','conteudo':'Paste values in Excel'}])
    result=await pesquisar_no_chat(SimpleNamespace(pesquisar_web=search),query)
    assert calls[0]=='"Richards Marcells"'
    assert not result['web_success'] and not result['web_sources']
    assert 'Excel' not in result['answer']
    assert not explicit_search('Busque em sua memória Richards Marcells')

def test_sandbox_excludes_symlinks_and_blocks_dangerous_candidate(tmp_path):
    p=tmp_path/'source';(p/'app').mkdir(parents=True)
    (p/'app'/'sample.py').write_text('VALUE=1')
    secret=tmp_path/'secret.txt';secret.write_text('test secret')
    (p/'secret_link').symlink_to(secret)
    engine=SelfCodingEngine(p)
    w=engine.criar_workspace('test')
    assert not (w/'secret_link').exists()
    assert engine.aplicar_conteudo_candidato(w,'app/sample.py','VALUE=2')['ok']
    with pytest.raises(PermissionError):
        engine.aplicar_conteudo_candidato(w,'app/sample.py','import subprocess\nsubprocess.run(["echo","x"])')
    assert engine.executar_testes(w)['isolamento']=='analise_estatica_sem_execucao'
    assert 'não é isolamento' in resolve_institution('unknown','fale dos seus sandbox para agentes de automação')[1]
