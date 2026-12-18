"""Auditoria de ligação dos agentes e motores sem executar código não confiável.

Presença, importação, instanciação e uso em runtime são estados diferentes.
A auditoria é de somente leitura e nunca inicia agentes nem chama provedores.
"""
import ast
from importlib.util import resolve_name
from pathlib import Path
from app.architecture_diagnostics import diagnostico, ROOT


def _arvore(rel):
    path = ROOT / rel
    try:
        return ast.parse(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, SyntaxError):
        return None


def _imports(tree):
    modulos = set()
    if tree is None:
        return modulos
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modulos.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modulos.add(node.module)
    return modulos


def _module(rel):
    module = rel[:-3].replace("/", ".")
    return module.removesuffix(".__init__")


def _dependency_graph(items):
    """Grafo conservador de imports internos, incluindo os relativos e pacotes."""
    modules = {_module(item["arquivo"]): item["arquivo"] for item in items}
    graph = {}
    for module, rel in modules.items():
        tree = _arvore(rel)
        targets = set()
        package = module if rel.endswith("/__init__.py") else module.rpartition(".")[0]
        if tree:
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names.extend(a.name for a in node.names)
                elif isinstance(node, ast.ImportFrom):
                    base = node.module or ""
                    if node.level:
                        try:
                            base = resolve_name("." * node.level + base, package)
                        except (ImportError, ValueError):
                            continue
                    names.append(base)
                    names.extend(f"{base}.{a.name}" for a in node.names if a.name != "*")
                for name in names:
                    parts = name.split(".")
                    targets.update(".".join(parts[:i]) for i in range(1,len(parts)+1)
                                   if ".".join(parts[:i]) in modules)
        graph[module] = targets
    return graph


def _reachable(graph, roots):
    visited = set()
    pending = list(roots)
    while pending:
        module = pending.pop()
        if module not in visited:
            visited.add(module)
            pending.extend(graph.get(module, set()) - visited)
    return visited


def auditar_integracoes():
    inventario = diagnostico()
    orq = _arvore("app/core/orquestrador.py")
    api = _arvore("app/API/app.py")
    imports_orq = _imports(orq)
    imports_api = _imports(api)
    graph = _dependency_graph(inventario["componentes"])
    reachable = _reachable(graph, {"app.API.app", "app.core.orquestrador"})
    registry = _arvore("app/integracao_v48_v61.py")
    declared = set()
    if registry:
        for node in registry.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "MODULOS" for t in node.targets):
                try:
                    declared.update(ast.literal_eval(node.value).values())
                except (ValueError, TypeError, AttributeError):
                    pass
    declared_reachable = _reachable(graph, declared)
    # Instanciação estática do orquestrador: comprova ligação no código, não execução.
    instanciados = set()
    if orq is not None:
        for node in ast.walk(orq):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                if isinstance(node.value.func, ast.Name):
                    instanciados.add(node.value.func.id)
    resultados = []
    for item in inventario["componentes"]:
        rel = item["arquivo"]
        if not (rel.startswith("app/agents/") or
                any(k in rel.lower() for k in ("motor", "engine", "orquestr", "integracao", "integration"))):
            continue
        modulo = _module(rel)
        nomes = set(item.get("simbolos", []))
        no_orquestrador = modulo in imports_orq
        na_api = modulo in imports_api
        instancia_estatica = bool(nomes & instanciados) if no_orquestrador else False
        if item["estado"] != "encontrado":
            status = "falha_estatica"
        elif instancia_estatica:
            status = "instanciacao_referenciada"
        elif no_orquestrador or na_api:
            status = "importacao_referenciada"
        else:
            status = "sem_ligacao_direta_identificada"
        resultados.append({
            "componente": rel,
            "estado": status,
            "importado_orquestrador": no_orquestrador,
            "importado_api": na_api,
            "instanciacao_referenciada": instancia_estatica,
            "alcancavel_por_import_estatico": modulo in reachable,
            "dependencias_internas": sorted(graph.get(modulo, set())),
            "referenciado_registro_dinamico_v48_v61": modulo in declared_reachable,
            "funcionamento_comprovado": False,
        })
    return {
        "modo": "auditoria_estatica_sem_efeitos_colaterais",
        "total": len(resultados),
        "instanciacao_referenciada": sum(x["instanciacao_referenciada"] for x in resultados),
        "importacao_referenciada": sum(x["estado"] == "importacao_referenciada" for x in resultados),
        "sem_ligacao_direta_identificada": sum(x["estado"] == "sem_ligacao_direta_identificada" for x in resultados),
        "alcancaveis_por_import_estatico": sum(x["alcancavel_por_import_estatico"] for x in resultados),
        "sem_caminho_de_import_estatico": sum(not x["alcancavel_por_import_estatico"] for x in resultados),
        "sem_caminho_estatico_ou_registro_v48_v61": sum(not x["alcancavel_por_import_estatico"] and not x["referenciado_registro_dinamico_v48_v61"] for x in resultados),
        "funcionamento_comprovado": 0,
        "componentes": resultados,
        "limites": "A análise estática não comprova execução, inicialização bem-sucedida, comunicação entre agentes ou segurança de uma integração automática.",
    }
