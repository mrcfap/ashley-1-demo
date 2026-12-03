"""Account-scoped review list with explicit, auditable changes."""
import os
import re
from datetime import datetime, timezone
from uuid import uuid4

from app.triad.persistencia import conectar

_REGISTRAR = re.compile(r'(?:registre|salve|adicione)\s+(?:uma\s+)?pend[eê]ncia\s*:\s*(.{1,500})', re.I)
_LISTAR = re.compile(
    r'(?:liste|mostre|consulte|quais (?:são|sao))\s+(?:(?:as|minhas)\s+)?pend[eê]ncias(?:\s+registradas)?[?!.]?', re.I
)
_CONCLUIR = re.compile(r'(?:conclua|encerre)\s+(?:a\s+)?pend[eê]ncia\s+#?([a-f0-9]{12})[.!]?', re.I)
_CONFIRMACAO = re.compile(r'(?:sim[, ]+)?autorizo[.!]?', re.I)
_CONTEXTO = re.compile(r'pend[eê]ncias?|log de revis[aã]o|contexto persistente', re.I)


def _conexao():
    if os.getenv('DATABASE_URL'):
        from app.security.postgres import connect
        return connect()
    return conectar()


def responder_pendencias(usuario, mensagem, historico=()):
    texto = mensagem.strip()
    registro = _REGISTRAR.fullmatch(texto)
    conclusao = _CONCLUIR.fullmatch(texto)
    if not (registro or conclusao or _LISTAR.fullmatch(texto)):
        if _CONFIRMACAO.fullmatch(texto) and any(
            item.get('role') == 'assistant' and _CONTEXTO.search(item.get('content', ''))
            for item in historico[-2:]
        ):
            return (
                'A autorização foi recebida. Para gravar os itens na sua conta, '
                'envie cada um com “Registre pendência: descrição”. '
                'Use “Liste pendências” para consultar o que foi salvo.'
            )
        return None

    with _conexao() as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS ashley_pendencias (
            usuario TEXT NOT NULL, id TEXT NOT NULL, descricao TEXT NOT NULL,
            criada_em TEXT NOT NULL,
            estado TEXT NOT NULL DEFAULT 'pendente',
            PRIMARY KEY (usuario, id), UNIQUE (usuario, descricao)
        )''')
        if registro:
            descricao = registro[1].strip()
            conn.execute('''INSERT INTO ashley_pendencias (usuario, id, descricao, criada_em)
                VALUES (?, ?, ?, ?) ON CONFLICT (usuario, descricao) DO NOTHING''',
                (str(usuario), uuid4().hex[:12], descricao, datetime.now(timezone.utc).isoformat(timespec="seconds")))
            item = conn.execute('''SELECT id, criada_em, estado FROM ashley_pendencias
                WHERE usuario = ? AND descricao = ?''', (str(usuario), descricao)).fetchone()
            resposta = f'Pendência #{item[0]} registrada em {item[1]} · {item[2]} · {descricao}'
        elif conclusao:
            item = conn.execute('''UPDATE ashley_pendencias SET estado = 'concluída'
                WHERE usuario = ? AND id = ? RETURNING id''', (str(usuario), conclusao[1].lower())).fetchone()
            resposta = f'Pendência #{item[0]} concluída.' if item else 'Pendência não encontrada na sua conta.'
        else:
            itens = conn.execute('''SELECT id, descricao, criada_em, estado FROM ashley_pendencias
                WHERE usuario = ? ORDER BY criada_em DESC, id LIMIT 30''', (str(usuario),)).fetchall()
            resposta = '\n'.join(f'#{i} · {data} · {estado} · {descricao}' for i, descricao, data, estado in itens)
            if not itens:
                resposta = 'Sua conta ainda não tem pendências registradas.'
    return resposta
