"""Owner-only diagnostics and planning. No execution, file writes or deployment."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
from dataclasses import asdict
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, FiniteFloat
from app.security.auth import is_evolution_owner
from app.agents.autonomous.phase5 import AutonomousCodingPhase5
from app.agents.autonomous.phase3 import AutonomousCodingPhase3
from app.agents.enhancement.agents import DARWIN, IMMUNIS, METACORE, IMPACT, ORACLE
from app.integrations.mcp_governance.policy import PolicyRouter

ROOT = Path(__file__).resolve().parents[2]
router = APIRouter(prefix='/agentes/operacoes', tags=['Operações governadas'])
policy = PolicyRouter({'diagnostics.read': 'read', 'code.write': 'sensitive', 'deploy.production': 'sensitive'})


def owner(request: Request):
    account = getattr(request.state, 'account', {})
    uid = account.get('user_id')
    if not is_evolution_owner(uid, account):
        raise HTTPException(403, 'Operação exclusiva do proprietário.')
    return str(uid)


def plan_checked(goal, files):
    # Limit plans to explicitly approved, low-risk source areas.
    permitted = {'operations', 'humanization', 'engines_v63_v65', 'agents'}
    for name in files:
        path = Path(name)
        if (len(path.parts) < 3 or path.parts[0] != 'app' or path.parts[1] not in permitted
            or '..' in path.parts or any(part.startswith('.') for part in path.parts)):
            raise ValueError('Arquivo fora do escopo permitido')
    # No V22 instance created: planning has no queue or file writes.
    result = AutonomousCodingPhase5(ROOT, bridge=object()).plan(goal, files)
    for name in result['files']:
        if name not in files or not name.startswith('app/'):
            raise ValueError('Caminho não canônico')
    return result


class PlanIn(BaseModel):
    goal: str = Field(min_length=1, max_length=2000)
    files: list[str] = Field(min_length=1, max_length=4)


class ReviewIn(PlanIn):
    changes: dict[str, str] = Field(min_length=1, max_length=4)


class PolicyIn(BaseModel):
    tool_name: str = Field(min_length=1, max_length=128)


SafeNumber = Annotated[FiniteFloat, Field(ge=-1e100, le=1e100)]


class MetricsIn(BaseModel):
    indicators: dict[str, SafeNumber] = Field(min_length=1, max_length=30)
    thresholds: dict[str, SafeNumber] = Field(min_length=1, max_length=30)


class ImpactIn(BaseModel):
    metric: str = Field(min_length=1, max_length=100)
    baseline: SafeNumber
    observed: SafeNumber
    evidence_ref: str = Field(min_length=1, max_length=500)


class OracleIn(BaseModel):
    base: SafeNumber
    changes: dict[str, SafeNumber] = Field(min_length=1, max_length=30)


class ProbeIn(BaseModel):
    provider: Literal['gemini', 'groq']
    confirm: bool = False


def checked(fn, *args):
    try:
        return fn(*args)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@router.get('/sandbox')
def sandbox_status(uid: str = Depends(owner)):
    return {'mode': 'static_workspace', 'candidate_execution': False,
            'functional_tests_executed': False, 'os_isolation_verified': False,
            'network_execution': False, 'production_write': False,
            'owner_approval_required': True,
            'controls': ['scope_validation', 'private_file_exclusion', 'symlink_rejection',
                         'syntax_validation', 'heuristic_risk_review', 'candidate_sha256'],
            'next_step': 'Executor externo isolado para testes funcionais de código candidato.'}


@router.post('/plan')
def plan(data: PlanIn, uid: str = Depends(owner)):
    return checked(plan_checked, data.goal, data.files)


@router.post('/review')
def review(data: ReviewIn, uid: str = Depends(owner)):
    plan = checked(plan_checked, data.goal, data.files)
    if set(data.changes) != set(plan['files']) or any(len(s) > 18000 for s in data.changes.values()):
        raise HTTPException(422, 'Propostas devem corresponder ao escopo; máximo de 18000 caracteres por arquivo.')
    report = AutonomousCodingPhase3.review_static(data.changes)
    ident = hashlib.sha256(json.dumps(data.changes, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    gate = DARWIN().assess(ident, {'syntax': report['syntax_ok'], 'tests': False,
                                 'security': False, 'rollback': False}, human_approved=False)
    return {'review': report, 'darwin': gate,
            'immunis': IMMUNIS().authorize('deploy', set()),
            'proposal_sha256': ident, 'executed': False}


@router.post('/policy')
def evaluate_policy(data: PolicyIn, uid: str = Depends(owner)):
    decision = policy.evaluate(tool_name=data.tool_name, arguments={}, authenticated_user=uid)
    return {**asdict(decision), 'executed': False}


@router.post('/metrics')
def metrics(data: MetricsIn, uid: str = Depends(owner)):
    return checked(METACORE().evaluate, data.indicators, data.thresholds)


@router.post('/impact')
def impact(data: ImpactIn, uid: str = Depends(owner)):
    return checked(IMPACT().compare, data.metric, data.baseline, data.observed, data.evidence_ref)


@router.post('/scenarios')
def scenarios(data: OracleIn, uid: str = Depends(owner)):
    return checked(ORACLE().scenarios, data.base, data.changes)


@router.get('/providers')
def providers(uid: str = Depends(owner)):
    groups = {'gemini': ('GEMINI_API_KEY',), 'groq': ('GROQ_API_KEY',),
              'cloudflare': ('CLOUDFLARE_ACCOUNT_ID', 'CLOUDFLARE_API_TOKEN'),
              'agnes': ('AGNES_API_KEY',), 'youtube': ('YOUTUBE_API_KEY',),
              'postgres': ('DATABASE_URL',)}
    return {name: {'configured': all(bool(os.getenv(key, '').strip()) for key in keys),
                   'live_test': 'not_run_by_this_request'} for name, keys in groups.items()}


async def provider_probe(name):
    if name == 'groq':
        from app.services.cloud_providers import groq_chat
        answer, model = await groq_chat('Responda somente OK.', 'Teste de conectividade.', [], timeout=12, max_completion_tokens=64)
        return bool(answer), model
    from app.API.app import gemini
    from google.genai import types
    model = gemini.chat_models[0]
    async with gemini._client().aio as client:
        result = await client.models.generate_content(model=model, contents='Responda somente OK.',
                                                      config=types.GenerateContentConfig(max_output_tokens=64))
    return bool(result.text), model


@router.post('/providers/probe')
async def probe(data: ProbeIn, uid: str = Depends(owner)):
    if not data.confirm:
        raise HTTPException(422, 'Confirmação necessária: uma chamada ao provedor pode consumir cota.')
    if not providers(uid)[data.provider]['configured']:
        return {'provider': data.provider, 'status': 'not_configured', 'external_call': False}
    try:
        ok, model = await asyncio.wait_for(provider_probe(data.provider), timeout=15)
        return {'provider': data.provider, 'status': 'responded' if ok else 'empty_response',
                'model': model, 'external_call': True}
    except Exception as exc:
        return {'provider': data.provider, 'status': 'probe_failed',
                'error_type': type(exc).__name__, 'external_call_attempted': True}
