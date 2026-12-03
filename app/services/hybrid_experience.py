"""Pure planning helpers; no remote execution or model-weight mutation."""
from dataclasses import dataclass
from app.services.current_context import prefer_local, style_hint
from app.services.experience_strategy import consolidate, analogies

@dataclass(frozen=True)
class Route:
    target: str
    reason: str

def route(message, *, private=False, local_available=False, cloud_available=False):
    if private:
        return Route('local' if local_available else 'unavailable', 'privacy')
    if local_available and prefer_local(message):
        return Route('local', 'simple request')
    if cloud_available:
        return Route('cloud', 'complex request or local unavailable')
    return Route('local' if local_available else 'unavailable', 'fallback')

def approved_strategies(outcomes, minimum=5):
    return {k:v for k,v in consolidate(outcomes, minimum).items() if v['success_rate']>=0.9}

def cross_domain(edges, mapping):
    return analogies(edges, mapping)

def communication(message):
    return style_hint(message)
