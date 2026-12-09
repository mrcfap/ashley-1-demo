import importlib
import io
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image
from app.services.image_workflow import image_intent, normalize_image
from app.services.gemini_service import GeminiService


def picture(fmt="PNG"):
    out = io.BytesIO()
    Image.new("RGB", (32, 24), (220, 30, 20)).save(out, format=fmt)
    return out.getvalue()


@pytest.mark.parametrize("prompt,expected", [
    ("melhore esta imagem que enviei", "editar"),
    ("Troque o fundo para azul", "editar"),
    ("faça uma imagem com essa foto", "editar"),
    ("diga o que acha da imagem", "analisar"),
    ("Como melhorar esta foto?", "analisar"),
    ("Descreva o cachorro", "analisar"),
    ("", "analisar"),
])
def test_intent(prompt, expected):
    assert image_intent(prompt) == expected


@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "WEBP"])
def test_valid_photo_formats(fmt):
    raw, mime = normalize_image(picture(fmt))
    assert mime == "image/jpeg"
    with Image.open(io.BytesIO(raw)) as image:
        assert image.size == (32, 24)
        assert image.getpixel((0, 0))[0] > 200


def test_corrupt_image_is_rejected():
    with pytest.raises(HTTPException) as e:
        normalize_image(b"fake JPEG")
    assert e.value.status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize("edit", [True, False])
async def test_provider_receives_real_image_bytes(monkeypatch, tmp_path, edit):
    service = GeminiService(tmp_path, tmp_path)
    monkeypatch.setenv("ASHLEY_CLOUD_IMAGE", "cloudflare")
    client = Mock()
    client.aio.aclose = AsyncMock()
    raw = picture()
    response = SimpleNamespace(text="Fotografia vermelha", candidates=[
        SimpleNamespace(content=SimpleNamespace(parts=[SimpleNamespace(inline_data=SimpleNamespace(data=raw))]))
    ])
    client.aio.models.generate_content = AsyncMock(return_value=response)
    monkeypatch.setattr(service, "_client", lambda **kwargs: client)
    result, model = await service.processar_foto(raw, "image/png", "Pedido de teste", editar=edit)
    args = client.aio.models.generate_content.call_args.kwargs
    assert args["contents"][0].inline_data.data == raw
    assert args["contents"][0].inline_data.mime_type == "image/png"
    assert "Pedido de teste" in args["contents"][1]
    assert ("config" in args) == edit
    if edit:
        assert result.is_file()
    else:
        assert result == "Fotografia vermelha"
    client.aio.aclose.assert_awaited_once()


@pytest.fixture
def api_env(tmp_path, monkeypatch):
    api = importlib.import_module("app.API.app")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("ASHLEY_COMMERCIAL_MODE", raising=False)
    monkeypatch.setattr(api.ashley_auth, "DB", tmp_path / "accounts.db")
    monkeypatch.setattr(api, "UPLOADS", tmp_path / "uploads")
    monkeypatch.setattr(api, "GENERATED", tmp_path / "generated")
    api.UPLOADS.mkdir()
    api.GENERATED.mkdir()
    monkeypatch.setattr(api, "_registrar_evento_midia", AsyncMock())
    uid = api.ashley_auth.create("foto@example.test", "senha-unica-de-teste", "Titular Foto", "1980-01-01")
    token = api.ashley_auth.login("foto@example.test", "senha-unica-de-teste")["access_token"]
    return api, TestClient(api.app), uid, {"Authorization": "Bearer "+token}


@pytest.mark.parametrize("route", ["/arquivo/analisar", "/imagem/processar"])
def test_photo_bypasses_text_extractor(api_env, monkeypatch, route):
    api, client, uid, auth = api_env
    visual = AsyncMock(return_value=("Vejo uma área vermelha.", "mock-vision"))
    monkeypatch.setattr(api.gemini, "processar_foto", visual)
    text = AsyncMock(side_effect=AssertionError("Text extraction must not be used"))
    monkeypatch.setattr(api, "_texto_para_arquivos", text)
    res = client.post(route, headers=auth, data={"user_id": uid, "prompt": "diga o que acha da imagem"},
                      files={"arquivo": ("Marcelo e Pitu.png", picture(), "image/png")})
    assert res.status_code == 200, res.text
    assert res.json()["analise"] == "Vejo uma área vermelha."
    assert not visual.call_args.kwargs["editar"]
    text.assert_not_called()
    assert not list(api.UPLOADS.iterdir())


