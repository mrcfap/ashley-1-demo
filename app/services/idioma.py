"""Idiomas disponíveis na conversa e na síntese de voz."""
import re
from typing import Literal

IDIOMAS = {
    "pt-BR": ("português brasileiro", "Francisca", "Antonio"),
    "en-US": ("inglês americano", "Jenny", "Guy"),
    "es-ES": ("espanhol", "Elvira", "Alvaro"),
    "zh-CN": ("chinês mandarim em caracteres simplificados", "Xiaoxiao", "Yunxi"),
    "ar-SA": ("árabe", "Zariyah", "Hamed"),
    "de-DE": ('alemão', 'Katja', 'Conrad'),
    "fr-FR": ('francês', 'Denise', 'Henri'),
    "ja-JP": ('japonês', 'Nanami', 'Keita'),
    "ru-RU": ('russo', 'Svetlana', 'Dmitry'),
    "pl-PL": ('polonês', 'Zofia', 'Marek'),
    "fa-IR": ('persa', 'Dilara', 'Farid'),
    "hi-IN": ('hindi', 'Swara', 'Madhur'),
    "bn-IN": ('bengali', 'Tanishaa', 'Bashkar'),
    "id-ID": ('indonésio', 'Gadis', 'Ardi'),
    "ko-KR": ('coreano', 'SunHi', 'InJoon'),
    "tr-TR": ('turco', 'Emel', 'Ahmet'),
    "it-IT": ('italiano', 'Elsa', 'Diego'),
    "nl-NL": ('Nederlands (Nederland)', 'Colette', 'Maarten'),
    "sv-SE": ('sueco (Suécia)', 'Sofie', 'Mattias'),
    "sw-KE": ('suaíli (Quênia)', 'Zuri', 'Rafiki'),
    "nb-NO": ("norueguês bokmål", "Pernille", "Finn"),
    "da-DK": ("dinamarquês", "Christel", "Jeppe"),
    "he-IL": ("hebraico moderno de Israel", "Hila", "Avri"),
    "ro-RO": ("romeno", "Alina", "Emil"),
    "uk-UA": ("ucraniano", "Polina", "Ostap"),
    "fil-PH": ("filipino das Filipinas", "Blessica", "Angelo"),
    "vi-VN": ("vietnamita", "HoaiMy", "NamMinh"),
    "ur-PK": ("urdu do Paquistão", "Uzma", "Asad"),
    "am-ET": ("amárico da Etiópia", "Mekdes", "Ameha"),
    "th-TH": ("tailandês", "Premwadee", "Niwat"),
    "zh-HK": ("cantonês de Hong Kong, escrito em chinês tradicional com vocabulário cantonês", "HiuMaan", "WanLung"),
    "ta-IN": ("tâmil da Índia", "Pallavi", "Valluvar"),
    "te-IN": ("telugo", "Shruti", "Mohan"),
    "mr-IN": ("marata", "Aarohi", "Manohar"),
    "gu-IN": ("guzerate", "Dhwani", "Niranjan"),
}

Idioma = Literal[
    "auto", "pt-BR", "en-US", "es-ES", "zh-CN", "ar-SA", "de-DE", "fr-FR", "ja-JP",
    "ru-RU", "pl-PL", "fa-IR", "hi-IN", "bn-IN", "id-ID", "ko-KR", "tr-TR", "it-IT",
    "nl-NL", "sv-SE", "sw-KE",
    "nb-NO", "da-DK", "he-IL", "ro-RO", "uk-UA", "fil-PH", "vi-VN",
    "ur-PK", "am-ET", "th-TH", "zh-HK", "ta-IN", "te-IN", "mr-IN",
    "gu-IN",
]

