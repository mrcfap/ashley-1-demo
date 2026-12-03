from app.services.hybrid_experience import route, approved_strategies, cross_domain, communication
from app.services.experience_strategy import Outcome

def test_route():
    assert route('oi',private=True,cloud_available=True).target=='unavailable'
    assert route('oi',local_available=True,cloud_available=True).target=='local'
    assert route('analise o problema',local_available=True,cloud_available=True).target=='cloud'

def test_learning():
    assert not approved_strategies([Outcome('a',True,False)]*10)
    assert 'a' in approved_strategies([Outcome('a',True,True)]*5)
    assert not cross_domain([('a','causes','b')],{'a':'x','b':'y'})[0]['verified']
    assert communication('detalhe')
