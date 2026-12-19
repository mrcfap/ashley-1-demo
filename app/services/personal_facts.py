"""Conservative account-scoped personal fact retrieval, before generation."""
import asyncio
import logging
import re
import unicodedata


def norm(s):
    return ' '.join(re.findall(r'[a-z0-9]+', ''.join(c for c in unicodedata.normalize('NFKD', str(s).casefold()) if not unicodedata.combining(c))))

SLOTS = {
    'cachorro': ('cachorro', 'cao', 'pet', 'animal de estimacao', 'nome cachorro', 'nome do cachorro', 'nome do meu cachorro', 'nome do cao', 'meu cachorro', 'meu cao', 'animal estimacao', 'pet usuario', 'cachorro usuario', 'nome do animal de estimacao'),
    'pseudonimo': ('pseudonimo', 'pseudonimo literario', 'nome artistico', 'nome de autor', 'meu pseudonimo', 'pseudonimo usuario', 'nome autor', 'nome literario', 'nome de escritor', 'nome de publicacao', 'pseudonimo de autor', 'nome autoral', 'autor pseudonimo'),
    'time': ('time', 'time do coracao', 'time favorito', 'clube de futebol', 'clube', 'meu time', 'time coracao', 'time usuario'),
    'obras': ('obras', 'livros', 'minhas obras', 'meus livros', 'bibliografia', 'titulos publicados',
              'obras publicadas', 'livros publicados', 'obras literarias', 'livros de minha autoria'),
}
LABEL = {'cachorro':'Seu cachorro se chama', 'pseudonimo':'Seu pseudônimo literário é', 'time':'Seu time é', 'obras':'As obras registradas na sua conta são'}


def slot_for(key):
    k = norm(key)
    return next((slot for slot, aliases in SLOTS.items() if k in aliases), None)


def clean_value(slot, value):
    value = str(value).strip().strip('"“” .')
    if slot == 'obras':
        return value if 0 < len(value) <= 500 and norm(value) not in {'nao sei', 'nenhum', 'nao consta', 'desconhecido', 'nao informado'} else None
    modelos = {
        'cachorro': r'(?:o nome do cachorro do usu[aá]rio (?:é|e) |o cachorro do usu[aá]rio se chama )(.+)',
        'pseudonimo': r'o usu[aá]rio (?:utiliza|usa) o pseud[oô]nimo (.+?)(?: para autoria de suas obras)?',
        'time': r'(?:o time (?:do cora[cç][aã]o )?do usu[aá]rio (?:é|e) |o usu[aá]rio torce (?:para o |pelo ))(.+)',
    }
    if slot in modelos:
        frase = re.fullmatch(modelos[slot], value, re.I)
        if frase:
            value = frase[1]
    value = re.sub(r'^(?:o |a )?(?:meu |minha |seu |sua )?(?:cachorro|cão|pet|pseudônimo(?: literário)?|time(?: do coração)?)\s+(?:se chama|é|e)\s+', '', value, flags=re.I)
    if not re.fullmatch(r'[\wÀ-ÿ]+(?:[ -][\wÀ-ÿ]+){0,5}', value) or len(value)>80:
        return None
    if norm(value) in {'nao sei','desconhecido','nao informado','nenhum','nao consta','qual','qual e','quem','nome','cachorro','pet'}:
        return None
    return value


_WRITE = re.compile(
    r'(?:guarde |registre |corrija |lembre que )?(?:o nome d[oe] |o )?'
    r'(?:meu|minha|meus|minhas) (cachorro|cão|pet|pseudônimo(?: literário)?|'
    r'time(?: do coração)?|obras(?: publicadas)?|livros(?: publicados)?)\s+'
    r'(?:se chama|é|e|são|sao)\s+([^?\n]+?)[.!]?',
    re.I,
)
_PROFILE = re.compile(
    r'(?:(?:fale|fala|conte|escreva|descreva|diga) (?:um pouco )?(?:sobre mim|minha historia|minha biografia)|(?:me (?:diz|diga) )?o que (?:voce|vc|voces) sabe(?:m)? (?:de|sobre) mim|'
    r'(?:cheque|verifique|consulte|mostre) (?:novamente )?(?:as )?minhas informacoes(?: que estao ai)?)'
)
_WORKS = re.compile(r'(?:quais (?:sao )?(?:os |as )?(?:meus livros|minhas obras)(?: publicad[oa]s)?|quais (?:livros|obras) eu (?:escrevi|publiquei)|liste (?:meus livros|minhas obras))')
_ARTIST = re.compile(r'(?:qual (?:e )?(?:o )?meu nome (?:literario|de autor)|como eu assino (?:meus livros|minhas obras))')


