"""Fresh information routing, with evidence separated from model-generated text.

No user history, private memory or assistant assertion is sent to the sports feed.
Search snippets are discovery results, never verified live scores. No background
monitor or notification is created by this module.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, date
import logging
import re
import unicodedata
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import httpx

log = logging.getLogger("ashley.chat")
TZ = ZoneInfo("America/Sao_Paulo")
ESPN_SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard"

SPORT = re.compile(r"\b(?:jogos?|partida|partidas|placar|gols?|futebol|classificacao|intercontinental|libertadores|brasileirao|copa do brasil)\b")
SPORT_QUESTION = re.compile(
    r"\b(?:quanto|qual|como|quem|quando|onde|busc\w*|pesquis\w*|procur\w*|"
    r"consult\w*|verifi\w*|atualiz\w*|mostr\w*|veja|est[a]? jogando|ja comecou|"
    r"saiu|terminou|ganhou|andamento|resultado|ao vivo|avise|acompanhe|monitor\w*)\b"
)
SPORT_FACT = re.compile(r"\b(?:placar|gols?|resultado|ao vivo|est[a]? jogando|ja comecou|saiu gol)\b")
TIME_WORD = re.compile(r"\b(?:hoje|agora|atualmente|ontem|amanha|neste momento|em tempo real|ao vivo|atual|vigente|recentes?|ultima[s]?|ultimo[s]?)\b")
NEWS = re.compile(r"\b(?:noticias?|manchetes?|acontecimentos?|noticiario)\b")
FINANCE = re.compile(r"\b(?:cotacao|cotacoes|dolar|euro|bitcoin|ibovespa|selic|inflacao|ipca|acoes|bolsa de valores)\b")
WEATHER = re.compile(r"\b(?:previsao (?:do )?tempo|temperatura|clima|chuva|chover|meteorologia|alerta meteorologico)\b")
MONITOR = re.compile(r"\b(?:me avise|avise me|me notifique|notifique me|monitor\w*|em segundo plano|notificacao)\b")
QUESTION = re.compile(r"\b(?:quanto|quais|qual|como|quem|quando|onde|vai|esta|t[a]?|tem|busc\w*|pesquis\w*|procur\w*|consult\w*|verifi\w*|atualiz\w*|mostr\w*|veja)\b")
NON_SPORT = re.compile(r"\b(?:jogo de (?:xadrez|tabuleiro|cartas|computador|videogame)|programar|desenvolver|criar um jogo|gameplay|aposta|apostar)\b")
CASUAL = re.compile(r"^(?:oi|ola|bom dia|boa tarde|boa noite|como (?:voce|vc|tu) (?:esta|ta)|tudo bem)\b")
PRIVATE_SUBJECT = re.compile(r"\b(?:meu|minha|meus|minhas|voce|vc|pitu|ashley|ashen|axyntora)\b")
_GENERIC_TEAM = {"jogo", "partida", "time", "equipe", "futebol", "campeonato", "copa", "placar", "resultado", "clube", "hoje", "agora"}

# Deliberately bounded to names, not conversational filler.
_PAIR = re.compile(
    r"(?P<a>[a-z0-9][a-z0-9 .'-]{1,55}?)\s+(?:x|vs\.?|contra|enfrenta|enfrentando)\s+"
    r"(?:(?:o|a|os|as)\s+)?(?P<b>[a-z0-9][a-z0-9 .'-]{1,55})"
)
_STOP = re.compile(r"\s+(?:na|no|pela|pelo|pela|para|hoje|agora|esta|ta|ja|ao vivo|em tempo|em andamento|comecou|quanto|qual|que|onde|quando)\b")
_LEFT = re.compile(r"\b(?:jogo|partida|placar|confronto|duelo)\s+(?:(?:do|de|da|entre|d[oae]s|o|a)\s+)?")
_SINGLE = re.compile(r"\b(?:jogo|partida|placar|confronto)\s+(?:do|de|da|d[oae]s)\s+([a-z0-9 .'-]{2,55})")


def norm(value: str) -> str:
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", str(value).lower())
                            if not unicodedata.combining(c)).split())


def _clean_name(value: str) -> str:
    value = re.sub(r"^(?:(?:o|a|os|as|do|da|de)\s+)+", "", value.strip(" .'-"))
    value = _STOP.split(value, maxsplit=1)[0].strip(" .'-")
    if not value or len(value.split()) > 6 or value in _GENERIC_TEAM:
        return ""
    return value


def teams_in(message: str) -> tuple[str, ...]:
    """Extract a user-mentioned event or specific team, never an assistant guess."""
    text = norm(message)[:1500]
    # A GE match URL is also an explicit subject supplied by the user.
    url = re.search(r"https://ge\.globo\.com/[^\s]+/jogo/\d{2}-\d{2}-\d{4}/([a-z0-9-]+)\.ghtml", text)
    if url:
        # GE slugs can contain multiword team names; only extract unambiguous pairs.
        chunks = url[1].split("-")
        if len(chunks) == 2:
            return tuple(chunks)
    for match in _PAIR.finditer(text):
        a = _LEFT.split(match["a"])[-1]
        a = re.split(r"\b(?:assista|vendo|acompanhe|deu|jogando|noticias|noticia|sobre|jogo|partida|o confronto|o duelo|principais)\s+", a)[-1]
        a = re.sub(r"^(?:(?:quanto|como|qual|esta|ta|ficou|foi|o|a|placar|resultado|de|do|da|busque|pesquise|mostre|veja|consulte)\s+)+", "", a)
        a = _clean_name(a)
        b = _clean_name(match["b"])
        if a and b and a != b:
            return a, b
    single = _SINGLE.search(text)
    if single:
        name = _clean_name(single[1])
        if name:
            return (name,)
    return ()


@dataclass(frozen=True)
class ConsultaAtual:
    category: str
    topic: str
    teams: tuple[str, ...] = ()
    monitor_requested: bool = False
    day: date | None = None


def _day(message: str, now: datetime) -> date:
    t = norm(message)
    if re.search(r"\bhoje\b|\bagora\b", t):
        return now.date()
    if re.search(r"\bontem\b", t):
        return now.date() - timedelta(days=1)
    if re.search(r"\bamanha\b", t):
        return now.date() + timedelta(days=1)
    m = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{4}))?\b", t)
    if m:
        try:
            return date(int(m[3] or now.year), int(m[2]), int(m[1]))
        except ValueError:
            pass
    return now.date()


def _user_context(history):
    # Never reuse assistant-written assertions as evidence or send unrelated history.
    return [str(item.get("content", ""))[:1500] for item in history[-16:]
            if isinstance(item, dict) and item.get("role") == "user"]


def classificar(mensagem: str, history=(), *, now: datetime | None = None) -> ConsultaAtual | None:
    now = now or datetime.now(TZ)
    message = norm(mensagem)
    if not message:
        return None
    if CASUAL.search(message) and not (SPORT.search(message) or NEWS.search(message) or FINANCE.search(message) or WEATHER.search(message)):
        return None
    users = _user_context(history)
    teams = teams_in(mensagem)
    past = next((item for item in reversed(users) if SPORT.search(norm(item)) and teams_in(item) and not NON_SPORT.search(norm(item))), "")
    if not past:
        # A short explicit pairing ("Palmeiras x Toluca") also identifies a match.
        past = next((item for item in reversed(users) if len(teams_in(item)) == 2 and not NON_SPORT.search(norm(item))), "")
    pair_today = bool(len(teams) == 2 and TIME_WORD.search(message) and re.match(r"^[A-ZÀ-Ú]", mensagem.strip()) and re.search(r"\s(?:x|vs\.?)\s+[A-ZÀ-Ú]", mensagem) and not re.search(r"\b(?:compare|comparacao|versus|produto|preco|celular|python|java)\b", message))
    sports_hint = bool(pair_today or SPORT.search(message) or re.search(r"\b(?:jogando|enfrentando|enfrenta)\b", message) or (past and len(teams) == 2 and (TIME_WORD.search(message) or SPORT_QUESTION.search(message))))
    sports_followup = bool(past and re.fullmatch(
        r"(?:e )?(?:quanto (?:esta|ta|ficou)|como (?:esta|ta|ficou)|saiu gol|ja comecou|ja terminou|esta jogando ja|e agora|atualize)(?: (?:agora|o jogo|a partida|o placar))*[?!. ]*", message))
    # Do not treat an unrelated comparison ("Python x Java") as sport.
    if not NON_SPORT.search(message) and (
        (sports_hint and (SPORT_QUESTION.search(message) or SPORT_FACT.search(message) or teams)) or
        sports_followup or (past and MONITOR.search(message) and re.search(r"\b(?:gol|placar|partida|jogo)\b", message))
    ):
        if not teams and past:
            teams = teams_in(past)
        topic = " x ".join(teams) if teams else ""
        target_date = _day(message, now)
        if past and not TIME_WORD.search(message) and not re.search(r"\d{1,2}[/-]\d{1,2}", message):
            if re.search(r"\b(?:ontem|amanha)\b|\d{1,2}[/-]\d{1,2}", norm(past)):
                target_date = _day(past, now)
        return ConsultaAtual("sports", topic, teams, bool(MONITOR.search(message)), target_date)

    if NEWS.search(message) and (QUESTION.search(message) or TIME_WORD.search(message) or len(message.split()) < 9):
        category = "news"
    elif FINANCE.search(message) and (TIME_WORD.search(message) or re.search(r"\b(?:cotacao|cotacoes|quanto custa|quanto vale|taxa vigente|preco atual)\b", message)):
        category = "finance"
    elif WEATHER.search(message) and (QUESTION.search(message) or TIME_WORD.search(message) or "previsao do tempo" in message):
        category = "weather"
    elif TIME_WORD.search(message) and QUESTION.search(message) and not PRIVATE_SUBJECT.search(message) and (
        re.search(r"\b(?:presidente|governador|ministro|aconteceu|eleicoes|guerra|noticia|resultado|preco|valor|transito|horario|aberto|fechado|versao|lancamento)\b", message)
    ):
        category = "current"
    else:
        return None
    return ConsultaAtual(category, mensagem.strip()[:500], (), bool(MONITOR.search(message)), _day(message, now))


def _names(competitor):
    team = competitor.get("team") or {}
    return {norm(team.get(key, "")) for key in ("displayName", "shortDisplayName", "name", "location")
            if len(norm(team.get(key, ""))) >= 4}


def _match_name(mentioned, competitor):
    name = norm(mentioned)
    return any(name == alias or (len(name) >= 4 and re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", alias))
               for alias in _names(competitor))


def _score(value):
    # The API sends score strings. Zero is valid ONLY for a confirmed in/post event.
    value = str(value)
    return int(value) if re.fullmatch(r"\d{1,3}", value) else None


def _event_date(value):
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return dt.astimezone(TZ) if dt.tzinfo else None
    except (ValueError, TypeError):
        return None


def _espn_link(event, day):
    for entry in event.get("links", []):
        if not isinstance(entry, dict):
            continue
        url = str(entry.get("href", ""))
        try:
            p = urlsplit(url)
            if p.scheme == "https" and p.hostname in {"www.espn.com", "www.espn.com.br", "espn.com", "espn.com.br"} and not p.username and not p.password:
                return url
        except ValueError:
            pass
    return f"{ESPN_SCOREBOARD}?dates={day:%Y%m%d}&limit=400"


def selecionar_partida(payload, consulta: ConsultaAtual, now: datetime):
    """Match only the requested teams and the date; reject ambiguity or stale/malformed data."""
    matches = []
    events = payload.get("events") if isinstance(payload, dict) else None
    if not isinstance(events, list) or not consulta.teams:
        return None
    for event in events[:800]:
        if not isinstance(event, dict):
            continue
        dt = _event_date(event.get("date"))
        if not dt or dt.date() != consulta.day:
            continue
        competitions = event.get("competitions")
        if not isinstance(competitions, list) or not competitions or not isinstance(competitions[0], dict):
            continue
        game = competitions[0]
        competitors = game.get("competitors")
        if not isinstance(competitors, list) or len(competitors) != 2 or not all(isinstance(x, dict) for x in competitors):
            continue
        # The two mentioned teams must match different competitors.
        if len(consulta.teams) == 2:
            a,b = consulta.teams
            if not ((_match_name(a, competitors[0]) and _match_name(b, competitors[1])) or
                    (_match_name(a, competitors[1]) and _match_name(b, competitors[0]))):
                continue
        elif not any(_match_name(consulta.teams[0], c) for c in competitors):
            continue
        status = game.get("status") or event.get("status") or {}
        typ = status.get("type", {})
        state = typ.get("state")
        if state not in {"pre", "in", "post"}:
            continue
        # A feed reporting live/final before kickoff is inconsistent.
        if state in {"in", "post"} and dt > now + timedelta(minutes=5):
            continue
        if state == "in" and (now - dt) > timedelta(hours=12):
            continue
        order = sorted(competitors, key=lambda x: 0 if x.get("homeAway") == "home" else 1)
        labels = [str(c.get("team", {}).get("displayName") or c.get("team", {}).get("shortDisplayName") or "").strip()[:100] for c in order]
        if not all(labels):
            continue
        scores = [_score(c.get("score", "")) for c in order]
        # No invented scores for scheduled, cancelled or interrupted matches.
        description = str(typ.get("description") or "").strip()[:100]
        if re.search(r"cancel|postpon|abandon|suspend|adiad|cancelad", description + " " + str(typ.get("name", "")), re.I):
            state = "unavailable"
        if state == "post" and typ.get("completed") is not True:
            state = "unavailable"
        if state in {"in", "post"} and any(n is None for n in scores):
            state = "unavailable"
        matches.append({"teams": labels, "scores": scores, "state": state, "date": dt,
                        "clock": str(status.get("displayClock") or "")[:25],
                        "description": description, "url": _espn_link(event, consulta.day)})
    return matches[0] if len(matches) == 1 else None


async def consultar_espn(consulta: ConsultaAtual, now: datetime):
    """Public scoreboard endpoint, best effort; no subscription or key."""
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=4.0), follow_redirects=False) as client:
            response = await client.get(ESPN_SCOREBOARD, params={"dates": consulta.day.strftime("%Y%m%d"), "limit": "400"},
                                        headers={"Accept": "application/json", "Cache-Control": "no-cache"})
            response.raise_for_status()
            # Bound processing in case the provider changes its response.
            if len(response.content) > 8_000_000:
                return None
            return selecionar_partida(response.json(), consulta, now)
    except (httpx.HTTPError, ValueError, TypeError, AttributeError, KeyError):
        log.info("REALTIME sports provider=espn unavailable")
        return None


def _result(answer, sources, now, *, category, status, verified=False, speak=None):
    return {"answer": answer, "speech_text": speak or answer, "web_used": True,
            "web_success": bool(sources), "web_results": len(sources), "web_sources": sources,
            "current_category": category, "current_status": status, "current_verified": verified,
            "checked_at": now.isoformat(), "monitoring_active": False}


def _monitor_note(consulta):
    return ("\nNão há acompanhamento automático em segundo plano nesta conversa. "
            "Posso consultar novamente quando você pedir." if consulta.monitor_requested else "")


def _source(item):
    if not isinstance(item, dict):
        return None
    url = str(item.get("url") or "").strip()
    try:
        p = urlsplit(url)
        host = p.hostname or ""
    except ValueError:
        return None
    if p.scheme not in ("http", "https") or not host or p.username or p.password:
        return None
    title = " ".join(str(item.get("titulo") or host).split())[:250]
    excerpt = " ".join(str(item.get("conteudo") or "").split())[:400]
    if not excerpt:
        return None
    return {"url": url, "titulo": title, "trecho": excerpt, "kind": "search_index", "date": str(item.get("data") or "")[:50]}


async def _busca(ferramentas, query, *, current=False):
    try:
        search = getattr(ferramentas, "pesquisar_web_atual", None) if current else None
        found = await asyncio.wait_for((search or ferramentas.pesquisar_web)(query), timeout=12)
        return [entry for item in (found.dados if found.sucesso else []) if (entry := _source(item))]
    except Exception as exc:
        log.info("REALTIME search unavailable type=%s", type(exc).__name__)
        return []


def _sources_unique(groups, limit=4):
    result = []
    # Prefer independent domains among the first results, without claiming concordance.
    seen_urls, seen_hosts = set(), set()
    remaining = []
    for group in groups:
        for item in group:
            url = item["url"]
            if url in seen_urls:
                continue
            seen_urls.add(url)
            host = (urlsplit(url).hostname or "").removeprefix("www.")
            if host in seen_hosts:
                remaining.append(item)
            else:
                seen_hosts.add(host)
                result.append(item)
    return (result + remaining)[:limit]


def _sport_relevant(item, consulta):
    text = norm(item["titulo"] + " " + item["trecho"] + " " + item["url"].replace("-", " "))
    if not all(re.search(r"(?<!\w)" + re.escape(team) + r"(?!\w)", text) for team in consulta.teams):
        return False
    day = consulta.day
    original = norm(item["titulo"] + " " + item["trecho"] + " " + item["url"] + " " + item.get("date", ""))
    months = ("janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")
    patterns = [
        rf"(?<!\d)0?{day.day}[/.-]0?{day.month}[/.-]{day.year}(?!\d)",
        rf"(?<!\d){day.year}[/.-]0?{day.month}[/.-]0?{day.day}(?!\d)",
        rf"(?<!\d)0?{day.day} de {months[day.month-1]}(?: de)? {day.year}(?!\d)",
    ]
    # No stale match from a previous season, even if the team names coincide.
    return any(re.search(pattern, original) for pattern in patterns)


async def responder_atual(ferramentas, consulta: ConsultaAtual, *, now: datetime | None = None):
    now = now or datetime.now(TZ)
    note = _monitor_note(consulta)
    stamp = f"Consulta às {now:%H:%M} de {now:%d/%m/%Y} (Brasília)."
    if consulta.category == "sports":
        if not consulta.teams:
            return _result("Qual jogo você quer acompanhar? Informe pelo menos um dos times." + note,
                           [], now, category="sports", status="needs_subject")
        try:
            match = await asyncio.wait_for(consultar_espn(consulta, now), timeout=12)
        except Exception as exc:
            log.info("REALTIME sports provider=espn failure=%s",type(exc).__name__)
            match = None
        if match:
            home, away = match["teams"]
            state = match["state"]
            source = {"url": match["url"], "titulo": "ESPN — dados da partida", "trecho": "", "kind": "scoreboard"}
            if state in {"in", "post"}:
                h,a = match["scores"]
                result = f"{home} {h} x {a} {away}."
                detail = "Em andamento" if state == "in" else "Partida encerrada"
                if state == "in" and match["clock"]:
                    detail += f" · relógio da fonte: {match['clock']}"
                answer = f"{result}\n{detail}. Fonte: ESPN (uma fonte de placar). {stamp}" + note
                return _result(answer,[source],now,category="sports",status="live" if state=="in" else "final",
                               verified=True,speak=f"{result} {detail}." + note)
            if state == "pre" and match["date"] > now:
                answer = (f"{home} x {away}: a ESPN ainda mostra a partida como pré-jogo, com início previsto "
                          f"às {match['date']:%H:%M} de {match['date']:%d/%m/%Y} (Brasília). "
                          f"Não consegui confirmar o placar nem se a bola já rolou. {stamp}" + note)
                return _result(answer,[source],now,category="sports",status="scheduled")
        # Index search identifies the fixture, but never upgrades a snippet to a live score.
        subject = f"{consulta.topic} futebol {consulta.day:%d/%m/%Y} placar ao vivo"
        groups = await asyncio.gather(_busca(ferramentas, f"site:ge.globo.com {subject}", current=consulta.day==now.date()),
                                      _busca(ferramentas, subject, current=consulta.day==now.date()))
        sources = _sources_unique([[item for item in group if _sport_relevant(item, consulta)] for group in groups], limit=4)
        if match and match["state"] == "pre":
            sources = [source] + sources[:3]
        if sources:
            sources = [{**item, "trecho": ""} for item in sources]
            answer = ("Localizei páginas relacionadas ao confronto, mas não consegui confirmar um placar atualizado. "
                      "Os links abaixo são resultados de pesquisa, não uma leitura em tempo real. "
                      f"{stamp}" + note)
        else:
            answer = ("Não consegui consultar uma fonte de placar para esse confronto agora. "
                      "Isso não significa que a partida não existe. Não vou inventar o resultado. " + stamp + note)
        return _result(answer,sources,now,category="sports",status="unconfirmed")

    query = f"{consulta.topic} {consulta.day:%d/%m/%Y}"
    domain = ("bcb.gov.br" if "banco central" in norm(consulta.topic) or "selic" in norm(consulta.topic)
              else "inmet.gov.br" if consulta.category == "weather" else None)
    queries = [query]
    if domain:
        queries.insert(0, f"site:{domain} {query}")
    else:
        queries.append(f"{query} fonte oficial")
    groups = await asyncio.gather(*(_busca(ferramentas, q, current=consulta.day==now.date()) for q in queries))
    sources = _sources_unique(groups)
    if sources:
        answer = ("Localizei estas informações no índice da pesquisa; não confirmei os dados diretamente nas páginas "
                  "nem a atualização em tempo real. " + stamp + "\n\n" +
                  "\n\n".join(f"{x['titulo']}\n{x['trecho']}" for x in sources) + note)
        speech = "Encontrei resultados com fontes, mas não confirmei a atualização em tempo real. Veja os links na conversa." + note
    else:
        answer = "Não consegui obter informação atualizada de fontes externas agora. " + stamp + note
        speech = answer
    return _result(answer,sources,now,category=consulta.category,status="search_index" if sources else "unavailable",speak=speech)
