"""Account-scoped music history shared by SQLite and PostgreSQL."""
from contextlib import contextmanager
from datetime import datetime, timedelta
from hashlib import sha256
import os
from threading import Lock
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.security import auth
from app.services.music_catalog import Track, normalized


SCHEMA = (
    """CREATE TABLE IF NOT EXISTS music_listens (
        user_id BIGINT NOT NULL, playback_id TEXT NOT NULL, track_key TEXT NOT NULL,
        title TEXT NOT NULL, artist TEXT NOT NULL, style TEXT NOT NULL, video_id TEXT NOT NULL,
        played_at BIGINT NOT NULL, period TEXT NOT NULL,
        liked INTEGER NOT NULL DEFAULT 0, skipped INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (user_id, playback_id)
    )""",
    """CREATE INDEX IF NOT EXISTS music_listens_user_time
       ON music_listens (user_id, played_at)""",
    """CREATE TABLE IF NOT EXISTS music_playlists (
        user_id BIGINT NOT NULL, name_key TEXT NOT NULL, name TEXT NOT NULL, style TEXT NOT NULL,
        PRIMARY KEY (user_id, name_key)
    )""",
    """CREATE TABLE IF NOT EXISTS music_playlist_tracks (
        user_id BIGINT NOT NULL, name_key TEXT NOT NULL, track_key TEXT NOT NULL,
        title TEXT NOT NULL, artist TEXT NOT NULL, style TEXT NOT NULL, video_id TEXT NOT NULL,
        position INTEGER NOT NULL, PRIMARY KEY (user_id, name_key, track_key)
    )""",
    """CREATE TABLE IF NOT EXISTS music_milestones (
        user_id BIGINT NOT NULL, track_key TEXT NOT NULL, week_start BIGINT NOT NULL,
        PRIMARY KEY (user_id, track_key, week_start)
    )""",
)


_schema_lock = Lock()
_initialized = set()


@contextmanager
def connection():
    url = os.getenv("DATABASE_URL")
    key = sha256(url.encode()).digest() if url else auth.DB
    if key not in _initialized:
        with _schema_lock:
            if key not in _initialized:
                with auth.managed_connect() as conn:
                    for stmt in SCHEMA:
                        conn.execute(stmt)
                _initialized.add(key)
    with auth.managed_connect() as conn:
        yield conn


def clock(timezone):
    try:
        zone = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError):
        zone = ZoneInfo("America/Sao_Paulo")
    return datetime.now(zone)


def period(now):
    if 5 <= now.hour < 12:
        return "manhã"
    if 12 <= now.hour < 18:
        return "tarde"
    return "noite"


def week_start(now):
    return int((now - timedelta(days=now.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    ).timestamp())


def record(uid, playback_id, action, track, now):
    with connection() as conn:
        if action == "played":
            if track is None:
                return {}
            inserted = conn.execute(
                """INSERT INTO music_listens
                   (user_id, playback_id, track_key, title, artist, style, video_id, played_at, period)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING""",
                (uid, playback_id, track.key, track.title, track.artist, track.style,
                 track.video_id, int(now.timestamp()), period(now)),
            ).rowcount
            start = week_start(now)
            count = conn.execute(
                """SELECT COUNT(*) FROM music_listens
                   WHERE user_id=? AND track_key=? AND played_at>=?""",
                (uid, track.key, start),
            ).fetchone()[0]
            milestone = count >= 3 and bool(inserted) and bool(conn.execute(
                """INSERT INTO music_milestones (user_id, track_key, week_start)
                   VALUES (?, ?, ?) ON CONFLICT DO NOTHING""", (uid, track.key, start)
            ).rowcount)
            total = conn.execute(
                "SELECT COUNT(*) FROM music_listens WHERE user_id=? AND track_key=? AND played_at>0",
                (uid, track.key),
            ).fetchone()[0]
            return {"milestone": milestone, "week_count": count, "new": bool(inserted and total == 1)}
        if action == "skipped" and track is not None:
            conn.execute(
                """INSERT INTO music_listens
                   (user_id, playback_id, track_key, title, artist, style, video_id,
                    played_at, period, skipped)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, 1) ON CONFLICT DO NOTHING""",
                (uid, playback_id, track.key, track.title, track.artist, track.style,
                 track.video_id, period(now)),
            )
        assignments = {"liked": "liked=1, skipped=0", "skipped": "skipped=1, liked=0"}
        updated = conn.execute(
            f"UPDATE music_listens SET {assignments[action]} WHERE user_id=? AND playback_id=?",
            (uid, playback_id),
        ).rowcount
        return {"recorded": bool(updated)}


def blocked(uid):
    with connection() as conn:
        return {row[0] for row in conn.execute(
            """SELECT track_key FROM music_listens WHERE user_id=?
               GROUP BY track_key HAVING SUM(skipped) >= 2""", (uid,)
        ).fetchall()}


def history(uid, *, since=0, at_period="", liked=False, limit=10):
    with connection() as conn:
        rows = conn.execute(
            """SELECT title, artist, style, MAX(video_id), COUNT(*), SUM(liked)
               FROM music_listens WHERE user_id=? AND played_at>0 AND played_at>=?
                 AND (?='' OR period=?)
               GROUP BY track_key, title, artist, style
               HAVING SUM(liked)>=?
               ORDER BY COUNT(*) DESC, SUM(liked) DESC, MAX(played_at) DESC, title
               LIMIT ?""", (uid, since, at_period, at_period, int(liked), limit)
        ).fetchall()
    return [(Track(*row[:4]), row[4]) for row in rows]


def playlists(uid):
    with connection() as conn:
        headers = conn.execute(
            "SELECT name_key, name, style FROM music_playlists WHERE user_id=? ORDER BY name",
            (uid,),
        ).fetchall()
        rows = conn.execute(
            """SELECT name_key, title, artist, style, video_id FROM music_playlist_tracks
               WHERE user_id=? ORDER BY name_key, position, track_key""", (uid,)
        ).fetchall()
    grouped = {}
    for key, *track in rows:
        grouped.setdefault(key, []).append(Track(*track))
    return {key: (name, style, grouped.get(key, [])) for key, name, style in headers}


def save(uid, name, style, tracks):
    key = normalized(name)
    with connection() as conn:
        conn.execute(
            """INSERT INTO music_playlists (user_id, name_key, name, style)
               VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING""", (uid, key, name, style)
        )
        # Lock the playlist row while assigning positions to newly saved tracks.
        conn.execute(
            "UPDATE music_playlists SET name=name WHERE user_id=? AND name_key=?", (uid, key)
        )
        position = conn.execute(
            """SELECT COALESCE(MAX(position), 0) FROM music_playlist_tracks
               WHERE user_id=? AND name_key=?""", (uid, key)
        ).fetchone()[0]
        for index, track in enumerate(tracks, start=position + 1):
            conn.execute(
                """INSERT INTO music_playlist_tracks
                   (user_id, name_key, track_key, title, artist, style, video_id, position)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING""",
                (uid, key, track.key, track.title, track.artist, track.style, track.video_id, index),
            )
    return playlists(uid)[key]
