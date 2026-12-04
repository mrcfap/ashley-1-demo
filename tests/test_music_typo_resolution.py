from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from app.API.music_router import Command, handle_command
from app.services.youtube_music import music_request, resolve_track
from app.tools.ferramentas import ResultadoFerramenta


def result(title, video_id):
    return {"titulo": title, "url": f"https://www.youtube.com/watch?v={video_id}"}


class MusicTypoTests(IsolatedAsyncioTestCase):
    def search(self, *batches):
        return patch(
            "app.services.youtube_music.FerramentasAshley.pesquisar_web",
            new=AsyncMock(side_effect=[ResultadoFerramenta(bool(batch), batch) for batch in batches]),
        )

    async def test_journey_artist_first_and_duplicate_letters(self):
        with self.search([], [result("Journey - Don't Stop Believin' (Official Audio)", "aaaaaaaaaaa")]) as search:
            track = await resolve_track("journey dont sstop belive")
        self.assertEqual((track.artist, track.title), ("Journey", "Don't Stop Believin'"))
        self.assertGreaterEqual(search.await_count, 1)

    async def test_transcribed_title_and_artist_put_exact_video_in_player_queue(self):
        with self.search([
            result("A Sky Full of Stars - Coldplay (Official Audio)", "bbbbbbbbbbb"),
            result("Coldplay - A Sky Full of Stars (Karaoke)", "ccccccccccc"),
        ]):
            reply = await music_request("Ashley, toca a skai ful of stars - Coldplay")
        self.assertTrue(reply["music_action"])
        self.assertEqual(reply["queue"][0]["video_id"], "bbbbbbbbbbb")
        self.assertEqual(reply["queue"][0]["artist"], "Coldplay")
        self.assertNotIn("youtube_url", reply)

    async def test_two_songs_with_the_same_title_need_clarification(self):
        with self.search([
            result("Train - Drive By (Official Video)", "ddddddddddd"),
            result("Neil Young - Drive By (Official Audio)", "eeeeeeeeeee"),
        ]):
            reply = await music_request("Toca Drive By")
        self.assertIn("artista", reply["answer"])
        self.assertNotIn("queue", reply)
        self.assertNotIn("youtube_url", reply)

    async def test_similar_titles_with_wrong_artist_are_not_selected(self):
        with self.search([result("Queen - Don't Stop Believin' (Official Audio)", "fffffffffff")]):
            track = await resolve_track("Journey Don't Stop Believin'")
        self.assertEqual(track.artist, "Journey")

    async def test_artist_only_queues_multiple_distinct_songs(self):
        with self.search([
            result("Aerosmith - Crazy (Official Video)", "ggggggggggg"),
            result("Aerosmith - Amazing (Official Video)", "hhhhhhhhhhh"),
            result("Aerosmith - Crazy (Official Audio)", "iiiiiiiiiii"),
            result("Aerosmith - Cryin' (Karaoke)", "jjjjjjjjjjj"),
            result("Another Band - Different Song (Official Video)", "kkkkkkkkkkk"),
        ]) as search:
            reply = await music_request("Aerosmith")
        self.assertEqual([track["title"] for track in reply["queue"]], ["Crazy", "Amazing"])
        self.assertTrue(all(track["artist"] == "Aerosmith" for track in reply["queue"]))
        self.assertIn("maiores sucessos", search.call_args.args[0])

    async def test_plain_artist_name_uses_player_queue_in_normal_chat(self):
        with self.search([
            result("Aerosmith - Crazy (Official Video)", "ggggggggggg"),
            result("Aerosmith - Amazing (Official Video)", "hhhhhhhhhhh"),
            result("Aerosmith - Dream On (Official Audio)", "nnnnnnnnnnn"),
        ]), patch("app.API.music_router.library.blocked", return_value={"crazy aerosmith"}):
            reply = await handle_command({"user_id": 1, "full_name": "Marcelo"}, Command(message="Aerosmith"))
        self.assertEqual([track["title"] for track in reply["queue"]], ["Amazing", "Dream On"])
        self.assertNotIn("youtube_url", reply)

    async def test_artist_outside_catalog_also_gets_a_queue(self):
        with self.search([
            result("The Cranberries - Zombie (Official Video)", "lllllllllll"),
            result("The Cranberries - Linger (Official Video)", "mmmmmmmmmmm"),
        ]):
            reply = await music_request("Toca The Cranberries")
        self.assertEqual([track["title"] for track in reply["queue"]], ["Zombie", "Linger"])

    async def test_short_exact_track_still_plays_from_catalog(self):
        with self.search() as search:
            track = await resolve_track("Jump")
        self.assertEqual(track.artist, "Van Halen")
        search.assert_not_awaited()

    async def test_explicit_youtube_search_still_returns_search_link(self):
        with self.search() as search:
            reply = await music_request("Pesquise no YouTube por Journey")
        self.assertEqual(reply["model"], "youtube-search-link")
        search.assert_not_awaited()
