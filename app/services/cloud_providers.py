import os
import httpx
from fastapi import HTTPException

async def groq_chat(system, message, history, timeout=25):
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise HTTPException(503, "Groq não configurado.")
    model = os.getenv("GROQ_CHAT_MODEL", "openai/gpt-oss-120b")
    messages = [{"role": "system", "content": system}]
    messages += [{"role": x["role"], "content": x["content"][:3000]} for x in history[-12:] if isinstance(x, dict) and x.get("role") in ("user", "assistant") and isinstance(x.get("content"), str)]
    messages.append({"role": "user", "content": message})
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post("https://api.groq.com/openai/v1/chat/completions", headers={"Authorization": "Bearer " + key}, json={"model": model, "messages": messages})
            response.raise_for_status()
            answer = response.json()["choices"][0]["message"]["content"]
            if not isinstance(answer, str) or not answer.strip():
                raise ValueError("empty")
            return answer.strip(), model
    except httpx.HTTPStatusError as exc:
        raise HTTPException(429 if exc.response.status_code == 429 else 502, "Groq indisponível.") from None
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        raise HTTPException(502, "Groq não retornou resposta válida.") from None

async def cloudflare_image(prompt):
    account = os.getenv("CLOUDFLARE_ACCOUNT_ID")
    token = os.getenv("CLOUDFLARE_API_TOKEN")
    if not account or not token:
        raise HTTPException(503, "Cloudflare não configurada.")
    model = "@cf/black-forest-labs/flux-1-schnell"
    try:
        async with httpx.AsyncClient(timeout=75) as client:
            response = await client.post(f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}", headers={"Authorization": "Bearer " + token}, json={"prompt": prompt, "steps": 4})
            response.raise_for_status()
            import base64
            raw = base64.b64decode(response.json()["result"]["image"], validate=True)
            if raw.startswith(b"\x89PNG\r\n\x1a\n"):
                return raw, "png", model
            if raw.startswith(b"\xff\xd8\xff"):
                return raw, "jpg", model
            raise ValueError("invalid image")
    except httpx.HTTPStatusError as exc:
        raise HTTPException(429 if exc.response.status_code == 429 else 502, "Cloudflare indisponível.") from None
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise HTTPException(502, "Cloudflare não retornou imagem válida.") from None


async def agnes_video(prompt, aspect_ratio="16:9"):
    import asyncio
    key = os.getenv("AGNES_API_KEY")
    if not key or os.getenv("AGNES_FREE_VIDEO_CONFIRMED") != "1":
        raise HTTPException(503, "Confirme a promoção gratuita Agnes antes de gerar vídeo.")
    model = "agnes-video-2.5-flash"
    base = "https://apihub.agnes-ai.com"
    headers = {"Authorization": "Bearer " + key}
    try:
        async with asyncio.timeout(600):
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(base + "/v1/videos", headers=headers, json={"model": model, "prompt": prompt, "mode": "text", "seconds": "4", "size": "720P", "aspect_ratio": aspect_ratio, "n": 1})
                response.raise_for_status()
                video_id = response.json()["video_id"]
                while True:
                    await asyncio.sleep(10)
                    response = await client.get(base + "/agnesapi", headers=headers, params={"video_id": video_id, "model_name": model})
                    response.raise_for_status()
                    result = response.json()
                    if result.get("status") == "failed":
                        raise ValueError("generation failed")
                    if result.get("status") == "completed":
                        url = result["url"]
                        if not url.startswith("https://"):
                            raise ValueError("invalid URL")
                        video = await client.get(url)
                        video.raise_for_status()
                        raw = video.content
                        if len(raw) < 12 or raw[4:8] != b"ftyp":
                            raise ValueError("invalid MP4")
                        return raw, model
    except (httpx.HTTPError, ValueError, KeyError, TypeError, TimeoutError):
        raise HTTPException(502, "Agnes não retornou vídeo válido.") from None
