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
