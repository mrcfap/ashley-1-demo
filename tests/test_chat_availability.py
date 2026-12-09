from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from fastapi.testclient import TestClient

from app.API.app import app
from app.security import auth
from app.services.gemini_service import GeminiService


def test_panel_question_answers_locally_if_model_is_unavailable(monkeypatch):
    monkeypatch.setattr(auth, "identity", int)
    monkeypatch.setattr(auth, "profile", lambda uid: {
        "user_id": uid, "age_group": "adult", "access_ready": True, "is_admin": True,
    })
    prompt = (
        "fale sobre essas funções: Permitir acompanhamento de bem-estar entre conversas; "
        "Passagem de turno, alertas e sugestões; Aprovação de melhorias"
    )
    with patch.object(GeminiService, "chat_com_fallback", new=AsyncMock(side_effect=TimeoutError)) as model:
        response = TestClient(app).post(
            "/chat", json={"message": prompt, "user_id": 1},
            headers={"Authorization": "Bearer 1"},
        )
    assert response.status_code == 200, response.text
    assert response.json()["model"] == "servico-local"
    assert "conta proprietária" in response.json()["answer"]
    assert "consentimento" in response.json()["answer"]
    assert "pendências" in response.json()["answer"]
    model.assert_not_awaited()


@pytest.mark.asyncio
async def test_model_timeout_leaves_time_for_fallback(tmp_path, monkeypatch):
    service = GeminiService(tmp_path, tmp_path)
    service.chat_models = ["primeiro", "segundo", "terceiro"]
    client = SimpleNamespace(aio=SimpleNamespace(
        models=SimpleNamespace(generate_content=AsyncMock(side_effect=lambda **kw: kw["model"])),
        aclose=AsyncMock(),
    ), close=Mock())
    monkeypatch.setattr(service, "_client", lambda: client)
    monkeypatch.setenv("ASHLEY_MODEL_TIMEOUT_SECONDS", "25")
    now = 0.0
    timeouts = []

    async def invoke(awaitable, timeout):
        nonlocal now
        model = await awaitable
        timeouts.append(timeout)
        if model == "primeiro":
            now += timeout
            raise TimeoutError
        return SimpleNamespace(text="Resposta do segundo modelo.")

    with patch("app.services.gemini_service.monotonic", side_effect=lambda: now):
        with patch("app.services.gemini_service.asyncio.wait_for", side_effect=invoke):
            result = await service.chat_com_fallback("Sistema", "Olá", [], budget_seconds=35)

    assert result == ("Resposta do segundo modelo.", "segundo")
    assert timeouts[0] < 25
    assert timeouts[1] >= 7
