"""Seed tracks for playable recommendations before a listener has a history."""
from dataclasses import asdict, dataclass
import re
import unicodedata


def normalized(text):
    folded = unicodedata.normalize("NFKD", text.casefold())
    return " ".join(re.findall(r"[a-z0-9]+", "".join(
        char for char in folded if not unicodedata.combining(char)
    )))


@dataclass(frozen=True)
class Track:
    title: str
    artist: str
    style: str
    video_id: str = ""

    @property
    def key(self):
        return normalized(f"{self.title} {self.artist}")

    def payload(self):
        return {**asdict(self), "key": self.key}


def tracks(style, rows):
    return tuple(Track(title, artist, style, video) for title, artist, video in rows)


CATALOG = {
    "rock": tracks("rock", [
        ("Santa Fe", "Jon Bon Jovi", "tpKd5Fa7798"),
        ("Don't Stop Believin'", "Journey", "1k8craCGpgs"),
        ("Baba O’Riley", "The Who", "x2KRpRMSu4g"),
        ("Behind Blue Eyes", "The Who", "dMrImMedYRo"),
        ("Wanted Dead or Alive", "Bon Jovi", "SRvCvsRp5ho"),
        ("Always", "Bon Jovi", "9BMwcO6_hyA"),
        ("Bed of Roses", "Bon Jovi", "N4eG5p3XAj4"),
        ("November Rain", "Guns N’ Roses", "8SbUC-UaAxE"),
        ("Dream On", "Aerosmith", "89dGC8de0CA"),
        ("Crazy", "Aerosmith", "NMNgbISmF4I"),
        ("Amazing", "Aerosmith", ""),
        ("Aos Fuzilados da CSN", "Garotos Podres", "emPLsTmUXNs"),
        ("Love Bites", "Def Leppard", ""),
        ("The Unforgiven", "Metallica", "Ckom3gf57Yw"),
        ("Wind of Change", "Scorpions", "n4RjJKxsamQ"),
        ("Still Loving You", "Scorpions", ""),
        ("Wish You Were Here", "Pink Floyd", ""),
        ("Love of My Life", "Queen", ""),
        ("Free Bird", "Lynyrd Skynyrd", "0LwcvjNJTuM"),
        ("A Ilha da Fantasia", "Raul Seixas", "WG7RltfYy58"),
        ("Sweet Home Alabama", "Lynyrd Skynyrd", "-35W_FWCT9Q"),
    ]),
    "rock animado": tracks("rock animado", [
        ("Livin’ on a Prayer", "Bon Jovi", "lDK9QqIzhwk"),
        ("You Give Love a Bad Name", "Bon Jovi", "KrZHPOeOxQQ"),
        ("Don’t Stop Me Now", "Queen", "HgzGwKwLmgM"),
        ("I Want It All", "Queen", "hFDcoX7s6rE"),
        ("Jump", "Van Halen", "SwYN7mTi6HM"),
        ("Pour Some Sugar on Me", "Def Leppard", ""),
        ("I Love Rock ’n’ Roll", "Joan Jett & The Blackhearts", ""),
        ("Should I Stay or Should I Go", "The Clash", ""),
        ("Start Me Up", "The Rolling Stones", ""),
        ("Rock and Roll All Nite", "Kiss", ""),
        ("The Boys Are Back in Town", "Thin Lizzy", ""),
        ("Any Way You Want It", "Journey", ""),
    ]),
    "rock pesado": tracks("rock pesado", [
        ("Back in Black", "AC/DC", "pAgnJDJN4VA"),
        ("Thunderstruck", "AC/DC", "v2AC41dglnM"),
        ("Highway to Hell", "AC/DC", "l482T0yNkeo"),
        ("Enter Sandman", "Metallica", "CD-E-LDc384"),
        ("The Trooper", "Iron Maiden", "X4bgXH3sJ2Q"),
        ("Run to the Hills", "Iron Maiden", ""),
        ("Paranoid", "Black Sabbath", ""),
        ("Immigrant Song", "Led Zeppelin", ""),
        ("Breaking the Law", "Judas Priest", ""),
        ("Smoke on the Water", "Deep Purple", ""),
        ("Crazy Train", "Ozzy Osbourne", ""),
        ("Ace of Spades", "Motörhead", ""),
    ]),
    "acústico": tracks("acústico", [
        ("Tears in Heaven", "Eric Clapton", ""),
        ("Dust in the Wind", "Kansas", "tH2w6Oxx0kQ"),
        ("More Than Words", "Extreme", "UrIiLvg58SY"),
        ("Fast Car", "Tracy Chapman", ""),
        ("Patience", "Guns N’ Roses", "ErvgV4P6Fzc"),
        ("Blackbird", "The Beatles", ""),
        ("Heart of Gold", "Neil Young", ""),
        ("Landslide", "Fleetwood Mac", ""),
        ("The Boxer", "Simon & Garfunkel", ""),
        ("Wild World", "Cat Stevens", ""),
        ("Angie", "The Rolling Stones", ""),
        ("The Sound of Silence", "Simon & Garfunkel", ""),
    ]),
    "pop": tracks("pop", [(title, artist, "") for title, artist in [
        ("Levitating", "Dua Lipa"), ("Blinding Lights", "The Weeknd"),
        ("Flowers", "Miley Cyrus"), ("Shake It Off", "Taylor Swift"),
        ("Dancing Queen", "ABBA"), ("Everybody", "Backstreet Boys"),
        ("Rather Be", "Clean Bandit"), ("Firework", "Katy Perry"),
        ("Treasure", "Bruno Mars"), ("Good as Hell", "Lizzo"),
        ("As It Was", "Harry Styles"), ("Price Tag", "Jessie J"),
    ]]),
    "sertanejo": tracks("sertanejo", [(title, artist, "") for title, artist in [
        ("Evidências", "Chitãozinho & Xororó"), ("É o Amor", "Zezé Di Camargo & Luciano"),
        ("Pense em Mim", "Leandro & Leonardo"), ("Dormi na Praça", "Bruno & Marrone"),
        ("Na Hora de Amar", "Gusttavo Lima"), ("Infiel", "Marília Mendonça"),
        ("Largado às Traças", "Zé Neto & Cristiano"), ("Aí Já Era", "Jorge & Mateus"),
        ("Boate Azul", "Joaquim & Manuel"), ("Fio de Cabelo", "Chitãozinho & Xororó"),
        ("Telefone Mudo", "Trio Parada Dura"), ("Meteoro", "Luan Santana"),
    ]]),
    "gospel": tracks("gospel", [(title, artist, "") for title, artist in [
        ("A Casa É Sua", "Casa Worship"), ("Ninguém Explica Deus", "Preto no Branco"),
        ("Ousado Amor", "Isaias Saad"), ("Lugar Secreto", "Gabriela Rocha"),
        ("Aquieta Minh’alma", "Ministério Zoe"), ("Deus Proverá", "Gabriela Gomes"),
        ("Sonda-me, Usa-me", "Aline Barros"), ("Raridade", "Anderson Freire"),
        ("Todavia Me Alegrarei", "Sarah Farias"), ("Acalma o Meu Coração", "Anderson Freire"),
        ("Só Tu És Santo", "Morada"), ("Galileu", "Fernandinho"),
    ]]),
}