ALIASES = {
    "mandarim": "zh-CN", "mandarin": "zh-CN", "chinês": "zh-CN", "chinese": "zh-CN",
    "árabe": "ar-SA", "arabic": "ar-SA", "inglês": "en-US", "english": "en-US",
    "espanhol": "es-ES", "spanish": "es-ES", "português": "pt-BR", "portuguese": "pt-BR",
    "neerlandês": "nl-NL", "holandês": "nl-NL", "dutch": "nl-NL",
    "sueco": "sv-SE", "swedish": "sv-SE",
    "suaíli": "sw-KE", "kiswahili": "sw-KE", "swahili": "sw-KE",
    "norueguês": "nb-NO", "norwegian": "nb-NO", "bokmål": "nb-NO",
    "dinamarquês": "da-DK", "danish": "da-DK",
    "hebraico": "he-IL", "hebrew": "he-IL",
    "romeno": "ro-RO", "romanian": "ro-RO",
    "ucraniano": "uk-UA", "ukrainian": "uk-UA",
    "filipino": "fil-PH", "tagalo": "fil-PH", "tagalog": "fil-PH",
    "vietnamita": "vi-VN", "vietnamese": "vi-VN",
    "urdu": "ur-PK",
    "amárico": "am-ET", "amharic": "am-ET",
    "tailandês": "th-TH", "thai": "th-TH",
    "cantonês": "zh-HK", "cantonese": "zh-HK",
    "tâmil": "ta-IN", "tamil": "ta-IN",
    "telugo": "te-IN", "telugu": "te-IN",
    "marata": "mr-IN", "marathi": "mr-IN",
    "guzerate": "gu-IN", "gujarati": "gu-IN",
}
# Explicit language aliases cover the full catalog.
ALIASES.update({
    "alemão":"de-DE", "german":"de-DE", "francês":"fr-FR", "french":"fr-FR",
    "japonês":"ja-JP", "japanese":"ja-JP", "russo":"ru-RU", "russian":"ru-RU",
    "polonês":"pl-PL", "polish":"pl-PL", "persa":"fa-IR", "persian":"fa-IR",
    "hindi":"hi-IN", "bengali":"bn-IN", "indonésio":"id-ID", "indonesian":"id-ID",
    "coreano":"ko-KR", "korean":"ko-KR", "turco":"tr-TR", "turkish":"tr-TR",
    "italiano":"it-IT", "italian":"it-IT",
})
PEDIDO_IDIOMA = re.compile(
    r"\b(?:em|in|en)\s+(" + "|".join(map(re.escape, ALIASES)) + r")\b", re.I
)



def idioma_conversa(preferencia: str, mensagem: str) -> str:
    if preferencia in IDIOMAS:
        return preferencia
    pedido = PEDIDO_IDIOMA.search(mensagem)
    if pedido:
        return ALIASES[pedido[1].lower()]
    return _inferir_idioma(mensagem) or "auto"


# Script checks catch clear mismatches, not grammatical quality or all languages
# sharing the same alphabet. Explicit selection always takes precedence.
_SCRIPTS = {
    "zh-CN": r"[\u4e00-\u9fff]", "zh-HK": r"[\u4e00-\u9fff]",
    "ja-JP": r"[\u3040-\u30ff\u4e00-\u9fff]", "ko-KR": r"[\uac00-\ud7af]",
    "ar-SA": r"[\u0600-\u06ff]", "ur-PK": r"[\u0600-\u06ff]", "fa-IR": r"[\u0600-\u06ff]",
    "he-IL": r"[\u0590-\u05ff]", "ru-RU": r"[\u0400-\u04ff]", "uk-UA": r"[\u0400-\u04ff]",
    "hi-IN": r"[\u0900-\u097f]", "mr-IN": r"[\u0900-\u097f]", "bn-IN": r"[\u0980-\u09ff]",
    "ta-IN": r"[\u0b80-\u0bff]", "te-IN": r"[\u0c00-\u0c7f]", "gu-IN": r"[\u0a80-\u0aff]",
    "am-ET": r"[\u1200-\u137f]", "th-TH": r"[\u0e00-\u0e7f]",
}


def resposta_no_idioma(texto: str, idioma: str) -> bool:
    # Numbers and code can be legitimate in any language.
    if not any(c.isalpha() for c in texto):
        return True
    pattern = _SCRIPTS.get(idioma)
    return bool(re.search(pattern, texto)) if pattern else True


def voz_edge(idioma: str, persona: str) -> str:
    _, feminina, masculina = IDIOMAS[idioma]
    return f"{idioma}-{feminina if persona == 'Ashley' else masculina}Neural"

SAUDACOES_SIMPLES = {
    "oi": "pt-BR", "olá": "pt-BR", "ola": "pt-BR",
    "hi": "en-US", "hello": "en-US",
    "hola": "es-ES", "你好": "zh-CN", "您好": "zh-CN",
    "مرحبا": "ar-SA", "مرحبًا": "ar-SA",
    "hallo": "nl-NL", "hej": "sv-SE", "habari": "sw-KE",
    "hei": "nb-NO",
    "שלום": "he-IL",
    "salut": "ro-RO",
    "привіт": "uk-UA",
    "kumusta": "fil-PH",
    "xin chào": "vi-VN",
    "آداب": "ur-PK",
    "ሰላም": "am-ET",
    "สวัสดี": "th-TH",
    "你好呀": "zh-HK",
    "வணக்கம்": "ta-IN",
    "నమస్కారం": "te-IN",
    "नमस्कार": "mr-IN",
    "નમસ્તે": "gu-IN",
}

