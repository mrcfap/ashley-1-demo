"""Conservative routing for current facts; never treats model output as evidence."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

TIME = re.compile(r'\b(hoje|hj|agora|amanhã|ontem|atual(?:mente)?|ao vivo|últim[oa]s?)\b', re.I)
TOPIC = re.compile(r'\b(jogo|partida|palmeiras|libertadores|placar|final|notícias|cotação|preço|clima|eleição|tempo|agenda)\b', re.I)
FOLLOW = re.compile(r'\b(pesquis\w*|busc\w*|verific\w*|confir\w*|final|libertadores|estudiantes|estudientes|jogo)\b', re.I)

def local_date():
    return datetime.now(ZoneInfo('America/Sao_Paulo')).date().isoformat()

def current_query(message, history=(), date=None):
    prior = [str(x.get('content', ''))[:500] for x in history[-12:] if x.get('role') == 'user']
    recent = [x for x in prior if TOPIC.search(x) and TIME.search(x)]
    if not ((TIME.search(message) and TOPIC.search(message)) or (recent and FOLLOW.search(message))):
        return None
    # Only user statements, never previous assistant hallucinations.
    topic = ' '.join(recent[-2:] + [message]) if recent else message
    return f'{topic[:850]} data de referência {date or local_date()} Brasil fontes oficiais'

def style_hint(message):
    if re.search(r'\b(detalhe|explique|analise|passo a passo)\b', message, re.I):
        return 'Use profundidade proporcional ao pedido e exemplos concretos.'
    return 'Responda naturalmente, sem formalidade excessiva ou perguntas finais automáticas.'

def prefer_local(message):
    return len(message) < 180 and not bool(TOPIC.search(message) or re.search(r'\b(analise|pesquise|calcule|programe)\b', message, re.I))
