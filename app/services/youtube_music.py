"""Resolve requested songs to specific YouTube videos."""
import asyncio
import re
from difflib import SequenceMatcher
from urllib.parse import parse_qs, urlencode, urlsplit

from app.services.music_catalog import CATALOG, Track, catalog_match, normalized
from app.tools.ferramentas import FerramentasAshley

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
    except ValueError:
        return None
    if parts.scheme != 'https' or parts.netloc not in {'www.youtube.com', 'youtube.com', 'm.youtube.com'}:
        return None
    if parts.path != '/watch':
        return None
    video = parse_qs(parts.query).get('v', [''])[0]
    return video if _VIDEO_ID.fullmatch(video) else None


def _candidate_tracks(results, query, style):
    requested_alternates = set(_words(query)) & _ALTERNATE
    for result in results:
        video = _video_id(result.get("url", ""))
        raw = result.get("titulo", "")
        if not video or (set(_words(raw)) & _ALTERNATE) - requested_alternates:
            continue
        clean = re.sub(r"\s+[-–—|]\s+YouTube\s*$", "", raw, flags=re.I)
        clean = re.sub(
            r"\s*[\[(](?:(?:official|oficial)\s+(?:music\s+)?(?:audio|video)|"
            r"(?:audio|video)\s+oficial|lyrics|visualizer|hd|remastered[^\])]*|"
            r"official\s+lyric\s+video|audio|topic)[\])]\s*$",
            "", clean, flags=re.I,
        ).strip()
        sides = re.split(r"\s+[-–—|]\s+", clean, maxsplit=1)
        if len(sides) == 2:
            left, right = (side.strip() for side in sides)
            yield Track(right[:160], left[:160], style, video), 1
            yield Track(left[:160], right[:160], style, video), 0
        elif clean:
            yield Track(clean[:160], "", style, video), 0


def _score(title, artist, track):
    title_score = _similarity(title, track.title)
    if artist:
        artist_score = _similarity(artist, track.artist)
        if artist_score < 0.80 or title_score < 0.76:
            return 0.0
        return (title_score + artist_score) / 2
    if not track.artist:
        return title_score
    # A request can put the performer before or after the song title.
    words = _words(title)
    artist_length = len(_words(track.artist))
    if len(words) <= artist_length:
        return title_score
    return max(
        title_score,
        _score(" ".join(words[artist_length:]), " ".join(words[:artist_length]), track),
        _score(" ".join(words[:-artist_length]), " ".join(words[-artist_length:]), track),
    )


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
    for pattern in (r"\s+[-–—]\s+", r"\s+(?:do|da|por)\s+"):
        parts = re.split(pattern, query, maxsplit=1, flags=re.I)
        if len(parts) == 2 and all(part.strip() for part in parts):
            return tuple(part.strip() for part in parts)
    return query, ""


def is_catalog_artist(name):
    return any(_similarity(name, track.artist) == 1.0 for group in CATALOG.values() for track in group)


def _artist_tracks(name, candidates, known_performer):
    """Select distinct recordings credited to a clearly identified performer."""
    by_title = {}
    for track, orientation in candidates:
        if not orientation and not known_performer:
            continue
        if _similarity(name, track.artist) != 1.0 or _similarity(name, track.title) == 1.0:
            continue
        title = "".join(_words(track.title))
        if title not in by_title and all(track.video_id != picked.video_id for picked in by_title.values()):
            by_title[title] = track
    return list(by_title.values())[:5]


async def resolve_track(query, artist="", style=""):
    tracks = await resolve_music_selection(query, artist, style, allow_artist=False)
    return tracks[0] if tracks else None


async def resolve_music_selection(query, artist="", style="", *, allow_artist=True):
    query = re.sub(r"^(?:qualquer uma|qualquer música|qualquer musica|uma música|uma musica|músicas|musicas|dê músicas|de musicas|de músicas)\s+(?:do|da|de)\s+", "", query.strip(), flags=re.I)
    known = catalog_match(f"{query} {artist}".strip())
    if known and known.video_id:
        return [known]
    title, artist = (query, artist) if artist else _split_track(query)
    if known:
        title, artist, style = known.title, known.artist, known.style
    query_text = f"{title} {artist}".strip()
    catalog = [(track, 2) for group in CATALOG.values() for track in group if track.video_id]
    candidates = []
    artist_only = allow_artist and not artist and not known
    known_performer = artist_only and is_catalog_artist(title)
    if known_performer:
        local = _artist_tracks(title, catalog, True)
        if len(local) >= 2 or (local and _similarity(title, "Journey") == 1.0):
            return local
    retry_text = re.sub(r"([^\W\d_])\1+", r"\1", query_text, flags=re.I)
    queries = dict.fromkeys((query_text, retry_text))
    provider = FerramentasAshley()
    try:
        async with asyncio.timeout(5):
            for lookup in queries:
                terms = f"{lookup} maiores sucessos official music video" if known_performer else f"{lookup} música"
                result = await provider.pesquisar_web(f"{terms} site:youtube.com/watch", limite=8)
                if result.sucesso:
                    candidates.extend(_candidate_tracks(result.dados, query_text, style))

                if artist_only:
                    picks = _artist_tracks(title, candidates + catalog, known_performer)
                    if len(picks) >= 2:
                        return picks
                    if known_performer:
                        continue
                match, ambiguous = _best_match(title, artist, candidates + catalog)
                if match and not (artist_only and _similarity(title, match.artist) == 1.0):
                    return [match]
                if ambiguous:
                    return []
    except TimeoutError:
        pass
    if artist_only:
        picks = _artist_tracks(title, candidates + catalog, known_performer)
        if known_performer or len(picks) >= 2:
            return picks
    match, _ = _best_match(title, artist, candidates + catalog)
    if match and not (artist_only and _similarity(title, match.artist) == 1.0):
        return [match]
    return []


async def music_request(message):
    parsed = parse_music_request(message)
    if not parsed and not is_catalog_artist(message):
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
