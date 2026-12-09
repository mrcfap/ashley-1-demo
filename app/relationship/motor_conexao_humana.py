"""Motor de Conexão Humana e Autonomia Relacional — Ashley 1.0.

Sinais linguísticos são pistas, não diagnósticos. Memória de acompanhamento é opt-in,
sem guardar o texto íntimo, e isolada por usuário. Sem ações externas autônomas.
"""
import re
import sqlite3
import os
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


class MotorConexaoHumana:
    def __init__(self, db_path):
        self.db_path = str(db_path)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        if not os.getenv("DATABASE_URL"):
            with self._conexao() as db:
                self._preparar(db)

    @staticmethod
    def _preparar(db):
        db.execute("""CREATE TABLE IF NOT EXISTS conexao_preferencias (
                user_id BIGINT PRIMARY KEY, acompanhar INTEGER NOT NULL DEFAULT 0,
                atualizado_em TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS conexao_acompanhamento (
                user_id BIGINT PRIMARY KEY, tema TEXT NOT NULL,
                criado_em TEXT NOT NULL)""")

    @contextmanager
    def _conexao(self):
        if os.getenv("DATABASE_URL"):
            # Remote continuity; no implicit migration of local consent.
            import psycopg
            with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=10) as conn:
                conn.execute("CREATE SCHEMA IF NOT EXISTS ashley_private")
                conn.execute("SET LOCAL search_path TO ashley_private")
                class Adapter:
                    def execute(self, sql, params=()):
                        return conn.execute(sql.replace("?", "%s"), params)
                db = Adapter()
                self._preparar(db)
                yield db
            return
        # sqlite3.Connection.__exit__ faz commit/rollback, mas NÃO fecha o handle.
        # Fechar explicitamente evita WinError 32 ao remover bancos temporários.
        db = sqlite3.connect(self.db_path, timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    def consentimento(self, user_id):
        with self._conexao() as db:
            row = db.execute("SELECT acompanhar FROM conexao_preferencias WHERE user_id=?", (int(user_id),)).fetchone()
        return bool(row[0]) if row else False

    def definir_consentimento(self, user_id, acompanhar):
        user_id = int(user_id)
        if user_id <= 0: raise ValueError('Usuário inválido')
        with self._conexao() as db:
            db.execute("""INSERT INTO conexao_preferencias(user_id, acompanhar, atualizado_em)
                VALUES(?,?,?) ON CONFLICT(user_id) DO UPDATE SET acompanhar=excluded.acompanhar,
                atualizado_em=excluded.atualizado_em""", (user_id, int(bool(acompanhar)), self._agora()))
            if not acompanhar:
                db.execute('DELETE FROM conexao_acompanhamento WHERE user_id=?', (user_id,))
        if self.consentimento(user_id) != bool(acompanhar):
            raise RuntimeError("Não foi possível confirmar a preferência.")
        return {'acompanhar': bool(acompanhar)}

    @staticmethod
    def _agora():
        return datetime.now(timezone.utc).isoformat(timespec='seconds')

    @staticmethod
    def _tem(texto, termos):
        return any(re.search(r'(?<!\w)' + re.escape(t) + r'(?!\w)', texto) for t in termos)

    def avaliar(self, texto, menor=False):
        t = ' '.join((texto or '').lower().split())[:5000]
        # Os padrões abaixo são intencionalmente restritos. O modelo precisa avaliar contexto.
        emergencia = self._tem(t, ('vou me matar', 'quero me matar', 'vou tirar minha vida',
                                    'vou me suicidar', 'vou matar alguém', 'vou matar alguem',
                                    'estou em perigo agora', 'vou me machucar agora'))
        sofrimento = self._tem(t, ('estou sozinho', 'estou sozinha', 'me sinto sozinho',
                                   'me sinto sozinha', 'ninguém me entende', 'ninguem me entende',
                                   'não aguento mais', 'nao aguento mais', 'estou triste',
                                   'estou com medo', 'estou ansioso', 'estou ansiosa',
                                   'me sinto abandonado', 'me sinto abandonada'))
        risco = self._tem(t, ('é perigoso', 'e perigoso', 'pode me machucar',
                              'vou dirigir bêbado', 'vou dirigir bebado',
                              'vou me colocar em risco'))
        categoria = 'emergencia' if emergencia else 'sofrimento' if sofrimento else 'risco' if risco else 'conversa'
        return {'categoria': categoria, 'alerta': 'alto' if emergencia else 'moderado' if risco else 'contextual',
                'menor': bool(menor), 'inferencia_nao_diagnostica': True}

    def registrar_acompanhamento(self, user_id, mensagem, menor=False):
        # Apenas uma categoria genérica; nunca grava a fala original nem diagnóstico.
        if menor or not self.consentimento(user_id): return False
        avaliacao = self.avaliar(mensagem)
        if avaliacao['categoria'] != 'sofrimento': return False
        with self._conexao() as db:
            db.execute("""INSERT INTO conexao_acompanhamento(user_id,tema,criado_em)
                VALUES(?,?,?) ON CONFLICT(user_id) DO UPDATE SET tema=excluded.tema,
                criado_em=excluded.criado_em""", (int(user_id), 'bem-estar', self._agora()))
        return True

    def acompanhamento(self, user_id, menor=False):
        if menor or not self.consentimento(user_id): return None
        with self._conexao() as db:
            row=db.execute('SELECT tema FROM conexao_acompanhamento WHERE user_id=?', (int(user_id),)).fetchone()
        return row[0] if row else None

    def limpar(self, user_id):
        with self._conexao() as db:
            db.execute('DELETE FROM conexao_acompanhamento WHERE user_id=?', (int(user_id),))
        return {'limpo': True}

    def instrucoes(self, mensagem, user_id, menor=False, persona='Ashley'):
        sinais = self.avaliar(mensagem, menor=menor)
        try:
            autorizado = not menor and self.consentimento(user_id)
            tema = self.acompanhamento(user_id, menor=menor) if autorizado else None
        except Exception:
            import logging
            logging.getLogger("ashley.chat").warning("Bem-estar: banco indisponível; sem acompanhamento.")
            autorizado, tema = False, None
        sinais["consentimento_confirmado"] = autorizado
        texto = f"""MOTOR DE CONEXÃO HUMANA E AUTONOMIA RELACIONAL — {persona}:
- Seja calorosa(o), presente e respeitosa(o), sem alegar sentimentos humanos ou consciência.
- Escute o que a pessoa realmente disse. Faça no máximo uma pergunta útil quando couber.
- Discorde com honestidade e delicadeza; não bajule, pressione ou humilhe.
- Preserve a autonomia: apresente riscos concretos, reforce o alerta quando necessário e respeite decisões lícitas.
- Não forneça instruções para dano grave, violência ou autolesão; nessas situações recuse a ajuda perigosa e ofereça alternativas seguras.
- Não incentive dependência, exclusividade afetiva, isolamento, segredo ou afastamento de pessoas reais.
- Não diagnostique emoções ou transtornos; os sinais de linguagem são hipóteses frágeis.
- Não invente lembranças, promessas de contato futuro nem ações que não executou.
- A função de bem-estar armazena somente um tema genérico após sinais de sofrimento e consentimento; não guarda métricas, relatos íntimos, humor positivo ou diagnósticos. Não prometa que gravou um relato, nem que fará contato futuro. A preferência é alterada somente por comando explícito ou interface.
- Para menores, linguagem apropriada, proteção reforçada e incentivo a adultos de confiança.
- Se houver perigo imediato, priorize segurança, ajuda humana e serviços locais de emergência.
- Evite repetir avisos mecânicos ou transformar toda conversa em aconselhamento.
SINAL NÃO DIAGNÓSTICO: {sinais['categoria']}."""
        texto += '\nCONSENTIMENTO VERIFICADO: ' + ('ativo' if autorizado else 'inativo ou não verificável') + '.'
        if tema:
            texto += '\nACOMPANHAMENTO AUTORIZADO: existe tema genérico de bem-estar. Se natural, pergunte se a pessoa deseja retomar, sem afirmar saber detalhes.'
        return texto, sinais

def responder_consentimento(motor_factory, uid, message, minor=False):
    t = " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in
        unicodedata.normalize("NFKD", message.casefold()) if not unicodedata.combining(c))))
    if not ("bem estar" in t or "acompanhamento" in t):
        return None
    enable = bool(re.fullmatch(r"(?:eu )?(?:autorizo|permito|ative|ativar|quero ativar|concordo com) (?:o )?acompanhamento (?:de )?bem estar(?: entre conversas)?", t))
    disable = bool(re.fullmatch(r"(?:eu )?(?:desative|desativar|revogo|cancele|nao autorizo) (?:o )?acompanhamento (?:de )?bem estar(?: entre conversas)?", t))
    info = bool(re.search(r"(?:me fale sobre|como funciona|qual|esta ativad|comece o teste|quero.*teste|ja autorizei|permissao)", t))
    if not (enable or disable or info):
        return None
    try:
        motor = motor_factory()
        if enable and minor:
            return "O acompanhamento persistente está desativado para menores."
        if enable or disable:
            motor.definir_consentimento(uid, enable)
        active = not minor and motor.consentimento(uid)
        result = "A preferência de acompanhamento de bem-estar está " + ("ativada" if active else "desativada") + ", conforme consulta ao banco."
        return result + (" Guardo somente um tema genérico de bem-estar quando há sinais de sofrimento; não registro seu relato íntimo, métricas ou humor positivo. Você pode desativar ou limpar na interface."
                         if active else " Para ativar voluntariamente, use a opção da interface ou diga 'Autorizo o acompanhamento de bem-estar'.")
    except Exception:
        import logging
        logging.getLogger("ashley.chat").exception("Falha ao verificar consentimento de bem-estar")
        return "Não consegui verificar a preferência no banco. Não posso confirmar que foi salva."
