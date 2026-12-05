"""Music commands, playback events and playlists for the signed-in account."""
import asyncio
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.security import auth
from app.services import music_library as library
from app.services.music_catalog import CATALOG, Track, catalog_match, normalized, requested_style
from app.services.youtube_music import is_catalog_artist, music_request, parse_music_request, resolve_music_selection, resolve_track

router = APIRouter(prefix="/music")
DEFAULT_ZONE = "America/Sao_Paulo"


class TrackInput(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    artist: str = Field(default="", max_length=160)
    style: str = Field(default="", max_length=32)
    video_id: str = Field(default="", pattern=r"^(?:[A-Za-z0-9_-]{11})?$")

    def track(self):
        if not normalized(self.title):
            raise HTTPException(422, "Informe o nome da faixa.")
        return Track(self.title.strip(), self.artist.strip(), self.style.strip(), self.video_id)


class MusicEvent(BaseModel):
    playback_id: UUID
    action: Literal["played", "liked", "skipped"]
    track: TrackInput | None = None
    timezone: str = Field(default=DEFAULT_ZONE, max_length=80)


class Command(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    timezone: str = Field(default=DEFAULT_ZONE, max_length=80)
    current: TrackInput | None = None
    forced_music: bool = False


class Resolve(BaseModel):
    track: TrackInput
    allow_skipped: bool = False


class SaveTrack(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    track: TrackInput


def user(request):
    return request.state.account


def first_name(account):
    return ((account.get("full_name") or "").split() or ["amiga"])[0]


def music_reply(account, message, **extras):
    return {"answer": f"{first_name(account)}, {message}", **extras}


def default_names(account):
    name = first_name(account)
    owner = auth.is_evolution_owner(account["user_id"], account)
    night = "Noite com o Pitu" if owner and normalized(name) == "marcelo" else f"Noite de {name}"
    return {
        f"Manhã de {name}" if name != "Marcelo" else "Manhã do Marcelo": "rock animado",
        night: "acústico",
        f"Treino de {name}" if name != "Marcelo" else "Treino do Marcelo": "rock pesado",
        f"Favoritas de {name}" if name != "Marcelo" else "Favoritas do Marcelo": "favoritas",
    }


def select_tracks(uid, style, anchor=None, blocked=None):
    if blocked is None:
        blocked = library.blocked(uid)
    if style == "favoritas":
        return [track for track, _ in library.history(uid, liked=True, limit=50)
                if track.key not in blocked][:10]
    candidates = CATALOG[style]
    if anchor:
        candidates = sorted(candidates, key=lambda track: (
            track.key != anchor.key, normalized(track.artist) != normalized(anchor.artist)
        ))
        candidates = [anchor, *candidates]
    unique = {track.key: track for track in candidates if track.key not in blocked}
    return list(unique.values())[:10]


def personalized_request(query):
    """Recognize a delegated music choice, rather than a song title."""
    words = normalized(query)
    return bool(re.fullmatch(
        r"(?:algo|alguma musica|uma musica|uma faixa|musicas|qualquer musica|qualquer coisa)"
        r"(?: (?:que eu goste|que eu gosto|do meu gosto|que combine comigo|para mim|pra mim|da minha preferencia|a sua escolha|que voce escolher))?"
        r"(?: (?:agora|hoje|por favor))?|(?:me surpreenda|surpreenda me|escolha por mim|escolhe por mim|minhas favoritas|uma das minhas favoritas)",
        words))


def personalized_selection(uid, timezone, current=None):
    """Rank playable tracks using only the signed-in listener's preferences."""
    blocked = library.blocked(uid)
    period = library.period(library.clock(timezone))
    history = library.history(uid, limit=100)
    local = library.history(uid, at_period=period, limit=100)
    liked = library.history(uid, liked=True, limit=100)
    saved = [track for _, _, tracks in library.playlists(uid).values() for track in tracks]
    saved_keys = {t.key for t in saved}
    likes = {t.key for t, _ in liked}
    counts = {t.key: n for t, n in history}
    period_counts = {t.key: n for t, n in local}
    artist_weights, style_weights = {}, {}
    seeds = [t for t, _ in history] + [t for t, _ in liked] + saved
    for t in {t.key: t for t in seeds}.values():
        if t.key in blocked:
            continue
        weight = min(counts.get(t.key, 0), 8) + 2 * min(period_counts.get(t.key, 0), 8) + 8 * (t.key in likes) + 5 * (t.key in saved_keys)
        if t.artist:
            key = normalized(t.artist)
            artist_weights[key] = max(artist_weights.get(key, 0), weight)
        if t.style in CATALOG:
            style_weights[t.style] = style_weights.get(t.style, 0) + weight
    default = {"manhã": "rock animado", "tarde": "rock", "noite": "acústico"}[period]
    catalog = [t for group in CATALOG.values() for t in group]
    choices = {}
    for t in catalog + seeds:
        if t.video_id and t.key not in blocked:
            choices[t.key] = t
    def score(t):
        return (12 * (t.key in likes) + 7 * (t.key in saved_keys)
                + 2 * min(counts.get(t.key, 0), 8) + 3 * min(period_counts.get(t.key, 0), 8)
                + artist_weights.get(normalized(t.artist), 0)
                + min(style_weights.get(t.style, 0), 12) + (t.style == default))
    ranked = sorted(choices.values(), key=score, reverse=True)
    if current and len(ranked) > 1:
        ranked = [t for t in ranked if t.key != current.key]
    return ranked[:5], bool(artist_weights or style_weights or likes or saved_keys)


def playlist_payload(name, style, tracks):
    cover = next((track.video_id for track in tracks if track.video_id), "")
    return {"name": name, "style": style, "cover": cover,
            "tracks": [track.payload() for track in tracks], "count": len(tracks)}


def all_playlists(account):
    uid = account["user_id"]
    blocked = library.blocked(uid)
    defaults = default_names(account)
    saved = library.playlists(uid)
    result = {key: playlist_payload(*playlist) for key, playlist in saved.items()}
    for name, style in defaults.items():
        key = normalized(name)
        if key not in saved or style == "favoritas":
            tracks = select_tracks(uid, style, blocked=blocked)
            pinned = saved[key][2] if key in saved else []
            merged = {track.key: track for track in [*tracks, *pinned]}
            result[key] = playlist_payload(name, style, merged.values())
    return result


@router.get("/playlists")
def list_playlists(request: Request):
    return {"playlists": list(all_playlists(user(request)).values())}


@router.get("/suggestion")
def suggestion(request: Request, timezone: str = DEFAULT_ZONE):
    account = user(request)
    now = library.clock(timezone[:80])
    interval = library.period(now)
    greeting = {"manhã": "Bom dia", "tarde": "Boa tarde", "noite": "Boa noite"}[interval]
    uid = account["user_id"]
    blocked = library.blocked(uid)
    local = [(track, count) for track, count in library.history(uid, at_period=interval)
             if track.key not in blocked]
    names = list(default_names(account))
    if local and local[0][0].style in CATALOG:
        style = local[0][0].style
        prefix = f"Você tem ouvido {style} {'de ' if interval != 'tarde' else 'à '}{interval}. "
    else:
        style = "rock animado" if interval == "manhã" else "acústico" if interval == "noite" else "rock"
        prefix = ""
    if local and local[0][0].style == style:
        picks = select_tracks(uid, style, local[0][0])
    else:
        picks = select_tracks(uid, style)
    if (7 <= now.hour <= 10 and style == "rock animado") or (20 <= now.hour <= 23 and style == "acústico"):
        playlist = all_playlists(account)[normalized(names[0 if style == "rock animado" else 1])]
        prompt = f"Quer que eu toque a playlist {playlist['name']}?"
    else:
        playlist = playlist_payload(f"Seleção {style}", style, picks)
        prompt = f"Que tal ouvir {style} agora?"
    if not playlist["tracks"]:
        return {}
    return {"answer": f"{greeting}, {first_name(account)}! {prefix}{prompt}", "offer": playlist}


@router.post("/events")
def playback_event(event: MusicEvent, request: Request):
    account = user(request)
    track = event.track.track() if event.track else None
    if event.action == "played" and (track is None or not track.video_id):
        raise HTTPException(422, "Uma escuta precisa de um vídeo válido.")
    result = library.record(account["user_id"], str(event.playback_id), event.action,
                            track, library.clock(event.timezone))
    if result.get("milestone"):
        result.update(music_reply(account,
                      f"você já ouviu {track.title} {result['week_count']} vezes esta semana! "
                      "Quer que eu crie uma playlist nesse estilo?"))
    elif result.get("new"):
        result.update(music_reply(account, "gostou dessa? Quer que eu salve?"))
    return result


@router.post("/resolve")
async def resolve(data: Resolve, request: Request):
    account = user(request)
    track = data.track.track()
    blocked = await asyncio.to_thread(library.blocked, account["user_id"])
    if track.key in blocked and not data.allow_skipped:
        return {"blocked": True}
    if not track.video_id:
        track = await resolve_track(track.title, track.artist, track.style)
    if track and track.key in blocked and not data.allow_skipped:
        return {"blocked": True}
    return {"track": track.payload() if track else None}


def save_for_account(account, name, track):
    key = normalized(name)
    existing = all_playlists(account).get(key)
    if not existing:
        raise HTTPException(404, "Escolha uma playlist existente ou crie uma nova.")
    uid = account["user_id"]
    style = existing["style"]
    base = [] if style == "favoritas" else [
        Track(row["title"], row["artist"], row["style"], row["video_id"])
        for row in existing["tracks"]
    ]
    result = library.save(uid, existing["name"], style, [*base, track])
    return music_reply(account, f"salvei {track.title} em “{existing['name']}”.",
                       playlist=playlist_payload(*result))


@router.post("/playlists/tracks")
def save_track(data: SaveTrack, request: Request):
    return save_for_account(user(request), data.name, data.track.track())


def create_playlist(account, text, current):
    uid = account["user_id"]
    explicit = re.search(r"""["“](.+?)["”]""", text)
    name = explicit[1].strip() if explicit else ""
    if name and (not normalized(name) or len(name) > 100):
        raise HTTPException(422, "Escolha um nome de playlist com até 100 caracteres.")
    style = requested_style(name or text)
    if not style and current:
        style = current.style or requested_style(current.artist)
    if not style:
        history = library.history(uid, limit=1)
        style = history[0][0].style if history else ""
    if style not in CATALOG:
        style = "rock"
    labels = {"rock": "Rock", "rock animado": "Manhã", "acústico": "Noite Acústica",
              "rock pesado": "Treino", "pop": "Pop", "sertanejo": "Sertanejo", "gospel": "Gospel"}
    if not name:
        name = next((label for label, kind in default_names(account).items() if kind == style),
                    f"{labels[style]} {'do' if first_name(account) == 'Marcelo' else 'de'} {first_name(account)}")
    existing = library.playlists(uid).get(normalized(name))
    playlist = existing or library.save(uid, name, style, select_tracks(uid, style, current))
    data = playlist_payload(*playlist)
    phrase = "já temos a playlist" if existing else "prontinho! Criei"
    return music_reply(account, f"{phrase} “{data['name']}” com {data['count']} músicas. Quer ouvir agora?",
                       offer=data)


@router.post("/command")
async def command(data: Command, request: Request):
    return await handle_command(user(request), data)


async def handle_command(account, data):
    uid = account["user_id"]
    raw = re.sub(r"^(?:ashley|ashen)[, ]+", "", data.message.strip(), flags=re.I).strip(" .!?")
    words = normalized(raw)
    current = data.current.track() if data.current else None
    if re.fullmatch(r"(?:quais (?:foram )?(?:as )?|mostra (?:as )?)?musicas? (?:que eu |eu )?mais (?:ouvi|ouvidas)(?: (?:esta|essa|na) semana)?",
                    words, re.I):
        start = library.week_start(library.clock(data.timezone))
        rows = await asyncio.to_thread(library.history, uid, since=start)
        if not rows:
            return music_reply(account, "ainda não há escutas registradas nesta semana.")
        summary = "\n".join(f"{track.title} — {track.artist or 'artista não identificado'} · {count}×"
                            for track, count in rows)
        return music_reply(account, f"estas foram as suas mais ouvidas nesta semana:\n{summary}")
    if re.fullmatch(r"(?:mostra |mostre |lista |liste |abre |abrir )?(?:as )?minhas playlists", words):
        return music_reply(account, "aqui estão suas playlists.", show_playlists=True)
    play = re.match(r"^(?:toca|toque|tocar|quero ouvir|reproduza) (?:a |minha )?playlist(?:\s+(.+))?$", words)
    if play:
        if not play[1]:
            return music_reply(account, "qual playlist você quer ouvir?", show_playlists=True)
        lists = await asyncio.to_thread(all_playlists, account)
        playlist = lists.get(play[1])
        if not playlist or not playlist["tracks"]:
            return music_reply(account, "essa playlist ainda não tem faixas disponíveis.", show_playlists=True)
        return music_reply(account, f"vamos de “{playlist['name']}”!", play=playlist)
    if re.match(r"^(?:cria|crie|criar|monta|monte|faz|faca) (?:uma |a )?playlist\b", words):
        anchor = current if current and (
            "nesse estilo" in words or requested_style(raw) == current.style
        ) else None
        return await asyncio.to_thread(create_playlist, account, raw, anchor)
    save = re.match(r"^(?:salva|salve|salvar) (?:essa|esta|isso|a faixa|a musica)(?: (?:musica|faixa))?(?: (?:na|em) (?:minha )?(?:playlist )?(.+))?$", words)
    if save:
        if not current:
            return music_reply(account, "qual faixa você quer salvar? Toque uma música primeiro.")
        if not save[1]:
            return music_reply(account, "em qual playlist você quer salvar?", choose_playlist=True)
        lists = await asyncio.to_thread(all_playlists, account)
        target = lists.get(save[1])
        if target:
            return await asyncio.to_thread(save_for_account, account, target["name"], current)
        return music_reply(account, "qual playlist você prefere?", choose_playlist=True)
    parsed = parse_music_request(raw)
    delegated = personalized_request(parsed[1] if parsed else raw)
    if delegated and (parsed or data.forced_music or words in {"me surpreenda", "escolha por mim", "escolhe por mim"}):
        picks, has_preferences = await asyncio.to_thread(personalized_selection, uid, data.timezone, current)
        if not picks:
            return music_reply(account, "não tenho uma faixa disponível agora. Quer escolher outro estilo?")
        track = picks[0]
        reason = "escolhi pelo seu histórico e preferências" if has_preferences else "escolhi uma faixa para este horário; vou aprender com suas escolhas"
        return music_reply(account, f"{reason}. Vamos de {track.title}, de {track.artist}!",
                           queue=[t.payload() for t in picks])
    if not parsed and not data.forced_music and not is_catalog_artist(raw) and not catalog_match(raw):
        return {}
    if parsed and parsed[0].startswith(("procure", "pesquise")):
        return await music_request(raw)
    query = parsed[1] if parsed else raw
    if not query or len(query) > 300:
        return music_reply(account, "me diga o nome da música ou o estilo que você quer ouvir.")
    known = catalog_match(query)
    style = requested_style(query)
    generic = re.match(r"^(?:uma |alguma )?musica\b", normalized(query)) or normalized(query) == normalized(style)
    if not known and generic:
        picks = await asyncio.to_thread(select_tracks, uid, style or "rock")
        if picks:
            track = next((candidate for candidate in picks if candidate.video_id), picks[0])
            return music_reply(account, f"que tal {track.title}?", queue=[track.payload()])
    tracks = await resolve_music_selection(query, style=style)
    if not tracks:
        return music_reply(account, "não encontrei uma gravação correspondente nas fontes disponíveis. Tente informar artista e música, ou escolha uma faixa da playlist.")
    blocked = await asyncio.to_thread(library.blocked, uid)
    if len(tracks) > 1:
        queue = [track.payload() for track in tracks if track.key not in blocked]
        if queue:
            return music_reply(account, f"vamos ouvir {tracks[0].artist}!", queue=queue)
        return music_reply(account, "você já pulou essas faixas. Qual outra música quer ouvir?")
    track = tracks[0]
    if track.key in blocked:
        return music_reply(account, f"você já pulou {track.title} duas vezes. Quer ouvir mesmo assim?",
                           confirm_track=track.payload())
    return music_reply(account, f"vamos de {track.title}!", queue=[track.payload()])
