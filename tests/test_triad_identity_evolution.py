from unittest.mock import AsyncMock
import pytest
from app.triad import api
from app.services.idioma import IDIOMAS, voz_edge

@pytest.mark.parametrize("agent,raw,expected", [
    ("Ashen", "Ashen: Sugestão.\nAshen: Outra fala.", "Sugestão."),
    ("Ashley", "**Ashley:** Olá.\n**Ashen:** Outra fala.", "Olá."),
    ("Ashen", "Ashley: Não sou Ashen.", ""),
    ("Ashley", "Ashen: Não sou Ashley.", ""),
    ("Ashen", "Concordo com Ashley: vamos testar.", "Concordo com Ashley: vamos testar."),
])
def test_single_author(agent, raw, expected):
    assert api._clean_agent_text(raw, agent) == expected

@pytest.mark.parametrize("message,language", [
    ("Como esta indo a evolução de vocês?", "pt-BR"),
    ("alguma sugestão para melhoria algo que vocês dois queiram que eu faça na programação e evolução de vocês?", "pt-BR"),
    ("How is your evolution going?", "en-US"),
    ("¿Cómo va la evolución de ustedes?", "es-ES"),
])
@pytest.mark.asyncio
async def test_evolution_is_grounded(monkeypatch, tmp_path, message, language):
    monkeypatch.setattr(api.memoria_triad, 'DB_PATH', tmp_path / 'triad.sqlite')
    monkeypatch.setattr(api, '_SESSIONS', api.OrderedDict())
    monkeypatch.setattr(api, '_SESSION_LOCKS', {})
    model = AsyncMock(side_effect=AssertionError("unverified self-report called model"))
    monkeypatch.setattr(api, '_chat_turn', model)
    result = await api.converse(api.ConversationRequest(message=message, language=language), user_id='test')
    assert [t['agent'] for t in result['turns']] == ['Ashley', 'Ashen']
    assert all(t['language'] == language and t['model'] == 'architecture-verified' for t in result['turns'])
    assert all('%' not in t['text'] for t in result['turns'])
    model.assert_not_awaited()

@pytest.mark.parametrize("language", list(IDIOMAS))
def test_distinct_neural_voice(language):
    assert voz_edge(language, 'Ashley') != voz_edge(language, 'Ashen')
