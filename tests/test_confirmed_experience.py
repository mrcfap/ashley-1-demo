import sqlite3
from types import SimpleNamespace
from app.services.confirmed_experience import summary


def test_confirmed_summary_isolated():
    conn=sqlite3.connect(':memory:')
    conn.executescript('''CREATE TABLE caso_avaliacoes(caso_id, user_id, acao_id, classificacao);
    CREATE TABLE caso_proximas_acoes(id, user_id, caso_id, descricao);
    CREATE TABLE caso_retorno_chat(caso_id,user_id,acao_id,estado,classificacao);''')
    for i in range(1,9):
        uid=2 if i==8 else 1
        status='pendente' if i==7 else 'avaliado'
        result='FALHA' if i==6 else 'SUCESSO'
        conn.execute('INSERT INTO caso_avaliacoes VALUES(?,?,?,?)',(i,uid,i,result))
        conn.execute('INSERT INTO caso_proximas_acoes VALUES(?,?,?,?)',(i,uid,i,'estrategia'))
        conn.execute('INSERT INTO caso_retorno_chat VALUES(?,?,?,?,?)',(i,uid,i,status,result))
    oq=SimpleNamespace(user_id=1,motor_casos=SimpleNamespace(_conectar=lambda:conn))
    assert summary(oq,conn)=={'estrategia':{'samples':6,'success_rate':5/6}}
    oq.user_id=2
    assert summary(oq,conn)=={}


def test_relevant_experiences():
    from app.services.confirmed_experience import relevant_experiences
    scores = {'reiniciar servidor remoto': {'samples': 6, 'success_rate': 0.8}, 'preparar comida': {'samples': 10, 'success_rate': 1}, 'reiniciar servidor local': {'samples': 2, 'success_rate': 1}}
    result = relevant_experiences('como reiniciar servidor?', scores)
    assert 'servidor remoto' in result
    assert 'comida' not in result and 'servidor local' not in result
    assert not relevant_experiences('bom dia', scores)