def catalog_match(query):
    name = normalized(query.replace("’", "").replace("'", ""))
    name = re.sub(r"\bbom jovi\b", "bon jovi", name)
    if name in {"bon jovi santa fe", "jon bon jovi santa fe", "santa fe jon bon jovi"}:
        return CATALOG["rock"][0]
    if name in {"journey dont stop belive", "journey dont stop believe", "journey dont stop believin", "dont stop believin journey", "dont stop belive journey"}:
        return CATALOG["rock"][1]
    if name in {"santa fe", "santa fe bon jovi", "santa fe do bon jovi"}:
        return CATALOG["rock"][0]
    for group in CATALOG.values():
        for track in group:
            title = normalized(track.title.replace("’", "").replace("'", ""))
            performer = normalized(track.artist)
            if name in {title, f"{title} {performer}", f"{performer} {title}", f"{title} de {normalized(track.artist)}",
                        f"{title} por {normalized(track.artist)}", f"{title} do {performer}", f"{title} da {performer}"}:
                return track
    return None


def requested_style(text):
    name = normalized(text)
    clues = {
        "rock pesado": ("rock pesado", "hard rock", "metal", "treino", "batida forte"),
        "acústico": ("acustico", "relaxar", "calma", "calmo", "noite", "dormir"),
        "rock animado": ("rock animado", "animada", "animado", "manha", "energia"),
        "rock": ("rock", "bon jovi", "santa fe"),
        "pop": ("pop",), "sertanejo": ("sertanejo",), "gospel": ("gospel",),
    }
    for style, words in clues.items():
        if any(f" {word} " in f" {name} " for word in words):
            return style
    return ""
