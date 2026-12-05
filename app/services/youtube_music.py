"""Resolve requested songs to specific YouTube videos."""
import asyncio
import html
import json
import logging
import os
import re
from difflib import SequenceMatcher
from urllib.parse import parse_qs, urlencode, urlsplit

from app.services.music_catalog import CATALOG, Track, catalog_match, normalized
from app.tools.ferramentas import DDGS, FerramentasAshley
import httpx

logger = logging.getLogger(__name__)

_PATTERN = re.compile(
    r'^(?:(?:ashley|ashen)[, ]+)?(?:por favor[, ]+)?'
    r'(?P<action>toque|toca|tocar|play|reproduza|reproduzir|coloque|coloca|quero ouvir|'
    r'procure no youtube|pesquise no youtube)\s+(?P<query>.+)$',
    re.I,
)
_VIDEO_ID = re.compile(r'[A-Za-z0-9_-]{11}')
_ALTERNATE = {'cover', 'karaoke', 'reaction', 'tutorial', 'remix', 'legendado', 'live', 'shorts', 'fan'}


def _words(text):
    return normalized(re.sub(r"['’]", "", text)).split()


def _similarity(left, right):
    left, right = "".join(_words(left)), "".join(_words(right))
    if not left or not right:
        return 0.0
    if left == right:
        return 1.0
    if min(len(left), len(right)) < 5:
        return 0.0
    return SequenceMatcher(None, left, right, autojunk=False).ratio()


def _video_id(url):
    try:
        parts = urlsplit(url)
    except (ValueError, TypeError):
        return None
    if parts.scheme != 'https':
        return None
    if parts.netloc in {'www.youtube.com', 'youtube.com', 'm.youtube.com', 'music.youtube.com'}:
        if parts.path == '/watch':
            video = parse_qs(parts.query).get('v', [''])[0]
        elif parts.path.startswith('/embed/'):
            video = parts.path.removeprefix('/embed/')
        else:
            return None
    elif parts.netloc == 'youtu.be':
        video = parts.path.removeprefix('/')
    else:
        return None
    return video if _VIDEO_ID.fullmatch(video) else None


def _candidate_tracks(results, query, style):
    requested_alternates = set(_words(query)) & _ALTERNATE
    for result in results:
        video = _video_id(result.get("url", ""))
        raw = html.unescape(result.get("titulo") or "")
        if not video or (set(_words(raw)) & _ALTERNATE) - requested_alternates:
            continue
        clean = re.sub(r"\s+[-–—|]\s+YouTube\s*$", "", raw, flags=re.I)
        clean = re.sub(
            r"\s*[\[(](?:(?:official|oficial)\s+(?:music\s+)?(?:audio|video)|"
            r"(?:audio|video)\s+oficial|lyrics|visualizer|hd|remastered[^\])]*|"
            r"official\s+lyric\s+video|audio|video|topic)[\])]\s*$",
            "", clean, flags=re.I,
        ).strip()
        sides = re.split(r"\s+[-–—|]\s+", clean, maxsplit=1)
        if len(sides) == 2:
            left, right = (side.strip() for side in sides)
            channel = re.sub(r"\s*-\s*Topic$", "", html.unescape(result.get("artist") or ""), flags=re.I).strip()
            reverse_preferred = bool(channel and _similarity(channel, right) == 1.0)
            yield Track(right[:160], left[:160], style, video), int(not reverse_preferred)
            yield Track(left[:160], right[:160], style, video), int(reverse_preferred)
        elif clean:
            channel = html.unescape(result.get("artist") or "").strip()
            channel = re.sub(r"\s*-\s*Topic$", "", channel, flags=re.I).strip()
            if channel and channel.casefold() != "youtube":
                yield Track(clean[:160], channel[:160], style, video), 1
            else:
                yield Track(clean[:160], "", style, video), 0