RESPOSTAS_SAUDACAO = {
    "pt-BR": "Olá! Como posso te ajudar?",
    "en-US": "Hello! How can I help you?",
    "es-ES": "¡Hola! ¿En qué puedo ayudarte?",
    "zh-CN": "你好！有什么我可以帮你的吗？",
    "ar-SA": "مرحبًا! كيف يمكنني مساعدتك؟",
    "de-DE": "Hallo! Wie kann ich helfen?",
    "fr-FR": "Bonjour ! Comment puis-je vous aider ?",
    "ja-JP": "こんにちは！何をお手伝いしましょうか？",
    "ru-RU": "Здравствуйте! Чем могу помочь?",
    "pl-PL": "Cześć! W czym mogę pomóc?",
    "fa-IR": "سلام! چطور می‌توانم کمک کنم؟",
    "hi-IN": "नमस्ते! मैं आपकी कैसे मदद कर सकती हूँ?",
    "bn-IN": "নমস্কার! কীভাবে সাহায্য করতে পারি?",
    "id-ID": "Halo! Ada yang bisa saya bantu?",
    "ko-KR": "안녕하세요! 무엇을 도와드릴까요?",
    "tr-TR": "Merhaba! Nasıl yardımcı olabilirim?",
    "it-IT": "Ciao! Come posso aiutarti?",
    "nl-NL": "Hallo! Hoe kan ik je helpen?",
    "sv-SE": "Hej! Hur kan jag hjälpa dig?",
    "sw-KE": "Habari! Ninaweza kukusaidiaje?",
    "nb-NO": "Hei! Hvordan kan jeg hjelpe deg?",
    "da-DK": "Hej! Hvordan kan jeg hjælpe dig?",
    "he-IL": "שלום! איך אפשר לעזור?",
    "ro-RO": "Salut! Cu ce te pot ajuta?",
    "uk-UA": "Привіт! Чим можу допомогти?",
    "fil-PH": "Kumusta! Paano kita matutulungan?",
    "vi-VN": "Xin chào! Tôi có thể giúp gì cho bạn?",
    "ur-PK": "آداب۔ میں آپ کی کیا مدد کر سکوں؟",
    "am-ET": "ሰላም። እንዴት ልርዳዎት?",
    "th-TH": "สวัสดี มีอะไรให้ช่วยไหม?",
    "zh-HK": "你好呀！有咩可以幫你？",
    "ta-IN": "வணக்கம்! நான் எப்படி உதவலாம்?",
    "te-IN": "నమస్కారం! నేను మీకు ఎలా సహాయం చేయగలను?",
    "mr-IN": "नमस्कार! तुमची कशी मदत करू?",
    "gu-IN": "નમસ્તે! હું તમને કેવી રીતે મદદ કરી શકું?",
}


def resposta_saudacao(mensagem: str, idioma: str) -> tuple[str, str] | None:
    saudacao = mensagem.strip().casefold().strip("!！¡.。?？ ")
    idioma_entrada = SAUDACOES_SIMPLES.get(saudacao)
    if idioma_entrada is None:
        return None
    idioma_resposta = idioma_entrada if idioma == "auto" else idioma
    return RESPOSTAS_SAUDACAO[idioma_resposta], idioma_resposta


def _inferir_idioma(texto: str) -> str | None:
    texto = str(texto or "")
    greeting = SAUDACOES_SIMPLES.get(texto.strip().casefold().strip("!！¡.。?？¿ "))
    if greeting:
        return greeting
    # Closely related shared scripts require an explicit language choice.
    if re.search(r"[\u3040-\u30ff]", texto):
        return "ja-JP"
    if re.search(r"[\u0400-\u04ff]", texto):
        return "uk-UA" if re.search(r"[іїєґІЇЄҐ]", texto) else "ru-RU"
    if re.search(r"[\u0600-\u06ff]", texto):
        return "ur-PK" if re.search(r"[ٹڈڑںھہپچژگے]", texto) else "ar-SA"
    for code in ("ta-IN","te-IN","gu-IN","th-TH","am-ET","he-IL","ko-KR","bn-IN","zh-CN"):
        if re.search(_SCRIPTS[code], texto):
            return code
    if re.search(_SCRIPTS["hi-IN"], texto):
        return "hi-IN"
    # Conservative heuristics for common conversational phrases; ambiguous
    # Latin-script text remains auto rather than forcing Portuguese.
    lowered = texto.casefold()
    clues = {
        "en-US": r"\b(?:good morning|good evening|how are you|thank you|could you|would you|what is|i need|please|hello|the)\b",
        "es-ES": r"\b(?:buenos días|buenas tardes|buenas noches|cómo estás|muchas gracias|puedes|quiero|necesito|hola|usted)\b",
        "pt-BR": r"\b(?:bom dia|boa tarde|boa noite|como vai|obrigad[oa]|você|vocês|preciso|olá|quero|não)\b",
    }
    scores = {code: len(re.findall(pattern, lowered)) for code, pattern in clues.items()}
    ranked = sorted(scores, key=scores.get, reverse=True)
    return ranked[0] if scores[ranked[0]] > scores[ranked[1]] else None


def detectar_idioma_texto_tts(texto: str, preferencia: str = "auto") -> str:
    """Explicit selection prevails; otherwise use best-effort inference."""
    return preferencia if preferencia in IDIOMAS else (_inferir_idioma(texto) or "pt-BR")
