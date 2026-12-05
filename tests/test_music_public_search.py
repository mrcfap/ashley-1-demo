import json
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch
from app.services.youtube_music import resolve_music_selection, _youtube_page_rows
from app.tools.ferramentas import ResultadoFerramenta

class PublicSearchTests(IsolatedAsyncioTestCase):
    async def test_raul_variants(self):
        with patch("app.services.youtube_music._attempt_search", new=AsyncMock(return_value=[])) as search:
            for query in ("raul meixas ilha da fantasia", "raul seixas ilha da fantasia", "A Ilha da Fantasia do Raul Seixas"):
                tracks = await resolve_music_selection(query)
                self.assertEqual(tracks[0].video_id, "WG7RltfYy58")
            search.assert_not_awaited()

    async def test_public_search_independent_of_ddgs(self):
        data = {"contents":[{"videoRenderer":{"videoId":"abcdefghijk","title":{"runs":[{"text":"A Canção da Lua"}]},"ownerText":{"runs":[{"text":"Banda Exemplo - Topic"}]},"lengthText":{"simpleText":"4:00"}}}]}
        rows = _youtube_page_rows("var ytInitialData = " + json.dumps(data) + ";")
        self.assertEqual(len(rows), 1)
        with patch("app.services.youtube_music._youtube_api_results", new=AsyncMock(return_value=[])), patch(
            "app.services.youtube_music.FerramentasAshley.pesquisar_web", new=AsyncMock(return_value=ResultadoFerramenta(False, []))
        ), patch("app.services.youtube_music._video_search_results", new=AsyncMock(side_effect=TimeoutError)), patch(
            "app.services.youtube_music._youtube_page_results", new=AsyncMock(return_value=rows)
        ):
            tracks = await resolve_music_selection("Banda Exemplo Canção da Lua")
            self.assertEqual(tracks[0].video_id, "abcdefghijk")

    def test_page_without_metadata(self):
        self.assertEqual(_youtube_page_rows("<html>Consent</html>"), [])
