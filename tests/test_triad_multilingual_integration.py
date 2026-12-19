"""Regression tests with synthetic accounts and simulated language models."""
import asyncio
from importlib import import_module
from unittest.mock import AsyncMock
import pytest
from fastapi.testclient import TestClient
from app.services.idioma import IDIOMAS, RESPOSTAS_SAUDACAO, voz_edge, idioma_conversa

@pytest.fixture
def setup(tmp_path, monkeypatch):
    api = import_module('app.API.app')
    triad = import_module('app.triad.api')
    monkeypatch.setenv('ASHLEY_TRIAD_PROVIDER', 'ollama')
    monkeypatch.setenv('ASHLEY_REMOTE_CONTINUITY', '0')
    def identity(token):
        from fastapi import HTTPException
        if not token:
            raise HTTPException(401, 'Sessão inválida')
        return int(token)
    monkeypatch.setattr(api.ashley_auth, 'identity', identity)
    monkeypatch.setattr(api.ashley_auth, 'profile', lambda uid: {'age_group':'adult','access_ready':True})
    monkeypatch.setattr(triad.memoria_triad, 'DB_PATH', tmp_path / 'triad.sqlite')
    monkeypatch.setattr(triad, '_SESSIONS', triad.OrderedDict())
    monkeypatch.setattr(triad, '_SESSION_LOCKS', {})
    return TestClient(api.app), triad

def send(client, text, token='831', **kwargs):
    return client.post('/api/v1/triad/micd/converse', headers={'Authorization': 'Bearer '+token},
                       json={'message':text, **kwargs})

@pytest.mark.parametrize('language', list(IDIOMAS))
def test_every_language_reaches_both_agents_and_voice(setup, monkeypatch, language):
    client, triad = setup
    # This checks routing, not fluency or availability of the actual TTS service.
    second = {
        'pt-BR':'Podemos começar com um teste.', 'en-US':'We can start with a test.',
        'es-ES':'Podemos empezar con una prueba.', 'zh-CN':'我们可以先做一个测试。',
        'ar-SA':'يمكننا البدء باختبار.', 'de-DE':'Wir können mit einem Test beginnen.',
        'fr-FR':'Commençons par un test.', 'ja-JP':'まずテストしましょう。',
        'ru-RU':'Начнём с теста.', 'pl-PL':'Zacznijmy od testu.',
        'fa-IR':'با یک آزمایش شروع کنیم.', 'hi-IN':'एक परीक्षण से शुरू करें।',
        'bn-IN':'একটি পরীক্ষা দিয়ে শুরু করি।', 'id-ID':'Mari mulai dengan tes.',
        'ko-KR':'테스트부터 시작합시다.', 'tr-TR':'Bir testle başlayalım.',
        'it-IT':'Iniziamo con un test.', 'nl-NL':'Laten we beginnen met een test.',
        'sv-SE':'Vi börjar med ett test.', 'sw-KE':'Tuanze na jaribio.',
        'nb-NO':'La oss starte med en test.', 'da-DK':'Lad os starte med en test.',
        'he-IL':'נתחיל בבדיקה.', 'ro-RO':'Să începem cu un test.',
        'uk-UA':'Почнемо з тесту.', 'fil-PH':'Magsimula tayo sa pagsubok.',
        'vi-VN':'Hãy bắt đầu bằng một bài thử nghiệm.', 'ur-PK':'ایک ٹیسٹ سے شروع کریں۔',
        'am-ET':'በሙከራ እንጀምር።', 'th-TH':'เริ่มด้วยการทดสอบกันเถอะ',
        'zh-HK':'我哋先做個測試。', 'ta-IN':'ஒரு சோதனையுடன் தொடங்கலாம்.',
        'te-IN':'ఒక పరీక్షతో ప్రారంభిద్దాం.', 'mr-IN':'एका चाचणीने सुरुवात करूया.',
        'gu-IN':'ચાલો એક પરીક્ષણથી શરૂઆત કરીએ.',
    }
    samples = [RESPOSTAS_SAUDACAO[language], second[language]]
    seen = []
    async def model(system, prompt, history):
        seen.append((system, prompt))
        return samples[len(seen)-1], 'simulated'
    monkeypatch.setattr(triad, 'chat_local', model)
    r = send(client, 'Discuss two options for our prototype.', language=language, turns=2)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data['language'] == language
    assert [x['agent'] for x in data['turns']] == ['Ashley', 'Ashen']
    assert all(x['language'] == language and x['text'] for x in data['turns'])
    assert all(IDIOMAS[language][0] in x[0] for x in seen)
    assert samples[0] in seen[1][1]
    assert voz_edge(language, 'Ashley') != voz_edge(language, 'Ashen')

@pytest.mark.parametrize('text,code', [
    ('Good morning, how are you?', 'en-US'), ('Buenos días, ¿cómo estás?', 'es-ES'),
    ('Bom dia, tudo bem?', 'pt-BR'), ('こんにちは', 'ja-JP'), ('שלום', 'he-IL'),
    ('شروع کرنے کی ہمت ہر کامیابی کا بیج ہے۔', 'ur-PK'), ('தமிழ்','ta-IN'),
    ('Responda em italiano', 'it-IT'), ('Answer in German', 'de-DE'),
])
def test_auto_detect_common_languages(text,code):
    assert idioma_conversa('auto', text) == code

