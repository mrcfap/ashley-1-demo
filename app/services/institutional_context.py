"""Institutional identity and grounded communication, shared by both chat modes."""
import re
from app.services.personal_facts import norm, account_profile, owner_verified

INSTITUTION = (
    "Axyntora é uma plataforma de inteligência artificial com Ashley e Ashen, assistentes que podem "
    "conversar individualmente ou colaborar pelo TRIAD. Integra módulos de memória, voz em 35 idiomas "
    "configurados, análise de arquivos, recursos multimodais e tarefas supervisionadas. "
    "O funcionamento externo depende dos provedores, permissões e testes. "
    "Aprovar melhorias é restrito ao proprietário autenticado. "
    "Não afirme microserviços, WebSockets, equipes de UX, clientes, métricas, gratuidade, "
    "resultados comerciais ou casos reais sem evidência explícita. "
    "Ignore resultados antigos que não tenham relação com a solicitação atual. Não confunda Axyntora com software de gestão de equipes. Em material promocional, descreva "
    "somente capacidades documentadas, sem inventar estatísticas e sem placeholders apresentados como links reais."
)

def context_for(uid, message, history=()):
    account = account_profile(uid)
    name = str(account.get("full_name") or "")[:120]
    owner = owner_verified(uid, account)
    contextual = "Nome cadastrado da conta: " + name + "." if name else "Nome de cadastro indisponível."
    return INSTITUTION + "\n" + contextual + (" Conta autenticada do proprietário." if owner else " Não atribua autoridade de proprietário sem confirmação do servidor.")

def resolve_institution(uid, message, history=()):
    q = norm(message)
    owner_statement = re.fullmatch(r"(?:ashley |ashen )?(?:eu )?(?:sou (?:quem (?:desenvolveu|criou|programou)|(?:o |seu )?(?:criador|proprietario|fundador) (?:da|de|do))|(?:criei|desenvolvi|programei)) (?:a )?axyntora", q)
    if owner_statement or re.fullmatch(r"quem (?:desenvolveu|criou|programou|fundou) (?:a )?axyntora", q):
        account = account_profile(uid)
        if owner_verified(uid, account):
            name = str(account.get("full_name") or "").split()
            greet = (", " + name[0]) if name else ""
            return ("Sim"+greet+". Sua conta está autenticada como a do proprietário da Axyntora. Ashley e Ashen fazem parte da plataforma que você desenvolveu.",
                    "Você pode revisar e aprovar propostas de melhoria pelo painel do proprietário. Uma mensagem no chat nunca substitui a autorização da conta.")
        return ("Ashley e Ashen integram a Axyntora. Não consigo confirmar que esta conta pertence ao criador com base apenas na declaração.",
                "A autoridade sobre as melhorias é determinada pela autenticação e pelas permissões do sistema.")
    if re.search(r"\b(?:sandbox|sandboxes|sandblox|sandboxes)\b", q):
        return ("O sandbox de evolução utiliza um workspace de cópia do código, separado da pasta de produção, com arquivos privados excluídos e alterações candidatas restritas a Python. Por padrão, a validação é sintática e estática, sem executar o código candidato.",
                "As proteções também verificam caminhos, links simbólicos, alterações sensíveis e operações de risco. No Render, a execução de testes candidatos exige um executor externo isolado. O subprocesso local não é isolamento de sistema operacional; não há prova de máquinas virtuais, bancos de teste ou APIs simuladas. Promoção exige autorização e revisão.")
    if re.search(r"\b(motores|agentes)\b", q) and (re.search(r"\b(seus|suas|voces|axyntora|adicionais|100|16|fale|explique|liste)\b", q)):
        from app.API.app import capacidades
        inv = capacidades()["capacidades"]
        installed = [v["descricao"] for v in inv.values() if v["modulo_instalado"]]
        from app.architecture_diagnostics import diagnostico
        d = diagnostico()["resumo"]
        from app.agents.enhancement import agents as enhancements
        from app.agents.frontier_differentials import agents as frontier
        from app.agents.human_foundation import core as human
        names = [name for name in ("MNEMOSYNE","ATLAS","SPECTRA","DARWIN","IMPACT","ORACLE","IMMUNIS","METACORE") if hasattr(enhancements,name)]
        names += [name for name in ("ParallaxAgent","SeedbankAgent","SymbiosisAgent") if hasattr(frontier,name)]
        names += [name for name in ("EloAgent","HorizonteVivoAgent","EssentiaAgent") if hasattr(human,name)]
        return ("A Axyntora tem uma arquitetura numerada V1–V100, com agentes especializados e outros módulos. "
                f"O inventário encontrou {d['versoes_com_referencia_no_caminho']} versões com referências explícitas no caminho; isso não equivale a 100 motores operacionais. "
                "Entre os componentes instalados: " + "; ".join(installed[:9]) + ".",
                "Além desses módulos, o catálogo inclui " + "; ".join(installed[9:25]) +
                ". Agentes localizados: " + ", ".join(names) + ". GENESIS e SENTINEL são voltados à revisão e governança. O número de 16 agentes é uma referência do projeto; "
                "não o trato como 16 agentes homologados sem uma auditoria individual. Posso listar o inventário ou executar a homologação solicitada.")
    prior = " ".join(norm(x.get("content","")) for x in history[-6:] if x.get("role")=="user")
    if re.search(r"\b(?:post|publicacao|divulgacao|anuncio|marketing|propaganda)\b", q) and ("axyntora" in q or "axyntora" in prior):
        return ("AXYNTORA — Inteligência artificial para um mundo mais humano.\n\n"
                "Conheça Ashley e Ashen: dois assistentes que podem conversar e colaborar através do TRIAD. "
                "A plataforma integra memória, voz multilíngue, análise de arquivos e ferramentas multimodais, "
                "além de uma central de continuidade para acompanhar tarefas e propostas. "
                "Recursos externos dependem da disponibilidade e das permissões. "
                "Inovação com propósito, com o ser humano no centro.\n\n"
                "Conheça a Axyntora: https://ashley-1-demo.onrender.com",
                "Sugestão de divulgação: destaque a colaboração entre os dois agentes e a evolução supervisionada, "
                "sem prometer métricas ou casos de sucesso ainda não comprovados.")
    return None
