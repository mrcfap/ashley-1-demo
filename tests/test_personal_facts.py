from app.memory.memoria_longa import MemoriaLongoPrazo
from app.services.personal_facts import resolve

def test_roundtrip(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    path=tmp_path/'memory.db'
    m=MemoriaLongoPrazo(path)
    m.guardar(1,'preferencia','nome_do_cachorro','Pitu')
    assert resolve(m,1,'Qual o nome do meu cachorro?')=='Seu cachorro se chama Pitu.'
    assert resolve(m,1,'Quem é Pitu?')=='É o seu cachorro.'
    assert 'Não encontrei' in resolve(m,2,'Qual o nome do meu cachorro?')
    assert resolve(m,2,'Quem é Pitu?') is None
    assert 'Registrei' in resolve(m,1,'Meu cachorro se chama Rex')
    assert resolve(MemoriaLongoPrazo(path),1,'Qual o nome do meu cão?')=='Seu cachorro se chama Rex.'
    assert resolve(m,1,'Quem é Pitu?') is None

def test_other_facts(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    m=MemoriaLongoPrazo(tmp_path/'m.db')
    m.guardar(1,'projeto','pitu','Projeto de dados')
    assert resolve(m,1,'Quem é Pitu?') is None
    resolve(m,1,'Meu pseudônimo literário é Richards Marcells')
    resolve(m,1,'Meu time é Palmeiras')
    assert resolve(m,1,'Qual meu pseudônimo literário?')=='Seu pseudônimo literário é Richards Marcells.'
    assert resolve(m,1,'Qual meu time?')=='Seu time é Palmeiras.'

def test_recover_explicit_history(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    m=MemoriaLongoPrazo(tmp_path/'history.db')
    m.registrar_interacao(1,'Meu cachorro se chama Pitu','ok')
    m.registrar_interacao(2,'Olá','Seu cachorro se chama Falso')
    assert resolve(m,1,'Qual o nome do meu cachorro?')=='Seu cachorro se chama Pitu.'
    assert resolve(m,1,'Quem é Pitu?')=='É o seu cachorro.'
    assert 'Não encontrei' in resolve(m,2,'Qual o nome do meu cachorro?')

def test_open_vocabulary(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    path = tmp_path/'open.db'
    m = MemoriaLongoPrazo(path)
    assert 'Registrei' in resolve(m,1,'Guarde que meu instrumento é violino'.replace('Guarde que','Guarde'))
    assert resolve(m,1,'Qual é meu instrumento?') == 'Instrumento: violino.'
    assert resolve(m,2,'Qual é meu instrumento?') is None
    assert 'Registrei' in resolve(m,1,'Corrija meu instrumento é piano')
    assert resolve(MemoriaLongoPrazo(path),1,'Qual meu instrumento?') == 'Instrumento: piano.'
    assert resolve(m,1,'Quem é violino?') is None
    assert 'instrumento' in resolve(m,1,'Quem é piano?')
