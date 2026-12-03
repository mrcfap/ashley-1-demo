import asyncio
from urllib.parse import urlparse,parse_qs
import pytest
from app.services.youtube_music import music_request
from app.operations.causal_scenario import simulate

def test_music():
    result = asyncio.run(music_request('Ashley, toque Santa Fe Bon Jovi no YouTube'))
    assert result["queue"][0]["video_id"] == "tpKd5Fa7798"
    assert asyncio.run(music_request('gere uma música')) is None
    assert asyncio.run(music_request('coloque o alarme')) is None


def test_encoding():
    result = asyncio.run(music_request('pesquise no YouTube rock & roll #1'))
    assert parse_qs(urlparse(result['youtube_url']).query)['search_query'] == ['rock & roll #1']


def test_causal():
    r=simulate({'a':1,'b':2,'c':3},[('a','b',2),('b','c',3)],{'a':2})
    assert r['values']=={'a':2,'b':4,'c':9}
    assert not r['assumptions_verified']

def test_cycle():
    with pytest.raises(ValueError): simulate({'a':1,'b':2},[('a','b',1),('b','a',1)],{'a':2})
