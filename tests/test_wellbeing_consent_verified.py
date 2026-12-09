from app.relationship.motor_conexao_humana import MotorConexaoHumana, responder_consentimento


def test_opt_in_readback_revocation_restart_and_isolation(tmp_path, monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    path = tmp_path/'wellbeing.db'
    motor = MotorConexaoHumana(path)
    factory = lambda: motor
    assert 'desativada' in responder_consentimento(factory,1,'me fale sobre acompanhamento de bem-estar')
    assert 'ativada' in responder_consentimento(factory,1,'Autorizo o acompanhamento de bem-estar')
    assert not motor.consentimento(2)
    assert not motor.registrar_acompanhamento(1,'Estou muito bem')
    assert motor.registrar_acompanhamento(1,'Estou triste')
    reopened = MotorConexaoHumana(path)
    assert reopened.consentimento(1)
    assert reopened.acompanhamento(1) == 'bem-estar'
    assert 'desativada' in responder_consentimento(lambda: reopened,1,'Desative o acompanhamento de bem-estar')
    assert reopened.acompanhamento(1) is None
    assert 'menores' in responder_consentimento(factory,2,'Autorizo o acompanhamento de bem-estar', True)
    assert not motor.consentimento(2)


def test_no_false_claim_when_persistence_fails():
    def fail():
        raise OSError('database offline')
    assert 'Não posso confirmar' in responder_consentimento(fail,1,'Autorizo o acompanhamento de bem-estar')