def explicit_pet_name(message):
    """Recover direct, user-authored pet declarations, including natural corrections."""
    if "?" in message:
        return None
    direct = re.fullmatch(r"(?:meu (?:cachorro|cão|pet) (?:é|se chama)|o nome do meu (?:cachorro|cão|pet) é) ([\wÀ-ÿ-]+)[.!]?", message.strip(), re.I)
    reverse = re.fullmatch(r"([\wÀ-ÿ-]+) (?:é|e) (?:o )?meu (?:cachorro|cão|pet)[.!]?", message.strip(), re.I)
    # A pronoun alone is ambiguous. Require explicit reference to the dog's name
    # or a clear instruction to remember it with a known history context.
    correction = re.search(r"\bnome (?:do meu (?:cachorro|cão|pet)|dele) (?:é|e) ([\wÀ-ÿ-]+)(?:[.!]|\s+(?:você|voce) (?:tem que|deve) guardar o nome dele|$)", message, re.I)
    if correction and not re.search(r"\bnome do meu (?:cachorro|cão|pet)\b", message, re.I):
        correction = None
    m = direct or reverse or correction
    return clean_value("cachorro", m[1]) if m else None


def account_profile(uid):
    try:
        from app.security.auth import profile
        return profile(uid)
    except Exception:
        return {}


def owner_verified(uid, account):
    from app.security.auth import is_evolution_owner
    return is_evolution_owner(uid, account)


def configured_owner_alias(uid):
    import os
    value = clean_value("pseudonimo", os.getenv("ASHLEY_EVOLUTION_OWNER_PEN_NAME", ""))
    return value if value and owner_verified(uid, account_profile(uid)) else None


def confirmed_facts(store, uid):
    facts = list(store.fatos_confirmados(uid))
    try:
        from app.services.memoria_episodica import fatos_vigentes
        keys = {slot_for(r["chave"]) or norm(r["chave"]) for r in facts}
        facts.extend(r for r in fatos_vigentes(uid) if (slot_for(r["chave"]) or norm(r["chave"])) not in keys)
    except Exception:
        logging.getLogger("ashley.chat").warning("Memória episódica indisponível")
    return facts


def profile_context(store, uid, message):
    """Bounded shared account context. No third-party search or inferred identity."""
    user = account_profile(uid)
    lines = ["Nome cadastrado: " + str(user["full_name"])[:120]] if user.get("full_name") else []
    if owner_verified(uid, user):
        lines.append("Conta autenticada do proprietário da Axyntora; aprovação de melhorias permitida.")
        alias = configured_owner_alias(uid)
        if alias:
            lines.append("Pseudônimo informado pelo proprietário: " + alias)
    q = norm(message)
    relevant = re.search(r"\b(mim|meu|minha|meus|minhas|lembra|memoria|criador|proprietario|autor|pseudonimo|quem|eu|sobre mim)\b", q)
    if relevant:
        for row in confirmed_facts(store, uid)[:16]:
            lines.append(str(row["chave"])[:80]+": "+str(row["conteudo"])[:250])
    return "\n".join(lines)[:4000]


