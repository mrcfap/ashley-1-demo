import os
import tempfile
from datetime import datetime
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from app.API.music_router import router
from app.security import auth
from app.services import music_library
from app.services.youtube_music import resolve_music_selection, _video_id
from app.tools.ferramentas import ResultadoFerramenta

ACCOUNT = {"user_id": 1, "full_name": "Marcelo", "age_group": "adult",
           "access_ready": True, "is_admin": True}

def row(title, video, artist=""):
    return {"titulo": title, "url": "https://youtu.be/" + video, "artist": artist}


class FallbackTests(IsolatedAsyncioTestCase):
    async def test_offline_reported_queries(self):
        with patch("app.services.youtube_music.FerramentasAshley.pesquisar_web",
                   new=AsyncMock(side_effect=RuntimeError("offline"))) as web:
            for query in ("free bird", "lynyrd skynyrd free bird", "Free Bird - Lynyrd Skynyrd"):
                with self.subTest(query=query):
                    tracks = await resolve_music_selection(query)
                    self.assertEqual(tracks[0].video_id, "0LwcvjNJTuM")
            tracks = await resolve_music_selection("Lynyrd Skynyrd")
            self.assertEqual([t.video_id for t in tracks], ["0LwcvjNJTuM", "-35W_FWCT9Q"])
            web.assert_not_awaited()

    async def test_official_api_returns_title_from_topic_channel(self):
        with patch.dict(os.environ, {"YOUTUBE_API_KEY": "fake"}), patch(
            "app.services.youtube_music._youtube_api_results",
            new=AsyncMock(return_value=[row("A New Song (Audio)", "aaaaaaaaaaa", "An Artist - Topic")])
        ), patch("app.services.youtube_music.FerramentasAshley.pesquisar_web", new=AsyncMock()) as web:
            picked = await resolve_music_selection("A New Song", "An Artist")
            self.assertEqual((picked[0].title, picked[0].artist), ("A New Song", "An Artist"))
            web.assert_not_awaited()

    async def test_api_and_web_fail_video_index_succeeds(self):
        with patch.dict(os.environ, {"YOUTUBE_API_KEY": "fake"}), patch(
            "app.services.youtube_music._youtube_api_results", new=AsyncMock(side_effect=TimeoutError)
        ), patch("app.services.youtube_music.FerramentasAshley.pesquisar_web",
                 new=AsyncMock(return_value=ResultadoFerramenta(False, []))), patch(
            "app.services.youtube_music._video_search_results",
            new=AsyncMock(return_value=[row("A Band - The Song (Audio)", "aaaaaaaaaaa"),
                                        row("A Band - The Song (Karaoke)", "bbbbbbbbbbb")])
        ):
            picked = await resolve_music_selection("The Song", "A Band")
            self.assertEqual([t.video_id for t in picked], ["aaaaaaaaaaa"])

    async def test_alternate_query_without_site_filter(self):
        with patch.dict(os.environ, {"YOUTUBE_API_KEY": ""}), patch(
            "app.services.youtube_music.FerramentasAshley.pesquisar_web",
            new=AsyncMock(side_effect=[ResultadoFerramenta(False, []),
                                      ResultadoFerramenta(True, [row("A Band - The Song", "aaaaaaaaaaa")])])
        ) as web, patch("app.services.youtube_music._video_search_results", new=AsyncMock(return_value=[])):
            picked = await resolve_music_selection("A Band The Song")
            self.assertEqual(picked[0].video_id, "aaaaaaaaaaa")
            self.assertNotIn("site:", web.call_args.args[0])

    async def test_all_sources_fail_without_wrong_track(self):
        with patch.dict(os.environ, {"YOUTUBE_API_KEY": ""}), patch(
            "app.services.youtube_music.FerramentasAshley.pesquisar_web", new=AsyncMock(side_effect=TimeoutError)
        ), patch("app.services.youtube_music._video_search_results", new=AsyncMock(side_effect=RuntimeError)):
            self.assertEqual(await resolve_music_selection("Totally Unknown Song"), [])

    def test_youtube_links_strict(self):
        self.assertEqual(_video_id("https://youtu.be/aaaaaaaaaaa?t=3"), "aaaaaaaaaaa")
        self.assertEqual(_video_id("https://music.youtube.com/watch?v=aaaaaaaaaaa"), "aaaaaaaaaaa")
        self.assertEqual(_video_id("https://www.youtube.com/embed/aaaaaaaaaaa"), "aaaaaaaaaaa")
        self.assertIsNone(_video_id("https://youtube.com.evil.example/watch?v=aaaaaaaaaaa"))
        self.assertIsNone(_video_id("https://www.youtube.com/shorts/aaaaaaaaaaa"))

    def test_router_player_payload_history_playlist_and_proactivity(self):
        app = FastAPI()
        @app.middleware("http")
        async def identity(request: Request, call_next):
            request.state.account = ACCOUNT
            return await call_next(request)
        app.include_router(router)
        now = datetime(2026, 12, 4, 21, tzinfo=ZoneInfo("America/Sao_Paulo"))
        with tempfile.TemporaryDirectory() as tmp, patch.object(auth, "DB", Path(tmp) / "test.sqlite"), patch.dict(
            os.environ, {"DATABASE_URL": "", "ASHLEY_EVOLUTION_OWNER_USER_ID": "1"}
        ), patch.object(music_library, "clock", return_value=now), TestClient(app) as client:
            def command(message, **extras):
                r = client.post("/music/command", json={"message": message, **extras})
                self.assertEqual(r.status_code, 200)
                return r.json()
            track = command("free bird")["queue"][0]
            self.assertEqual(track["video_id"], "0LwcvjNJTuM")
            self.assertEqual(len(command("Lynyrd Skynyrd")["queue"]), 2)
            self.assertEqual(client.post("/music/resolve", json={"track": track}).json()["track"], track)
            for i in range(3):
                playback = str(uuid4())
                data = {"playback_id": playback, "track": track, "action": "played"}
                recorded = client.post("/music/events", json=data).json()
                self.assertEqual(recorded["week_count"], i+1)
            self.assertTrue(recorded["milestone"])
            self.assertIn("3×", command("Quais músicas eu mais ouvi essa semana?")["answer"])
            self.assertIn("rock", client.get("/music/suggestion").json()["answer"])
            command('Cria uma playlist "Meu rock"')
            saved = command("Salva essa música na playlist Meu rock", current=track)["playlist"]
            self.assertIn(track, saved["tracks"])
            self.assertEqual(command("Toca minha playlist Meu rock")["play"], saved)
            for playback in [str(uuid4()), str(uuid4())]:
                client.post("/music/events", json={"playback_id": playback, "track": track, "action": "played"})
                client.post("/music/events", json={"playback_id": playback, "track": track, "action": "skipped"})
            self.assertEqual(command("Free Bird")["confirm_track"], track)
            self.assertEqual(client.post("/music/resolve", json={"track": track}).json(), {"blocked": True})
