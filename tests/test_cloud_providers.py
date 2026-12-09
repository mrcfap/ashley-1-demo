from unittest.mock import AsyncMock, patch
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
        call.assert_awaited_once_with("system", "oi", [], timeout=10)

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