def _score(title, artist, track):
    def without_article(value):
        return re.sub(r"^(?:a|o|as|os|the) ", "", " ".join(_words(value)))
    title_score = max(_similarity(title, track.title), _similarity(without_article(title), without_article(track.title)))
    if artist:
        artist_score = _similarity(artist, track.artist)
        if artist_score < 0.80 or title_score < 0.76:
            return 0.0
        return (title_score + artist_score) / 2
    if not track.artist:
        return title_score
    # A request can put the performer before or after the song title.
    words = _words(title)
    # A voice transcript can split or join the artist's name.
    artist_length = len(_words(track.artist))
    scores = [title_score]
    for split in range(max(1, artist_length - 1), min(len(words), artist_length + 2)):
        scores.extend((
            _score(" ".join(words[split:]), " ".join(words[:split]), track),
            _score(re.sub(r" (?:do|da|de|por)$", "", " ".join(words[:-split])), " ".join(words[-split:]), track),
        ))
    return max(scores)


def _best_match(title, artist, candidates):
    by_video = {}
    for track, preference in candidates:
        score = _score(title, artist, track)
        if score < 0.84:
            continue
        entry = (score, preference, track)
        previous = by_video.get(track.video_id)
        if previous is None or entry[:2] > previous[:2]:
            by_video[track.video_id] = entry

    ranked = sorted(by_video.values(), key=lambda entry: entry[:2], reverse=True)
    if not ranked:
        return None, False
    score, _, best = ranked[0]
    for other_score, _, other in ranked[1:]:
        if score - other_score >= 0.055:
            break
        if best.key != other.key:
            return None, True
    return best, False


def parse_music_request(message):
    match = _PATTERN.fullmatch(message.strip())
    if not match:
        return None
    query = re.sub(r'\s+(?:no|pelo) youtube[.!?]*$', '', match['query'], flags=re.I).strip(' .!?')
    if not query or len(query) > 300 or '\n' in query:
        return None
    if re.match(r'^(?:o alarme|um alarme|a câmera|o arquivo|a luz|o vídeo da câmera|o código)\b', query, re.I):
        return None

    return match["action"].casefold(), query


def _split_track(query):
    for pattern in (r"\s+[-–—]\s+",):
        parts = re.split(pattern, query, maxsplit=1, flags=re.I)
        if len(parts) == 2 and all(part.strip() for part in parts):
            return tuple(part.strip() for part in parts)
    return query, ""


def canonical_artist(name):
    artists = {track.artist for group in CATALOG.values() for track in group}
    ranked = sorted(((_similarity(name, a), a) for a in artists), reverse=True)
    if ranked and ranked[0][0] >= 0.88 and (len(ranked) == 1 or ranked[0][0] - ranked[1][0] >= 0.07):
        return ranked[0][1]
    return ""


def is_catalog_artist(name):
    return bool(canonical_artist(name))


def _artist_tracks(name, candidates, known_performer):
    """Select distinct recordings credited to a clearly identified performer."""
    by_title = {}
    for track, orientation in candidates:
        if not orientation and not known_performer:
            continue
        if _similarity(name, track.artist) < 0.88 or _similarity(name, track.title) == 1.0:
            continue
        title = "".join(_words(track.title))
        if title not in by_title and all(track.video_id != picked.video_id for picked in by_title.values()):
            by_title[title] = track
    return list(by_title.values())[:5]


async def _youtube_api_results(query):
    """Official search, restricted to music videos that allow embedding."""
    key = os.getenv("YOUTUBE_API_KEY", "").strip()
    if not key:
        return []
    async with httpx.AsyncClient(timeout=4.0) as client:
        response = await client.get("https://www.googleapis.com/youtube/v3/search", params={
            "key": key, "part": "snippet", "type": "video", "q": query,
            "videoCategoryId": "10", "videoEmbeddable": "true",
            "videoSyndicated": "true", "maxResults": 10,
            "regionCode": os.getenv("YOUTUBE_REGION_CODE", "BR"),
        })
        response.raise_for_status()
        return [
            {"titulo": item["snippet"]["title"],
             "url": "https://www.youtube.com/watch?v=" + item["id"]["videoId"],
             "artist": item["snippet"].get("channelTitle", "")}
            for item in response.json().get("items", [])
            if item.get("id", {}).get("videoId") and item.get("snippet", {}).get("title")
        ]


