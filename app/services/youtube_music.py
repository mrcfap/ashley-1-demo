"""Explicit music requests: official YouTube search, no fabricated playback."""
import re
from urllib.parse import urlencode

_PATTERN = re.compile(r'^(?:(?:ashley|ashen)[, ]+)?(?:por favor[, ]+)?(?:toque|toca|tocar|reproduza|reproduzir|coloque|coloca|quero ouvir|procure no youtube|pesquise no youtube)\s+(.+)$', re.I)

def music_request(message):
    match = _PATTERN.fullmatch(message.strip())
    if not match:
        return None
    query = re.sub(r'\s+(?:no|pelo) youtube[.!?]*$', '', match[1], flags=re.I).strip(' .!?')
    if not query or len(query) > 300 or '\n' in query:
        return None
    # Avoid intercepting common non-musical commands.
    if re.match(r'^(?:o alarme|um alarme|a câmera|o arquivo|a luz|o vídeo da câmera|o código)\b', query, re.I):
        return None
    return {'answer': 'Abra os resultados no YouTube e escolha a música. A reprodução acontece no YouTube.',
            'youtube_url': 'https://www.youtube.com/results?' + urlencode({'search_query': query}),
            'model': 'youtube-search-link'}
