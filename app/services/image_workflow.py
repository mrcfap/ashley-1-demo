"""Photo validation and intent routing, independently of the text attachment extractor."""
import io
import re
import unicodedata
import warnings
from PIL import Image, ImageOps, ImageEnhance, ImageFilter, UnidentifiedImageError
from fastapi import HTTPException

MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 20_000_000
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".webp"}
MIME_TYPES = {"image/png", "image/jpeg", "image/webp"}


def image_intent(prompt):
    normalized = unicodedata.normalize("NFKD", prompt.lower())
    normalized = "".join(c for c in normalized if not unicodedata.combining(c))
    # Questions about modifications are advice, not a command to alter the image.
    if re.search(r"\b(?:como|qual|quais|o que|oque|por que|porque|diga|explique|analise|descreva|avalie|opine)\b", normalized[:50]):
        return "analisar"
    if re.search(r"\b(?:melhor\w*|edit\w*|alter\w*|modifi\w*|troqu\w*|mud\w*|remov\w*|retir\w*|adicion\w*|acrescent\w*|coloque|colocar|ajust\w*|corrij\w*|corrig\w*|refa\w*|refaz\w*|transform\w*|retoqu\w*|restaur\w*|colori\w*|clare\w*|escure\w*|recort\w*|gere|gerar|crie|criar|faca|fazer|deixe)\b", normalized):
        return "editar"
    return "analisar"


def normalize_image(raw):
    """Decode and verify formats; strip metadata, limit decoded dimensions and size."""
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(413 if raw else 422, "Imagem vazia ou acima de 10 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as image:
                if image.format not in {"PNG", "JPEG", "WEBP"} or getattr(image, "n_frames", 1) != 1:
                    raise HTTPException(415, "Use uma foto PNG, JPEG ou WebP estática.")
                if image.width * image.height > MAX_PIXELS:
                    raise HTTPException(413, "Imagem acima de 20 megapixels.")
                image.load()
                image = ImageOps.exif_transpose(image)
                image.thumbnail((2048, 2048))
                # Keep transparent images via PNG, otherwise encode JPEG.
                has_alpha = "A" in image.getbands() or "transparency" in image.info
                out = io.BytesIO()
                if has_alpha:
                    image.convert("RGBA").save(out, format="PNG")
                    mime = "image/png"
                else:
                    image.convert("RGB").save(out, format="JPEG", quality=93)
                    mime = "image/jpeg"
                return out.getvalue(), mime
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise HTTPException(422, "Imagem inválida ou corrompida. Envie uma foto PNG, JPEG ou WebP.") from exc

def _plain(prompt):
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in
        unicodedata.normalize("NFKD", prompt.casefold()) if not unicodedata.combining(c))))


def simple_enhancement(prompt):
    """Only uncomplicated quality requests; do not silently simplify creative edits."""
    return bool(re.fullmatch(
        r"(?:por favor )?(?:melhore|melhorar|aperfeicoe|aprimor[e]|retoque)"
        r"(?: (?:a |essa |esta |minha |esta minha )?(?:imagem|foto|fotografia|isso))?"
        r"(?: (?:que enviei|enviada|anexada|original|anterior))?(?: por favor)?",
        _plain(prompt)))


def requires_reference(prompt):
    text = _plain(prompt)
    return simple_enhancement(prompt) or bool(re.search(
        r"\b(?:essa|esta|aquela|ultima|anterior|original|enviada|anexada) (?:imagem|foto|fotografia)\b"
        r"|\b(?:imagem|foto|fotografia) (?:original|enviada|anexada|anterior|que enviei)\b"
        r"|^(?:por favor )?(?:melhore|melhorar|edite|retoque|corrija|altere|refaca|analise|descreva|avalie|troque|mude|remova|ajuste|clareie|escureca)\b",
        text))


def enhance_photo(raw):
    """Non-generative enhancement: retain composition, dimensions and transparency."""
    with Image.open(io.BytesIO(raw)) as source:
        alpha = source.getchannel("A") if "A" in source.getbands() else None
        image = source.convert("RGB")
        image = ImageEnhance.Contrast(image).enhance(1.08)
        image = ImageEnhance.Color(image).enhance(1.04)
        image = image.filter(ImageFilter.UnsharpMask(radius=1.3, percent=75, threshold=3))
        if alpha is not None:
            image.putalpha(alpha)
        result = io.BytesIO()
        image.save(result, format="PNG")
        return result.getvalue()
