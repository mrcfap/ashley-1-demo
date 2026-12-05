from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch, AsyncMock
from app.API.music_router import Command, handle_command
from app.services.music_catalog import Track

class PersonalMusicTests(IsolatedAsyncioTestCase):
    async def test_delegated_choice_uses_memory_and_excludes_skips(self):
        a = Track("Favorita", "Banda A", "rock", "aaaaaaaaaaa")
        b = Track("Pulada", "Banda B", "rock", "bbbbbbbbbbb")
        def history(uid, **kwargs):
            self.assertEqual(uid, 42)
            return [(a, 4), (b, 12)]
        with patch("app.API.music_router.library.history", side_effect=history), patch("app.API.music_router.library.blocked", return_value={b.key}), patch("app.API.music_router.library.playlists", return_value={}), patch("app.API.music_router.resolve_music_selection", new=AsyncMock()) as search:
            for query in ("toque algo que eu goste", "quero ouvir uma música que eu gosto", "me surpreenda"):
                result = await handle_command({"user_id":42,"full_name":"Marcelo"}, Command(message=query))
                self.assertEqual(result["queue"][0]["video_id"], a.video_id)
                self.assertNotIn(b.key, [t["key"] for t in result["queue"]])
            result = await handle_command({"user_id":42,"full_name":"Marcelo"}, Command(message="toque algo que eu goste",current=a.payload()))
            self.assertNotIn(a.key,[t["key"] for t in result["queue"]])
            search.assert_not_awaited()

    async def test_new_user_has_playable_choice(self):
        with patch("app.API.music_router.library.history", return_value=[]), patch("app.API.music_router.library.blocked", return_value=set()), patch("app.API.music_router.library.playlists", return_value={}):
            reply = await handle_command({"user_id":9,"full_name":"Ana"}, Command(message="toque algo que eu goste"))
            self.assertTrue(reply["queue"][0]["video_id"])
            self.assertIn("vou aprender",reply["answer"])
