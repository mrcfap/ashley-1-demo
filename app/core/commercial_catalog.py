"""Catálogo descritivo, sem execução ou instalação automática de agentes."""
import os

AGENTS = {
    'planejamento': ('Planejamento', ('conversa', 'planejamento')),
    'critica': ('Revisão crítica', ('conversa', 'critica')),
    'projetos': ('Acompanhamento de projetos', ('conversa', 'casos')),
}

def catalog(inventory, approved=None):
    enabled = set((os.getenv('ASHLEY_APPROVED_COMMERCIAL_AGENTS','') if approved is None else approved).split(','))
    result=[]
    for ident,(name, requirements) in AGENTS.items():
        verified=all(inventory.get(key,{}).get('estado')=='teste_real_bem_sucedido' for key in requirements)
        result.append({'id':ident,'nome':name,'capacidades':list(requirements),
                       'aprovado_na_configuracao':ident in enabled,
                       'capacidades_verificadas':verified,
                       'disponivel_para_execucao':False})
    return result
