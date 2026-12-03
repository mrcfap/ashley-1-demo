from app.services.chat_resilience import simple_math, capability_question, internal_update_question, chat_provider


def test_math():
    assert simple_math('de o valor 2+2') == '4'
    assert simple_math('quanto é 4-2 ?') == '2'
    assert simple_math('quanto é 4/0?') == 'Não é possível dividir por zero.'
    assert simple_math('execute 2+2 e envie') is None


def test_intents():
    assert capability_question('quais são as suas funcionalidades?')
    assert internal_update_question('Oque achou das melhorias de hoje?')
    assert not internal_update_question('Quais são as notícias de hoje?')


def test_provider(monkeypatch):
    monkeypatch.delenv('ASHLEY_CHAT_PROVIDER', raising=False)
    monkeypatch.setenv('RENDER', 'true')
    assert chat_provider(True) == 'gemini'
    assert chat_provider(False) == 'ollama'
    monkeypatch.setenv('ASHLEY_CHAT_PROVIDER', 'ollama')
    assert chat_provider(True) == 'ollama'
