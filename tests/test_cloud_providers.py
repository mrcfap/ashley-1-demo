from unittest.mock import AsyncMock, Mock, patch
from types import SimpleNamespace
import base64
import httpx
import pytest
from fastapi import HTTPException
from app.services import cloud_providers
from app.services.gemini_service import GeminiService

@pytest.mark.asyncio
async def test_groq_route(tmp_path, monkeypatch):
    monkeypatch.setenv("ASHLEY_CLOUD_CHAT", "groq")
    service = GeminiService(tmp_path, tmp_path)
    with patch.object(cloud_providers, "groq_chat", new=AsyncMock(return_value=("Olá", "groq"))) as call:
        assert await service.chat_com_fallback("system", "oi", [], budget_seconds=10) == ("Olá", "groq")
        call.assert_awaited_once_with("system", "oi", [], timeout=5.0)

@pytest.mark.asyncio
async def test_cloudflare_route(tmp_path, monkeypatch):
    monkeypatch.setenv("ASHLEY_CLOUD_IMAGE", "cloudflare")
    service = GeminiService(tmp_path, tmp_path)
    raw = b"\x89PNG\r\n\x1a\n"
    with patch.object(cloud_providers, "cloudflare_image", new=AsyncMock(return_value=(raw, "png", "flux"))):
        path, model = await service.gerar_imagem("teste")
        assert path.read_bytes() == raw
        assert model == "flux"

@pytest.mark.asyncio
async def test_groq_missing_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(HTTPException) as exc:
        await cloud_providers.groq_chat("system", "oi", [])
    assert exc.value.status_code == 503

@pytest.mark.asyncio
async def test_cloudflare_invalid_response(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "test")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "test")
    response = httpx.Response(200, json={"result": {"image": base64.b64encode(b"invalid").decode()}}, request=httpx.Request("POST", "https://example.com"))
    with patch.object(httpx.AsyncClient, "post", new=AsyncMock(return_value=response)):
        with pytest.raises(HTTPException) as exc:
            await cloud_providers.cloudflare_image("teste")
    assert exc.value.status_code == 502


@pytest.mark.asyncio
async def test_agnes_route(tmp_path, monkeypatch):
    monkeypatch.setenv("ASHLEY_CLOUD_VIDEO", "agnes")
    service = GeminiService(tmp_path, tmp_path)
    raw = b"\x00\x00\x00\x18ftypmp42"
    with patch.object(cloud_providers, "agnes_video", new=AsyncMock(return_value=(raw, "agnes"))) as call:
        path, model = await service.gerar_video("teste")
        assert path.read_bytes() == raw
        assert model == "agnes"
        call.assert_awaited_once_with("teste", "16:9")

@pytest.mark.asyncio
async def test_agnes_blocks_unconfirmed_free_quota(monkeypatch):
    monkeypatch.setenv("AGNES_API_KEY", "test")
    monkeypatch.delenv("AGNES_FREE_VIDEO_CONFIRMED", raising=False)
    with patch.object(httpx.AsyncClient, "post", new=AsyncMock()) as call:
        with pytest.raises(HTTPException) as exc:
            await cloud_providers.agnes_video("teste")
        assert exc.value.status_code == 503
        call.assert_not_called()

@pytest.mark.asyncio
@pytest.mark.parametrize("status", [401, 403, 404, 429, 500])
async def test_groq_reports_http_status_without_secret(monkeypatch, caplog, status):
    monkeypatch.setenv("GROQ_API_KEY", "test-secret")
    response = httpx.Response(status, json={"error": {"message": "test-secret"}},
                              request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions"))
    with patch.object(httpx.AsyncClient, "post", new=AsyncMock(return_value=response)):
        with pytest.raises(HTTPException) as exc:
            await cloud_providers.groq_chat("system", "oi", [])
    assert exc.value.status_code == (status if status != 500 else 502)
    assert "test-secret" not in caplog.text
    assert "test-secret" not in str(exc.value.detail)
    assert f"http_status={status}" in caplog.text

@pytest.mark.asyncio
async def test_groq_response_and_history(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", " test-secret ")
    monkeypatch.setenv("GROQ_CHAT_MODEL", " ")
    response = httpx.Response(200, json={"choices": [{"message": {"content": " OK "}}]},
                              request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions"))
    with patch.object(httpx.AsyncClient, "post", new=AsyncMock(return_value=response)) as post:
        answer, model = await cloud_providers.groq_chat("system", "oi", [{"role": "system", "content": "ignore"}, {"role": "user", "content": "antes"}])
    assert (answer, model) == ("OK", "openai/gpt-oss-120b")
    assert post.call_args.kwargs["headers"]["Authorization"] == "Bearer test-secret"
    assert [m["role"] for m in post.call_args.kwargs["json"]["messages"]] == ["system", "user", "user"]

@pytest.mark.asyncio
@pytest.mark.parametrize("status", [401, 403, 429, 502, 504])
async def test_groq_fallback_to_gemini(tmp_path, monkeypatch, status):
    monkeypatch.setenv("ASHLEY_CLOUD_CHAT", "groq")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini")
    service = GeminiService(tmp_path, tmp_path)
    service.chat_models = ["gemini-test"]
    client = SimpleNamespace(aio=SimpleNamespace(
        models=SimpleNamespace(generate_content=AsyncMock(return_value=SimpleNamespace(text="Gemini respondeu"))),
        aclose=AsyncMock()), close=Mock())
    monkeypatch.setattr(service, "_client", lambda: client)
    with patch.object(cloud_providers, "groq_chat", new=AsyncMock(side_effect=HTTPException(status, "falha"))) as groq:
        assert await service.chat_com_fallback("system", "oi", [], budget_seconds=20) == ("Gemini respondeu", "gemini-test")
    groq.assert_awaited_once()
    client.aio.models.generate_content.assert_awaited_once()

@pytest.mark.asyncio
async def test_groq_probe_isolated(monkeypatch, caplog):
    with patch.object(cloud_providers, "groq_chat", new=AsyncMock(return_value=("OK", "test-model"))) as call:
        await cloud_providers.groq_startup_probe()
    call.assert_awaited_once_with("Responda apenas OK.", "Teste de conectividade.", [], timeout=15)
    assert "GROQ_PROBE success model=test-model" in caplog.text

@pytest.mark.asyncio
async def test_groq_probe_failure_does_not_stop_startup(caplog):
    with patch.object(cloud_providers, "groq_chat", new=AsyncMock(side_effect=HTTPException(403, "privado"))):
        await cloud_providers.groq_startup_probe()
    assert "GROQ_PROBE failure status=403" in caplog.text
    assert "privado" not in caplog.text

@pytest.mark.asyncio
async def test_groq_vision_sends_image_and_returns_text(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake")
    monkeypatch.delenv("GROQ_VISION_MODEL", raising=False)
    raw = b"mock-pixels"
    response = httpx.Response(200, json={"choices":[{"message":{"content":"Imagem de teste."}}]},
                              request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions"))
    with patch.object(httpx.AsyncClient, "post", new=AsyncMock(return_value=response)) as post:
        result = await cloud_providers.groq_vision(raw, "image/png", "analise")
    assert result == ("Imagem de teste.", "qwen/qwen3.8-27b")
    payload = post.call_args.kwargs["json"]
    assert payload["messages"][0]["content"][1]["image_url"]["url"] == "data:image/png;base64,"+base64.b64encode(raw).decode()
