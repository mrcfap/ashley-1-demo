from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.services import informacao_atual as mod

NOW = datetime(2026, 12, 9, 14, 30, tzinfo=mod.TZ)
HISTORY = [
    {"role": "user", "content": "Palmeiras enfrenta o Toluca na Copa Intercontinental"},
    {"role": "assistant", "content": "Não existe. O placar é 0 a 0."},
]
def classify(q, history=HISTORY):
    return mod.classificar(q, history, now=NOW)

def payload(state="in", scores=("2", "1"), date="2026-12-09T17:00:00Z", **typ):
    return {"events": [{"date": date, "competitions": [{
        "competitors": [{"team": {"displayName": t}, "score": s, "homeAway": home}
                        for t, s, home in zip(("Palmeiras", "Toluca"), scores, ("home", "away"))],
        "status": {"type": {"state": state, "completed": state=="post", **typ}, "displayClock": "30'"},
    }]}]}

@pytest.mark.parametrize("q", ["esta jogando já", "vá buscar o jogo", "quanto esta o jogo?",
    "vamos ver como que tá isso aí que eu tô consertando isso em você quanto tá o jogo agora",
    "Palmeiras x Toluca hoje", "quanto está Palmeiras x Toluca?",
    "qual é o placar do jogo do Palmeiras contra o Toluca agora?", "me avise se sair gol"])
def test_transcript(q):
    r = classify(q)
    assert r.category == "sports"
    assert r.teams == ("palmeiras", "toluca")

def test_pair_without_history():
    assert classify("Palmeiras x Toluca hoje", []).teams == ("palmeiras", "toluca")
    assert classify("Compare iPhone x Samsung hoje", []) is None
    assert classify("Como você está hoje?", []) is None
    assert classify("Qual o nome do meu cachorro?", []) is None
    assert classify("criar um jogo de cartas", []) is None

def test_no_assistant_subject():
    r = classify("quanto está o jogo?", HISTORY[1:])
    assert r.teams == ()

def test_match_date_and_state():
    query = classify("quanto está o jogo?")
    assert mod.selecionar_partida(payload(), query, NOW)["scores"] == [2,1]
    assert mod.selecionar_partida(payload(date="2026-12-08T17:00:00Z"), query, NOW) is None
    assert mod.selecionar_partida(payload(date="2026-12-09T19:00:00Z"), query, NOW) is None
    assert mod.selecionar_partida(payload(state="post", completed=False), query, NOW)["state"] == "unavailable"
    assert mod.selecionar_partida(payload(state="post", name="STATUS_CANCELED"), query, NOW)["state"] == "unavailable"
    same = payload()
    same["events"] *= 2
    assert mod.selecionar_partida(same, query, NOW) is None

@pytest.mark.asyncio
async def test_refresh_asks_provider_again(monkeypatch):
    query = classify("quanto está o jogo?")
    sample = [mod.selecionar_partida(payload(scores=s), query, NOW) for s in [("2","1"),("3","1")]]
    feed = AsyncMock(side_effect=sample)
    monkeypatch.setattr(mod, "consultar_espn", feed)
    a = await mod.responder_atual(None, query, now=NOW)
    b = await mod.responder_atual(None, query, now=NOW)
    assert feed.await_count == 2
    assert a["current_verified"] and "Palmeiras 2 x 1 Toluca" in a["answer"]
    assert b["current_verified"] and "Palmeiras 3 x 1 Toluca" in b["answer"]
    assert not b["monitoring_active"]
    assert a["web_sources"][0]["kind"] == "scoreboard"

@pytest.mark.asyncio
async def test_pre_not_zero(monkeypatch):
    query = classify("quanto está o jogo?")
    pre = mod.selecionar_partida(payload(state="pre", scores=("0","0"), date="2026-12-09T19:00:00Z"), query, NOW)
    monkeypatch.setattr(mod, "consultar_espn", AsyncMock(return_value=pre))
    r = await mod.responder_atual(None, query, now=NOW)
    assert r["current_status"] == "scheduled" and not r["current_verified"]
    assert "0 x 0" not in r["answer"]

@pytest.mark.asyncio
async def test_search_fallback_never_invents_score(monkeypatch):
    monkeypatch.setattr(mod, "consultar_espn", AsyncMock(side_effect=RuntimeError("502")))
    search = AsyncMock(return_value=SimpleNamespace(sucesso=True, dados=[
        {"titulo": "Palmeiras x Toluca", "url": "https://ge.globo.com/jogo/09-12-2026/palmeiras-toluca.ghtml", "conteudo": "Pré-jogo 0 a 0"},
        {"titulo": "Palmeiras x Toluca", "url": "https://example.com/2025-12-09", "conteudo": "4 a 3"},
    ]))
    r = await mod.responder_atual(SimpleNamespace(pesquisar_web_atual=search), classify("me avise se sair gol"), now=NOW)
    assert r["current_status"] == "unconfirmed"
    assert len(r["web_sources"]) == 1
    assert "0 a 0" not in r["answer"] and "4 a 3" not in r["answer"]
    assert not r["current_verified"] and not r["monitoring_active"]
    assert "Não há acompanhamento automático" in r["answer"]
    assert search.await_count == 2

@pytest.mark.asyncio
async def test_both_providers_fail(monkeypatch):
    monkeypatch.setattr(mod, "consultar_espn", AsyncMock(return_value=None))
    search = AsyncMock(side_effect=RuntimeError("provider offline"))
    r = await mod.responder_atual(SimpleNamespace(pesquisar_web_atual=search), classify("quanto está o jogo?"), now=NOW)
    assert not r["web_success"] and not r["current_verified"]
    assert "não significa que a partida não existe" in r["answer"]

@pytest.mark.parametrize("prompt, category", [("Vai chover em Campinas hoje?", "weather"), ("Qual a cotação do dólar agora?", "finance"), ("Quais as últimas notícias?", "news"), ("Quem é o presidente atual?", "current")])
@pytest.mark.asyncio
async def test_current_index_only(prompt, category):
    query = classify(prompt, [])
    assert query.category == category
    search = AsyncMock(return_value=SimpleNamespace(sucesso=True, dados=[{"titulo":"Fonte", "url":"https://example.org/noticia", "conteudo":"Exemplo de trecho"}]))
    r = await mod.responder_atual(SimpleNamespace(pesquisar_web_atual=search), query, now=NOW)
    assert r["current_status"] == "search_index" and not r["current_verified"]
    assert "não confirmei" in r["answer"] and r["web_sources"]

def test_chat_route_no_model(monkeypatch):
    from importlib import import_module
    from fastapi.testclient import TestClient
    api = import_module("app.API.app")
    query = classify("quanto está o jogo?")
    monkeypatch.setattr(mod, "consultar_espn", AsyncMock(return_value=mod.selecionar_partida(payload(), query, NOW)))
    monkeypatch.setattr(api.ashley_auth, "identity", lambda _: 1)
    monkeypatch.setattr(api.ashley_auth, "profile", lambda _: {"age_group":"adult", "access_ready":True})
    monkeypatch.setattr(api, "orquestrador", lambda _: pytest.fail("modelo/orquestrador não deve ser chamado"))
    # Pin clock for route test, independent of the actual test date.
    original = mod.classificar
    monkeypatch.setattr(mod, "classificar", lambda message, history: original(message,history,now=NOW))
    response = TestClient(api.app).post("/chat", headers={"Authorization":"Bearer test"}, json={"user_id":1,"language":"pt-BR","message":"quanto está o jogo?", "history":HISTORY})
    assert response.status_code == 200
    assert response.json()["model"] == "informacao-atual"
    assert response.json()["current_verified"]
