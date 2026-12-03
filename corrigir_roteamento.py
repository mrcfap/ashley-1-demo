"""Corrige somente o desvio de inventário do endpoint /chat.
Uso: python corrigir_roteamento.py [caminho_para_app.py]
Cria cópia .bak antes de alterar; não executa serviços externos.
"""
from pathlib import Path
import ast
import sys

OLD = '''    # Consultas explícitas de inventário são atendidas pelo catálogo local, sem alucinação do LLM.
    pergunta_arquitetura = data.message.casefold()
    if (any(t in pergunta_arquitetura for t in ("motores", "agentes", "arquitetura"))
            and any(t in pergunta_arquitetura for t in ("identifique", "diagnóstico", "diagnostico", "quais", "liste", "testar", "teste", "operacional"))):
        from app.architecture_diagnostics import resposta_para_chat
        return {"answer": resposta_para_chat(), "persona": persona, "language": "pt-BR",
                "user_id": data.user_id, "model": "inventario-local-estatico"}
'''
NEW = r'''    # Somente pedidos EXPLÍCITOS de inventário devem contornar o LLM.
    # Perguntas analíticas sobre motores/arquitetura seguem o fluxo conversacional.
    import re as _re_inventario
    pergunta_arquitetura = data.message.strip().casefold()
    pedido_inventario = bool(_re_inventario.fullmatch(
        r"(?:por favor[, ]*)?(?:mostre|mostrar|liste|listar|exiba|exibir|gere|gerar|consulte|consultar|quero|faça|fazer)?\s*"
        r"(?:o |um |a )?(?:invent[aá]rio|diagn[oó]stico|cat[aá]logo)"
        r"(?:\s+(?:da|de|dos|das|do)\s+(?:arquitetura|motores|agentes|axyntora|ashley))?"
        r"[.!?]*", pergunta_arquitetura))
    if pedido_inventario:
        from app.architecture_diagnostics import resposta_para_chat
        return {"answer": resposta_para_chat(), "persona": persona, "language": "pt-BR",
                "user_id": data.user_id, "model": "inventario-local-estatico"}
'''

def main():
    target = Path(sys.argv[1]) if len(sys.argv)>1 else Path('app/API/app.py')
    source = target.read_text(encoding='utf-8')
    if source.count(OLD) != 1:
        raise SystemExit('Trecho esperado não encontrado exatamente uma vez. Nenhuma alteração realizada.')
    patched = source.replace(OLD, NEW)
    ast.parse(patched)
    backup = target.with_suffix(target.suffix + '.bak')
    if backup.exists():
        raise SystemExit(f'Backup já existe: {backup}. Nenhuma alteração realizada.')
    backup.write_text(source, encoding='utf-8')
    target.write_text(patched, encoding='utf-8')
    print(f'Corrigido: {target}; backup: {backup}')

if __name__ == '__main__':
    main()
