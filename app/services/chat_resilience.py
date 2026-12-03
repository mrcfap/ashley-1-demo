"""Fast, deterministic answers and conservative provider selection."""
import os
import re
import unicodedata
from decimal import Decimal, localcontext


def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(c)).strip()


def simple_math(message):
    text = normalize(message).rstrip('?! .')
    match = re.fullmatch(r'(?:quanto (?:e|da)\s+|(?:de|diga|calcule)\s+(?:o valor\s+(?:de\s+)?)?)?([+-]?\d{1,12}(?:[.,]\d{1,8})?)\s*([+\-*/×÷])\s*([+-]?\d{1,12}(?:[.,]\d{1,8})?)', text)
    if not match:
        return None
    a, op, b = match.groups()
    a, b = Decimal(a.replace(',', '.')), Decimal(b.replace(',', '.'))
    if op in '/÷' and not b:
        return 'Não é possível dividir por zero.'
    with localcontext() as ctx:
        ctx.prec = 32
        result = {'+': lambda: a+b, '-': lambda: a-b, '*': lambda: a*b, '×': lambda: a*b, '/': lambda: a/b, '÷': lambda: a/b}[op]()
    return format(result.normalize(), 'f').replace('.', ',')


def capability_question(message):
    return bool(re.fullmatch(r'(?:quais sao (?:as )?suas (?:funcionalidades|capacidades|funcoes)|o que voce (?:pode|consegue|sabe) fazer)', normalize(message).rstrip('?.! ')))


def internal_update_question(message):
    return bool(re.fullmatch(r'o\s*que (?:voce )?achou das melhorias de hoje', normalize(message).rstrip('?.! ')))


def chat_provider(cloud_configured):
    explicit = os.getenv('ASHLEY_CHAT_PROVIDER', '').strip().lower()
    if explicit and explicit != 'auto':
        return explicit
    # Local remains the default outside hosted deployments; explicit choices always win.
    return 'gemini' if os.getenv('RENDER', '').lower() == 'true' and cloud_configured else 'ollama'