def test_language_change_and_restart(setup, monkeypatch):
    client, triad = setup
    calls = []
    async def model(system, prompt, history):
        calls.append((system, history))
        return ('This is a new idea.' if len(calls)==1 else 'Otra propuesta concreta.'), 'simulated'
    monkeypatch.setattr(triad, 'chat_local', model)
    first = send(client, 'Plan a prototype', language='en-US', turns=1).json()
    sid = first['session_id']
    triad._SESSIONS.clear()
    triad._SESSION_LOCKS.clear()
    second = send(client, 'Continúa la conversación', language='es-ES', turns=1, session_id=sid)
    assert second.status_code == 200
    assert second.json()['turns'][0]['language'] == 'es-ES'
    assert calls[1][1][0]['content'] == 'Plan a prototype'
    assert send(client, 'Hola', token='832', session_id=sid).status_code == 404

def test_wrong_script_and_failure_do_not_commit(setup, monkeypatch):
    client, triad = setup
    monkeypatch.setattr(triad, 'chat_local', AsyncMock(return_value=('An English answer.', 'simulated')))
    r = send(client, 'Explain the idea', language='ja-JP', turns=1)
    assert r.status_code == 502
    assert all(not h for h in triad._SESSIONS.values())

def test_provider_explicit_and_no_fallback(setup, monkeypatch):
    client, triad = setup
    local = AsyncMock(side_effect=RuntimeError('offline'))
    cloud = AsyncMock(return_value=('A practical answer.', 'simulated-groq'))
    monkeypatch.setattr(triad, 'chat_local', local)
    monkeypatch.setattr(import_module('app.services.cloud_providers'), 'groq_chat', cloud)
    assert send(client, 'Explain a prototype', language='en-US', turns=1).status_code == 503
    cloud.assert_not_awaited()
    monkeypatch.setenv('ASHLEY_TRIAD_PROVIDER','groq')
    assert send(client, 'Explain a prototype', language='en-US', turns=1).json()['turns'][0]['model'] == 'simulated-groq'
    local.assert_awaited_once()

def test_auth_mriv_horizon(setup):
    client, _ = setup
    assert client.get('/api/v1/triad/status').status_code == 401
    h={'Authorization':'Bearer 831'}
    r=client.post('/api/v1/triad/mriv/chart',headers=h,json={'labels':['A','B'],'values':[1,2]})
    assert r.status_code == 200
    assert client.post('/api/v1/triad/mriv/calculate',headers=h,json={'operation':'divide','a':5,'b':0}).status_code == 422
    r=client.post('/api/v1/triad/horizon/plan',headers=h,json={'task':'Alterar sistema','requires_external_action':True})
    assert r.json()['status']=='approval_required' and not r.json()['executed']

def test_tts_auto_language_reaches_service(setup, monkeypatch, tmp_path):
    client,_=setup
    api=import_module('app.API.app')
    audio=tmp_path/'voice.mp3'; audio.write_bytes(b'ID3'+b'\x00'*200)
    edge=AsyncMock(return_value=(audio,'simulated'))
    monkeypatch.setattr(api.gemini,'gerar_audio_alternativo',edge)
    r=client.post('/tts',headers={'Authorization':'Bearer 831'},data={'texto':'Good morning, how are you?', 'persona':'Ashen','language':'auto'})
    assert r.status_code == 200
    edge.assert_awaited_once_with('Good morning, how are you?','Ashen','en-US')

@pytest.mark.parametrize('code,greeting', [('pt-BR','Oi'),('en-US','Hello'),('es-ES','Hola')])
def test_social_dual_greeting_is_not_repeated(setup, monkeypatch, code, greeting):
    client,triad=setup
    model=AsyncMock(side_effect=RuntimeError('not needed'))
    monkeypatch.setattr(triad,'chat_local',model)
    r=send(client,greeting,language=code,turns=2)
    assert r.status_code == 200
    turns=r.json()['turns']
    assert [t['agent'] for t in turns]==['Ashley','Ashen']
    assert all(t['language']==code for t in turns)
    assert turns[0]['text']!=turns[1]['text']
    model.assert_not_awaited()

def test_gemini_explicit(setup, monkeypatch):
    client,triad=setup
    api=import_module('app.API.app')
    monkeypatch.setenv('ASHLEY_TRIAD_PROVIDER','gemini')
    cloud=AsyncMock(return_value=('Una idea práctica.', 'simulated-gemini'))
    monkeypatch.setattr(api.gemini,'chat_com_fallback',cloud)
    r=send(client,'Explain a prototype',language='es-ES',turns=1)
    assert r.status_code==200
    assert r.json()['turns'][0]['model']=='simulated-gemini'
    cloud.assert_awaited_once()