def test_edit_is_published_only_for_authenticated_owner(api_env, monkeypatch):
    api, client, uid, auth = api_env
    out = api.GENERATED / "edited.png"
    out.write_bytes(picture())
    visual = AsyncMock(return_value=(out, "mock-edit"))
    monkeypatch.setattr(api.gemini, "processar_foto", visual)
    data={"user_id":uid,"prompt":"melhore esta imagem que enviei"}
    files={"arquivo":("foto.png",picture(),"image/png")}
    assert client.post("/imagem/processar",data=data,files=files).status_code in (401,403)
    assert client.post("/imagem/processar",headers=auth,data={**data,"user_id":uid+1},files=files).status_code==403
    res=client.post("/imagem/processar",headers=auth,data=data,files=files)
    assert res.status_code==200,res.text
    assert res.json()["acao"]=="editar"
    assert visual.call_args.kwargs["editar"]
    assert not out.exists()
    assert (api.GENERATED/str(uid)/"edited.png").exists()
    assert client.get(res.json()["url"],headers=auth).status_code==200
    assert not list(api.UPLOADS.iterdir())


def test_invalid_file_never_reaches_provider(api_env, monkeypatch):
    api, client, uid, auth=api_env
    visual=AsyncMock()
    monkeypatch.setattr(api.gemini,"processar_foto",visual)
    res=client.post("/imagem/processar",headers=auth,data={"user_id":uid,"prompt":"melhore"},
                    files={"arquivo":("fake.png",b"invalid","image/png")})
    assert res.status_code==422,res.text
    visual.assert_not_called()
    assert not list(api.UPLOADS.iterdir())

@pytest.mark.asyncio
async def test_generic_enhancement_uses_pixels_without_any_api(monkeypatch, tmp_path):
    service = GeminiService(tmp_path, tmp_path)
    monkeypatch.setattr(service, "_client", Mock(side_effect=AssertionError("no cloud")))
    raw = picture()
    result, model = await service.processar_foto(raw, "image/png", "melhore", editar=True)
    assert model == "pillow-enhancement-local"
    with Image.open(result) as image:
        assert image.size == (32, 24)
        assert image.getpixel((0, 0))[0] > 200


@pytest.mark.asyncio
async def test_quota_fallback_analysis_not_creative_edit(monkeypatch, tmp_path):
    service = GeminiService(tmp_path, tmp_path)
    monkeypatch.setenv("GROQ_API_KEY", "fake-test-key")
    monkeypatch.setattr(service, "_processar_foto_gemini", AsyncMock(side_effect=HTTPException(429, "quota")))
    vision = AsyncMock(return_value=("Foto vermelha.", "qwen/qwen3.8-27b"))
    monkeypatch.setattr("app.services.cloud_providers.groq_vision", vision)
    raw = picture()
    assert await service.processar_foto(raw, "image/png", "analise", editar=False) == ("Foto vermelha.", "qwen/qwen3.8-27b")
    vision.assert_awaited_once_with(raw, "image/png", "analise")
    with pytest.raises(HTTPException) as err:
        await service.processar_foto(raw, "image/png", "mude o fundo para azul", editar=True)
    assert err.value.status_code == 429
    assert vision.await_count == 1


def test_bare_edit_cannot_generate_text_image(api_env, monkeypatch):
    api, client, uid, auth = api_env
    generator = AsyncMock()
    monkeypatch.setattr(api.gemini, "gerar_imagem", generator)
    for prompt in ("melhore", "melhore a imagem", "melhore a imagem seja criativa"):
        res = client.post("/imagem/gerar", headers=auth, json={"user_id": uid, "prompt": prompt})
        assert res.status_code == 422, res.text
    generator.assert_not_called()
