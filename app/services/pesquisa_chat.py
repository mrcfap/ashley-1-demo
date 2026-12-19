"""Respostas de pesquisa explícita ancoradas no retorno da ferramenta."""
import asyncio
import re
from urllib.parse import urlsplit
from app.services.personal_facts import norm


PEDIDO_WEB = re.compile(
    r'\b(?:pesquise|procure|busque)\b.{0,80}\b(?:web|internet|site|agora)\b'
    r'|\b(?:use|acione|faça|execute)\s+(?:(?:uma|a)\s+)?pesquisa web\b|\bconsulte\s+(?:o|a)\s+site\b', re.I | re.S,
)


def memory_requested(message):
    return bool(re.search(r"\bmem[oó]ria(?:s)?\b", message, re.I))


def explicit_search(message):
    text = message.strip()
    if PEDIDO_WEB.search(text):
        return True
    if re.match(r"^(?:(?:ashley|ashen|vocês|os dois)[, ]+)?(?:pesquise|procure|busque|search|investiga)\b", text, re.I):
        return not (memory_requested(text) and not re.search(r"\b(?:web|internet|tamb[eé]m|de novo)\b", text, re.I))
    return False


def search_target(message, history=()):
    """Remove conversational commands; do not export account context to search."""
    text = message.strip().rstrip("?.!")
    text = re.sub(r"^(?:(?:ashley|ashen|vocês|os dois)[, ]+)?(?:pesquise|procure|busque|search|investiga)(?:\s+de novo|\s+novamente)?", "", text, flags=re.I).strip()
    text = re.sub(r"^(?:e\s+)?(?:tamb[eé]m\s+)?(?:busque|procure|consulte|pesquise)?\s*(?:em|na|nas)\s+(?:(?:sua|suas|minha|minhas)\s+)?mem[oó]rias?\s*(?:sobre|por|:)?\s*", "", text, flags=re.I)
    text = re.sub(r"^(?:na (?:web|internet)|sobre|por|a respeito de|quem [ée])\s+", "", text, flags=re.I)
    text = re.sub(r"\s+e\s+(?:tamb[eé]m\s+)?(?:busque|procure|consulte)\s+(?:em|na)\s+(?:sua |minha )?mem[oó]ria.*$", "", text, flags=re.I)
    text = text.strip(" ,:.!?")
    if norm(text) in {"", "de novo", "novamente", "agora", "na web agora", "na internet agora", "isso"}:
        for item in reversed(history[-8:]):
            if item.get("role") != "user":
                continue
            m = re.fullmatch(r"quem [ée] (.{2,150})[?!.]?", item.get("content", "").strip(), re.I)
            if m:
                return m[1].strip(" ?!.")
    return text[:300]


def name_query(target):
    # A bounded entity query, e.g. an author or public name; exact matching avoids unrelated indexed snippets.
    return bool(re.fullmatch(r"[^\W\d_]+(?:[-' ][^\W\d_]+){1,5}", target, re.UNICODE) and all(x[:1].isupper() for x in target.split() if x.casefold() not in {"de","da","do","dos","das","e"}))


async def pesquisar_no_chat(ferramentas, mensagem, history=()):
    """Mostra trechos recuperados e seus links sem síntese pelo modelo."""
    dominio = "bcb.gov.br" if re.search(r"\bbanco central do brasil\b", mensagem, re.I) else None
    target = search_target(mensagem, history)
    exact = not dominio and name_query(target)
    consulta = f"site:{dominio} {mensagem}" if dominio else (f'"{target}"' if exact else target or mensagem)
    if dominio and re.search(r"\bselic\b", mensagem, re.I):
        consulta = "site:bcb.gov.br meta Selic vigente última decisão Copom histórico taxas juros"
    dados = []
    try:
        resultado = await asyncio.wait_for(ferramentas.pesquisar_web(consulta), timeout=12)
        if exact and (not resultado.sucesso or not any(norm(target) in norm(str(item.get("titulo",""))+" "+str(item.get("conteudo",""))) for item in resultado.dados)):
            resultado = await asyncio.wait_for(ferramentas.pesquisar_web(consulta + " autor obras"), timeout=10)
    except asyncio.TimeoutError:
        causa = "A pesquisa excedeu o tempo de espera."
    except Exception:
        causa = "A pesquisa externa está temporariamente indisponível."
    else:
        causa = ("A ferramenta não retornou resultados utilizáveis."
                 if not resultado.sucesso else "Não encontrei trechos com link na fonte solicitada." if dominio
                 else "A busca não retornou trechos com link.")
        for item in resultado.dados if resultado.sucesso else ():
            url = str(item.get("url") or "").strip()
            trecho = " ".join(str(item.get("conteudo") or "").split())
            try:
                parsed = urlsplit(url)
                host = parsed.hostname or ""
            except ValueError:
                continue
            if parsed.scheme not in ("http", "https") or not host or parsed.username or parsed.password:
                continue
            if dominio and (parsed.scheme != "https" or not (host == dominio or host.endswith("." + dominio))):
                continue
            if exact and norm(target) not in norm(str(item.get("titulo") or "") + " " + trecho):
                continue
            if not trecho or any(entry["url"] == url for entry in dados):
                continue
            dados.append({"url": url, "trecho": trecho, "titulo": str(item.get("titulo") or host)})
    if dados:
        answer = "Encontrei estes resultados na pesquisa. Os trechos abaixo são do índice da busca:\n\n" + "\n\n".join(
            f'{item["titulo"]}\n{item["trecho"]}\n{item["url"]}' for item in dados[:3]
        )
    else:
        answer = ("Não encontrei resultados relevantes que mencionem "+target+". Isso não demonstra que a pessoa não exista." if exact else causa)
    return {"answer": answer, "web_used": True, "web_success": bool(dados),
            "web_results": len(dados), "web_sources": dados[:3]}
