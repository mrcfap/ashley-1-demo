from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch
from app.services.youtube_music import resolve_music_selection, canonical_artist

class SemanticMusicTests(IsolatedAsyncioTestCase):
    async def test_reported_queries_offline(self):
        with patch("app.services.youtube_music._attempt_search", new=AsyncMock(return_value=[])):
            tracks = await resolve_music_selection("garatos podres aos fuzilados da csn")
            self.assertEqual(tracks[0].video_id, "emPLsTmUXNs")
            tracks = await resolve_music_selection("aeroa smith")
            self.assertEqual({t.artist for t in tracks}, {"Aerosmith"})
            self.assertGreaterEqual(len(tracks),2)

    async def test_gemini_reformulates_unknown_request_then_searches(self):
        async def search(name, text, operation, timeout):
            return [{"titulo":"Banda Teste - Música Exemplo", "url":"https://www.youtube.com/watch?v=abcdefghijk"}] if "Banda Teste" in text else []
        with patch("app.services.youtube_music._attempt_search", side_effect=search), patch("app.services.youtube_music._semantic_music_query", new=AsyncMock(return_value="Banda Teste Música Exemplo")) as model:
            tracks = await resolve_music_selection("banta tex musica ezemplo")
            self.assertEqual(tracks[0].video_id,"abcdefghijk")
            model.assert_awaited_once()

    def test_artist_approximation(self):
        self.assertEqual(canonical_artist("aeroa smith"),"Aerosmith")
        self.assertEqual(canonical_artist("um assunto qualquer"),"")