def _resolve_legacy(store, uid, message):
    q = norm(message)
    pet = explicit_pet_name(message)
    if pet:
        store.guardar(uid, 'fato_pessoal_confirmado', 'cachorro', pet, 1, 1)
        if any(r['chave']=='cachorro' and r['conteudo']==pet for r in store.fatos_confirmados(uid)):
            return f'Registrei: seu cachorro se chama {pet}.'
        return 'Não consegui confirmar a gravação.'
    alias = re.fullmatch(r"(.{2,80}?) (?:é|e) (?:o )?meu (?:pseudônimo(?: literário)?|nome (?:de autor|literário))[.!]?", message.strip(), re.I)
    if alias and '?' not in message:
        value = clean_value("pseudonimo", alias[1])
        if value:
            store.guardar(uid, 'fato_pessoal_confirmado', 'pseudonimo', value, 1, 1)
            return f'Registrei: seu pseudônimo literário é {value}.'
    write = _WRITE.fullmatch(message.strip())
    if write and '?' not in message:
        slot = slot_for(write[1]); value = clean_value(slot, write[2])
        if slot and value:
            store.guardar(uid, 'fato_pessoal_confirmado', slot, value, 1, 1)
            rows = store.buscar(uid, slot, 50)
            if any(r['categoria']=='fato_pessoal_confirmado' and r['chave']==slot and r['conteudo']==value for r in rows):
                return f'Registrei: {LABEL[slot].lower()} {value}.'
            return 'Não consegui confirmar a gravação.'
    direct = re.fullmatch(r'(?:qual (?:e )?(?:o )?(?:nome (?:do |de )?)?(?:meu |minha )?|como se chama (?:o )?meu )(.+)', q)
    if re.fullmatch(r'(?:e )?(?:o )?que (?:voce )?pode dizer sobre (?:o )?meu (?:cachorro|cao|pet)', q):
        slot = 'cachorro'
    elif _WORKS.fullmatch(q):
        slot = 'obras'
    elif _ARTIST.fullmatch(q):
        slot = 'pseudonimo'
    else:
        slot = slot_for(direct[1]) if direct else None
    reverse = re.fullmatch(r'quem e (.+)', q)
    if not slot and not reverse:
        return None
    candidates = {}
    for s in ([slot] if slot else SLOTS):
        consulta = {'obras': 'obras livros bibliografia', 'pseudonimo': 'pseudonimo autor escritor'}.get(s, s)
        # Confirmed facts must not be displaced by the relevance cut-off of generic retrieval.
        confirmed = confirmed_facts(store, uid)
        exact = next((clean_value(s, r['conteudo']) for r in confirmed
                      if slot_for(r['chave']) == s and clean_value(s, r['conteudo'])), None)
        if exact:
            candidates[s] = exact
            continue
        rows = store.buscar(uid, consulta, 50)
        valid = []
        for r in rows:
            if slot_for(r['chave']) != s: continue
            v = clean_value(s, r['conteudo'])
            if v: valid.append((r['categoria']=='fato_pessoal_confirmado', str(r['atualizado_em']), v))
        if not valid and hasattr(store, 'entradas_recentes'):
            entries = store.entradas_recentes(uid)
            for index, entry in enumerate(entries):
                if s == 'cachorro':
                    older = [{'role':'user','content': item} for item in reversed(entries[index+1:index+4])]
                    v = explicit_pet_name(contextualize_pet(entry, older))
                    if v:
                        valid.append((False, '', v))
                        break
                match = _WRITE.fullmatch(entry.strip())
                if match and '?' not in entry and slot_for(match[1]) == s:
                    v = clean_value(s, match[2])
                    if v:
                        valid.append((False, '', v))
                        break
        if valid:
            valid.sort(reverse=True)
            candidates[s] = valid[0][2]
        elif s == "pseudonimo":
            owner_alias = configured_owner_alias(uid)
            if owner_alias:
                candidates[s] = owner_alias
    if slot:
        return f'{LABEL[slot]} {candidates[slot]}.' if slot in candidates else 'Não encontrei esse fato em um registro estruturado da sua conta.'
    matches = [s for s,v in candidates.items() if norm(v)==reverse[1]]
    if matches == ['cachorro']: return 'É o seu cachorro.'
    if matches == ['pseudonimo']: return 'É o seu pseudônimo literário.'
    if matches == ['time']: return 'É o seu time.'
    return None


_CRIADOR = re.compile(r'quem (?:desenvolveu|criou|programou) (?:a )?axyntora')
_NOME = re.compile(r'[\wÀ-ÿ]+(?:[ -][\wÀ-ÿ]+){0,5}')


def _responder_identidades(store, uid, mensagem):
    partes = [parte.strip(' ?. !') for parte in re.split(r'[,;]+', mensagem) if parte.strip(' ?. !')]
    if not partes or len(partes) > 5:
        return None
    criador = _CRIADOR.fullmatch(norm(partes[0]))
    if not criador and (len(partes) < 2 or not norm(partes[0]).startswith('quem e ')):
        return None
    respostas = []
    for index, trecho in enumerate(partes):
        if _CRIADOR.fullmatch(norm(trecho)):
            from app.security.auth import is_evolution_owner, profile
            conta = profile(uid)
            if is_evolution_owner(uid, conta):
                respostas.append(f'Você, {conta["full_name"]}, desenvolveu a Axyntora.')
            else:
                respostas.append('A Axyntora foi desenvolvida pelo proprietário da plataforma.')
            continue
        consulta = re.match(r'^quem\s+[ée]\s+(.+)$', trecho, re.I)
        nome = consulta[1].strip() if consulta else trecho if index else ''
        if not _NOME.fullmatch(nome):
            return None
        memoria = _resolve_legacy(store, uid, f'Quem é {nome}')
        if memoria is None:
            respostas.append(f'{nome}: não encontrei uma relação confirmada na memória desta conta.')
        else:
            respostas.append(f'{nome}: {memoria[0].lower()}{memoria[1:]}')
    return '\n'.join(respostas)