async def _video_search_results(query):
    """Independent video index, used without a paid API or when it fails."""
    if DDGS is None:
        return []
    rows = await asyncio.to_thread(lambda: DDGS(timeout=4).videos(
        query, max_results=10, safesearch="moderate"))
    return [
        {"titulo": row.get("title", ""), "url": row.get("content") or row.get("embed_url", ""),
         "artist": row.get("uploader", "")}
        for row in rows
    ]


def _youtube_page_rows(document):
    """Extract bounded video candidates from public search page metadata."""
    marker = re.search(r'(?:var\s+)?ytInitialData\s*=\s*', document)
    if not marker:
        return []
    data, _ = json.JSONDecoder().raw_decode(document[marker.end():])
    rows, seen, pending = [], set(), [data]
    def text_value(value):
        return value.get("simpleText") or "".join(run.get("text", "") for run in value.get("runs", []))
    while pending and len(rows) < 20:
        node = pending.pop()
        if isinstance(node, list):
            pending.extend(reversed(node))
        elif isinstance(node, dict):
            video = node.get("videoRenderer")
            if isinstance(video, dict):
                vid = video.get("videoId", "")
                if _VIDEO_ID.fullmatch(vid) and vid not in seen and video.get("lengthText"):
                    seen.add(vid)
                    rows.append({"titulo": text_value(video.get("title", {})),
                                 "artist": text_value(video.get("ownerText", {})),
                                 "url": "https://www.youtube.com/watch?v=" + vid})
            else:
                pending.extend(reversed(list(node.values())))
    return rows


async def _youtube_page_results(query):
    # Public page only; no cookies, private endpoints or downloading audio.
    async with httpx.AsyncClient(timeout=6.0, follow_redirects=False) as client:
        response = await client.get("https://www.youtube.com/results",
                                    params={"search_query": query, "hl": "pt", "gl": "BR"},
                                    headers={"Accept-Language": "pt-BR,pt;q=0.9"})
        response.raise_for_status()
        return _youtube_page_rows(response.text)


async def _web_search_results(provider, query):
    result = await provider.pesquisar_web(query, limite=8)
    if not result.sucesso:
        logger.info("music_search provider=web status=no_results")
    return result.dados if result.sucesso else []


async def _attempt_search(name, lookup, operation, timeout):
    try:
        async with asyncio.timeout(timeout):
            rows = await operation(lookup)
        logger.info("music_search provider=%s status=ok count=%d", name, len(rows))
        return rows
    except Exception as exc:
        # Exception messages may include URLs/credentials: log only the class.
        logger.warning("music_search provider=%s status=failed error=%s", name, type(exc).__name__)
        return []


async def _semantic_music_query(query):
    """Use the configured model only to reformulate a query, never to invent video IDs."""
    if not os.getenv("GEMINI_API_KEY", "").strip():
        return ""
    try:
        from google import genai
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        try:
            async with asyncio.timeout(7):
                response = await client.aio.models.generate_content(
                    model="gemini-2.5-flash",
                    contents="Correct this music search's spelling and phonetic transcription. Return only the likely artist and song name, or only artist if no song requested. Never answer with URL or video ID. If uncertain return the original. Query: " + json.dumps(query, ensure_ascii=False))
            corrected = (response.text or "").strip()
            if 0 < len(corrected) <= 160 and "\n" not in corrected and "http" not in corrected.lower():
                return corrected
        finally:
            await client.aio.aclose()
    except Exception as exc:
        logger.warning("music_search provider=semantic status=failed error=%s", type(exc).__name__)
    return ""


async def resolve_track(query, artist="", style=""):
    tracks = await resolve_music_selection(query, artist, style, allow_artist=False)
    return tracks[0] if tracks else None


