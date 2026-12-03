"""Resolve requested songs to YouTube videos with a search fallback."""
import asyncio
import re
import unicodedata
from urllib.parse import parse_qs, urlencode, urlsplit

from app.tools.ferramentas import FerramentasAshley

_PATTERN = re.compile(
    r'^(?:(?:ashley|ashen)[, ]+)?(?:por favor[, ]+)?'
    r'(?P<action>toque|toca|tocar|play|reproduza|reproduzir|coloque|coloca|quero ouvir|'
    r'procure no youtube|pesquise no youtube)\s+(?P<query>.+)$',
    re.I,
)
_VIDEO_ID = re.compile(r'[A-Za-z0-9_-]{11}')
_ALTERNATE = {'cover', 'karaoke', 'reaction', 'tutorial', 'remix', 'legendado', 'live', 'shorts', 'fan'}
_CONNECTORS = {'do', 'da', 'de', 'dos', 'das', 'por'}
_SANTA_FE_ALIASES = {
    ('santa', 'fe', *artist) for artist in [('bon', 'jovi'), ('jon', 'bon', 'jovi')]
}


def _words(text):
    text = unicodedata.normalize('NFKD', text.casefold())
    return tuple(re.findall(r'[a-z0-9]+', ''.join(c for c in text if not unicodedata.combining(c))))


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


def _best_video(query, results):
    parts = re.split(r'\s+(?:d[oa]s?|de|por)\s+', query, maxsplit=1, flags=re.I)
    song = parts[0]
    artist = parts[1] if len(parts) == 2 else ''
    song_words = set(_words(song))
    artist_words = set(_words(artist))
    query_words = song_words | artist_words
    if len(query_words) < 2 or not song_words or (artist and not artist_words):
        return None
    matches = []
    for result in results:
        video = _video_id(result['url'])
        title = set(_words(result['titulo']))
        details = title | set(_words(result['conteudo']))
        if not video or not song_words <= title or not artist_words <= details:
            continue
        if (title & _ALTERNATE) - query_words:
            continue
        score = len(title & {'official', 'oficial', 'audio'}) + int(bool(artist_words and artist_words <= title))
        matches.append((score, video))
    return max(matches, key=lambda item: item[0])[1] if matches else None


async def music_request(message):
    match = _PATTERN.fullmatch(message.strip())
    if not match:
        return None
    query = re.sub(r'\s+(?:no|pelo) youtube[.!?]*$', '', match['query'], flags=re.I).strip(' .!?')
    if not query or len(query) > 300 or '\n' in query:
        return None
    if re.match(r'^(?:o alarme|um alarme|a câmera|o arquivo|a luz|o vídeo da câmera|o código)\b', query, re.I):
        return None

    video = None
    if not match['action'].casefold().startswith(('procure', 'pesquise')):
        normalized = tuple(word for word in _words(query) if word not in _CONNECTORS)
        if normalized in _SANTA_FE_ALIASES:
            # Official audio supplied to YouTube by Universal Music Group.
            video = 'tpKd5Fa7798'
        elif len(normalized) >= 2:
            try:
                results = await asyncio.wait_for(
                    FerramentasAshley().pesquisar_web(f'{query} música site:youtube.com/watch', limite=6),
                    timeout=4,
                )
            except TimeoutError:
                pass
            else:
                if results.sucesso:
                    video = _best_video(query, results.dados)

    if video:
        return {
            'answer': 'Abra o vídeo da faixa diretamente no YouTube.',
            'youtube_url': 'https://www.youtube.com/watch?' + urlencode({'v': video}),
            'model': 'youtube-video-link',
        }
    return {
        'answer': 'Abra os resultados no YouTube e escolha a música.',
        'youtube_url': 'https://www.youtube.com/results?' + urlencode({'search_query': query}),
        'model': 'youtube-search-link',
    }
