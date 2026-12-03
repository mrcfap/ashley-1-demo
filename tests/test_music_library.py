from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.API.app import app
from app.security import auth
from app.services import music_library
from app.services.music_catalog import catalog_match


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("ASHLEY_EVOLUTION_OWNER_USER_ID", "1")
    monkeypatch.setattr(auth, "DB", tmp_path / "music.sqlite")
    monkeypatch.setattr(auth, "identity", int)
    monkeypatch.setattr(auth, "profile", lambda uid: {
        "user_id": uid, "full_name": "Marcelo Capetta" if uid == 1 else "Ana",
        "age_group": "adult", "access_ready": True, "is_admin": uid == 1,
    })
    return TestClient(app, client=("127.0.0.1", 5000))


def header(user=1):
    return {"Authorization": f"Bearer {user}"}


def command(client, text, **body):
    response = client.post("/music/command", headers=header(), json={"message": text, **body})
    assert response.status_code == 200, response.text
    return response.json()


def event(client, track, action, playback_id):
    response = client.post("/music/events", headers=header(), json={
        "track": track, "action": action, "playback_id": playback_id,
    })
    assert response.status_code == 200, response.text
    return response.json()


def test_weekly_history_and_playlist_creation(client):
    track = command(client, "Ashley, toca Santa Fé - Bon Jovi")["queue"][0]
    assert (track["title"], track["artist"], track["video_id"]) == (
        "Santa Fe", "Jon Bon Jovi", "tpKd5Fa7798"
    )
    playback_ids = [str(uuid4()) for _ in range(4)]
    assert event(client, track, "played", playback_ids[0])["new"]
    assert event(client, track, "played", playback_ids[0])["week_count"] == 1
    assert event(client, track, "played", playback_ids[1])["week_count"] == 2
    assert event(client, track, "played", playback_ids[2])["milestone"]
    assert not event(client, track, "played", playback_ids[3])["milestone"]
    assert "4×" in command(client, "Quais músicas eu mais ouvi essa semana?")["answer"]

    playlist = command(client, "Cria uma playlist nesse estilo", current=track)["offer"]
    assert playlist["name"] == "Rock do Marcelo"
    assert playlist["count"] == 10
    assert {song["style"] for song in playlist["tracks"]} == {"rock"}
    assert command(client, "Toca minha playlist Rock do Marcelo")["play"] == playlist
    other = client.get("/music/playlists", headers=header(2)).json()["playlists"]
    assert "Rock do Marcelo" not in {item["name"] for item in other}


def test_skip_confirmation_and_likes(client):
    track = catalog_match("Santa Fé do Bon Jovi").payload()
    one, two = str(uuid4()), str(uuid4())
    event(client, track, "played", one)
    event(client, track, "skipped", one)
    event(client, track, "skipped", one)
    assert command(client, "Toca Santa Fe")["queue"][0] == track
    event(client, track, "skipped", two)
    assert command(client, "Toca Santa Fe")["confirm_track"] == track
    response = client.post("/music/resolve", headers=header(), json={"track": track})
    assert response.json() == {"blocked": True}
    response = client.post("/music/resolve", headers=header(),
                           json={"track": track, "allow_skipped": True})
    assert response.json()["track"] == track

    favorite = catalog_match("Always").payload()
    playback = str(uuid4())
    event(client, favorite, "played", playback)
    assert event(client, favorite, "liked", playback)["recorded"]
    response = client.get("/music/playlists", headers=header()).json()
    favorites = next(item for item in response["playlists"] if item["style"] == "favoritas")
    assert favorites["tracks"] == [favorite]


def test_entry_suggestion_and_save(client, monkeypatch):
    monkeypatch.setattr(music_library, "clock", lambda _: datetime(
        2026, 12, 3, 21, tzinfo=ZoneInfo("America/Sao_Paulo")
    ))
    response = client.get("/music/suggestion", headers=header())
    assert response.json()["answer"].startswith("Boa noite, Marcelo!")
    assert response.json()["offer"]["name"] == "Noite com o Pitu"
    track = catalog_match("Always").payload()
    playlist = command(client, 'Cria uma playlist "Meu rock"')["offer"]
    saved = command(client, "Salva essa música na playlist Meu rock", current=track)["playlist"]
    assert saved["name"] == playlist["name"]
    assert track in saved["tracks"]


def test_music_chat_entry_and_identity_guard(client):
    data = {"message": "Ashley, toca Santa Fe", "user_id": 1}
    response = client.post("/chat", headers=header(), json=data)
    assert response.status_code == 200
    assert response.json()["music_action"] is True
    response = client.post("/music/command", headers=header(), json={**data, "user_id": 2})
    assert response.status_code == 403
