from app.services.current_context import current_query, prefer_local, style_hint

def test_game():
    assert '2026-11-28' in current_query('como vai ser o jogo do palmeiras hj', date='2026-11-28')
def test_followup():
    q = current_query('final da libertadores', [{'role':'user','content':'jogo do Palmeiras hoje'},{'role':'assistant','content':'Botafogo 2024'}], '2026-11-28')
    assert 'Palmeiras' in q and 'Botafogo' not in q

def test_plain():
    assert current_query('bom dia') is None
    assert prefer_local('bom dia') and not prefer_local('analise o jogo')
    assert 'profundidade' in style_hint('explique isso')

def test_experience():
    from app.services.experience_strategy import Outcome, consolidate, analogies
    assert consolidate([Outcome('a', True, False)]*4) == {}
    assert consolidate([Outcome('a', True, True)]*3)['a']['success_rate'] == 1
    assert not analogies([('a','feeds','b')], {'a':'x','b':'y'})[0]['verified']