async def resolve_music_selection(query, artist="", style="", *, allow_artist=True, semantic_retry=True):
    query = re.sub(r"^(?:qualquer uma|qualquer música|qualquer musica|uma música|uma musica|músicas|musicas|dê músicas|de musicas|de músicas)\s+(?:do|da|de)\s+", "", query.strip(), flags=re.I)
    known = catalog_match(f"{query} {artist}".strip())
    if known and known.video_id:
        return [known]
    title, artist = (query, artist) if artist else _split_track(query)
    if known:
        title, artist, style = known.title, known.artist, known.style
    original_title = title
    if allow_artist and not artist and not known:
        title = canonical_artist(title) or title
    query_text = f"{title} {artist}".strip()
    catalog = [(track, 2) for group in CATALOG.values() for track in group if track.video_id]
    candidates = []
    if not known:
        ranked = [(t, pref) for t, pref in catalog if _score(title, artist, t) >= 0.94]
        local_match, ambiguous = _best_match(title, artist, ranked)
        if local_match and not ambiguous and len(_words(title)) >= 3 and not (
            not artist and _similarity(title, local_match.artist) == 1.0
        ):
            return [local_match]
    artist_only = allow_artist and not artist and not known
    known_performer = artist_only and is_catalog_artist(title)
    if known_performer:
        local = _artist_tracks(title, catalog, True)
        complete = all(t.video_id for group in CATALOG.values() for t in group if _similarity(t.artist, title) == 1.0)
        if (len(local) >= 2 and (complete or _similarity(original_title, title) < 1.0)) or (local and _similarity(title, "Journey") == 1.0):
            return local
    retry_text = re.sub(r"([^\W\d_])\1+", r"\1", query_text, flags=re.I)
    provider = FerramentasAshley()
    terms = f"{query_text} maiores sucessos official music video" if known_performer else f"{query_text} música"
    # Each source has its own timeout, so a stalled provider cannot consume
    # the entire search budget. Do not launch further requests after a match.
    attempts = []
    if os.getenv("YOUTUBE_API_KEY", "").strip():
        attempts.append(("youtube_api", query_text, _youtube_api_results, 5))
    attempts.append(("web", f"{terms} site:youtube.com/watch",
                     lambda q: _web_search_results(provider, q), 5))
    if retry_text != query_text:
        attempts.append(("web_retry", f"{retry_text} música site:youtube.com/watch",
                         lambda q: _web_search_results(provider, q), 4))
    attempts.extend([
        ("video", f"{query_text} official audio", _video_search_results, 5),
        ("web_alternate", f"{query_text} official audio youtube",
         lambda q: _web_search_results(provider, q), 4),
        ("youtube_public", f"{query_text} official audio", _youtube_page_results, 7),
    ])
    for name, lookup, operation, timeout in attempts:
        rows = await _attempt_search(name, lookup, operation, timeout)
        candidates.extend(_candidate_tracks(rows, query_text, style))
        if artist_only:
            picks = _artist_tracks(title, candidates, known_performer)
            if len(picks) >= 2:
                return picks
            if known_performer:
                continue
        match, ambiguous = _best_match(title, artist, candidates + catalog)
        if match and not (artist_only and _similarity(title, match.artist) == 1.0):
            return [match]
        if ambiguous:
            return []
    if artist_only:
        picks = _artist_tracks(title, candidates + catalog, known_performer)
        if picks and (known_performer or len(picks) >= 2):
            return picks
    match, ambiguous = _best_match(title, artist, candidates + catalog)
    if match and not (artist_only and _similarity(title, match.artist) == 1.0):
        return [match]
    if semantic_retry and not ambiguous:
        corrected = await _semantic_music_query(query_text)
        if corrected and normalized(corrected) != normalized(query_text):
            return await resolve_music_selection(corrected, style=style, allow_artist=allow_artist, semantic_retry=False)
    return []


async def music_request(message):
    parsed = parse_music_request(message)
    if not parsed and not is_catalog_artist(message) and not catalog_match(message):
        return None
    action, query = parsed or ("toca", message)
    if action.startswith(("procure", "pesquise")):
        return {
            "answer": "Encontrei uma busca para essa faixa.",
            "youtube_url": "https://www.youtube.com/results?" + urlencode({"search_query": query}),
            "model": "youtube-search-link",
        }
    tracks = await resolve_music_selection(query)
    if tracks:
        answer = f"Vamos de {tracks[0].artist}." if len(tracks) > 1 else f"Encontrei {tracks[0].title}."
        return {"answer": answer, "music_action": True, "queue": [track.payload() for track in tracks]}
    return {
        "answer": "Qual é o artista ou o nome completo da faixa?",
        "music_action": True,
    }
