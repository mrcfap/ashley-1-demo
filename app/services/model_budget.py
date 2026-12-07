"""Limites determinísticos de tentativas por chamada, sem estimar preços."""
import os

def planned_models(models, limit=None):
    unique = list(dict.fromkeys(m.strip() for m in models if m.strip()))
    raw = os.getenv('ASHLEY_MAX_CLOUD_ATTEMPTS', '') if limit is None else limit
    if raw == '':
        return unique
    try:
        cap = int(raw)
    except (TypeError, ValueError):
        raise ValueError('ASHLEY_MAX_CLOUD_ATTEMPTS deve ser inteiro positivo')
    if not 1 <= cap <= 100:
        raise ValueError('ASHLEY_MAX_CLOUD_ATTEMPTS deve estar entre 1 e 100')
    return unique[:cap]