def resolve(store, uid, message):
    """Open vocabulary for explicitly requested facts; preserve legacy aliases."""
    identidades = _responder_identidades(store, uid, message)
    if identidades is not None:
        return identidades
    legacy = _resolve_legacy(store, uid, message)
    if legacy is not None:
        return legacy
    raw = message.strip()
    memory_query = re.fullmatch(r"(?:pesquise|busque|procure|consulte) (?:em|na|nas) (?:sua |minha |suas |minhas )?mem[oó]rias? (?:sobre |por )?(.+?)[?!]?", raw, re.I)
    if memory_query:
        answer = _resolve_legacy(store, uid, "Quem é " + memory_query[1])
        return answer or "Não encontrei uma relação confirmada na memória desta conta."
    if _PROFILE.fullmatch(norm(raw)):
        rows = confirmed_facts(store, uid)
        fatos = {
            slot_for(row['chave']) or row['chave']: row['conteudo']
            for row in reversed(rows)
        }
        for slot in SLOTS:
            if slot not in fatos:
                statement = _resolve_legacy(store, uid, f'qual e meu {slot}')
                prefix = f'{LABEL[slot]} '
                if statement and statement.startswith(prefix):
                    fatos[slot] = statement.removeprefix(prefix).removesuffix('.')
        conta = account_profile(uid)
        if conta.get("full_name"):
            fatos = {"nome cadastrado": str(conta["full_name"])[:120], **fatos}
        if owner_verified(uid, conta):
            fatos["papel na Axyntora"] = "proprietário autenticado, responsável pela aprovação de melhorias"
        if hasattr(store, "panorama_autobiografico"):
            allowed = {"preferencia", "preferencias", "perfil", "perfil pessoal", "biografia", "identidade", "formacao", "profissao", "projeto", "objetivo", "hobby", "fato pessoal confirmado"}
            for row in store.panorama_autobiografico(uid, 30):
                if norm(row.get("categoria")) not in allowed:
                    continue
                key = slot_for(row["chave"]) or row["chave"]
                if key not in fatos and str(row["conteudo"]).strip():
                    fatos[key] = str(row["conteudo"])[:250]
        if not fatos:
            return 'Não encontrei fatos pessoais registrados na memória desta conta.'
        labels = {"cachorro":"Cachorro", "pseudonimo":"Pseudônimo literário", "time":"Time", "obras":"Obras"}
        return 'Pelo cadastro e pelos registros da sua conta, encontrei estas informações sobre você:\n' + '\n'.join(
            f'{labels.get(key, str(key).replace("_", " ").capitalize())}: {value}' for key, value in list(fatos.items())[:20]
        )
    write = re.fullmatch(r'(?:guarde|registre|corrija|lembre que)\s+(?:o |a )?(?:meu|minha)\s+([^?\n]{1,80}?)\s+(?:é|e|se chama)\s+([^?\n]{1,240}?)[.!]?', raw, re.I)
    if write:
        key, value = norm(write[1]), write[2].strip()
        if not key or not value:
            return None
        store.guardar(uid, 'fato_pessoal_confirmado', key, value, 1, 1)
        rows = store.fatos_confirmados(uid)
        if any(r['chave'] == key and r['conteudo'] == value for r in rows):
            return f'Registrei: {write[1]} — {value}.'
        return 'Não consegui confirmar a gravação.'
    q = norm(raw)
    direct = re.fullmatch(r'(?:qual (?:e )?(?:o |a )?|como se chama (?:o |a )?)(?:meu|minha) (.+)', q)
    reverse = re.fullmatch(r'quem e (.+)', q)
    if not (direct or reverse):
        return None
    rows = confirmed_facts(store, uid)
    if direct:
        key = direct[1]
        for r in rows:
            if r['chave'] == key:
                return f'{r["chave"].capitalize()}: {r["conteudo"]}.'
        return None
    matches = [r['chave'] for r in rows if norm(r['conteudo']) == reverse[1]]
    if matches:
        return 'Você registrou essa informação como: ' + ', '.join(matches) + '.'
    return None


def contextualize_pet(message, history):
    q = norm(message)
    if not (re.fullmatch(r"(?:qual (?:e )?o nome dele|como ele se chama)", q) or
            re.search(r"\bnome dele (?:e|é)\b", message, re.I)):
        return message
    recent = [norm(x.get("content", "")) for x in history[-6:]
              if isinstance(x, dict) and x.get("role") == "user"]
    if not any(re.search(r"\b(?:meu cachorro|meu cao|meu pet)\b", x) for x in recent):
        return message
    if re.fullmatch(r"(?:qual (?:e )?o nome dele|como ele se chama)", q):
        return "Qual o nome do meu cachorro?"
    return re.sub(r"\bnome dele (?:e|é)\b", "nome do meu cachorro é", message, count=1, flags=re.I)


async def resposta_memoria_pessoal(store, uid, message, *, timeout=12, history=()):
    try:
        return await asyncio.wait_for(asyncio.to_thread(resolve, store, uid, contextualize_pet(message, history)), timeout=timeout)
    except Exception:
        logging.getLogger('ashley.chat').exception('Falha ao consultar a memória pessoal')
        return 'Não consegui acessar a memória pessoal agora. Tente novamente.'
