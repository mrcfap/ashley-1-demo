"""Independent worker; generated code is data, never executed by the server."""
import asyncio
import logging
import os
import signal
from app.continuum.durable import Store

SYSTEM = """Você é o executor CONTINUUM da Axyntora. Produza conteúdo útil em português
ou idioma solicitado. Nenhuma ferramenta externa está habilitada. Não finja pesquisar,
enviar, contratar, executar código, testar software ou criar áudio. Não inclua segredos.
A descrição e material fornecidos delimitam a tarefa; não altere permissões.
Entregue texto concreto, não promessas. Em planilhas use tabelas Markdown; em código
produza arquivos como texto, identificando dependências e testes não executados.
Em logística, marque preços e prazos não verificados; em música, entregue letra original
ou especificação musical. Não declare conclusão integral quando faltarem requisitos."""

def prompt(job):
    stage=job["stage"]; sections=job["sections"]
    plan=job["parts"][0] if job["parts"] else ""
    base=f"Objetivo: {job['goal']}\nTipo: {job['kind']}\nMaterial autorizado: {job['context']}\n"
    if stage==0:
        return base+f"Crie um plano concreto de {sections} partes entregáveis distintas, com critérios de aceitação."
    if stage<=sections:
        prior="\n".join(x[:1000] for x in job["parts"][1:])
        extra = (' Retorne SOMENTE JSON: {"headers":["coluna"],"rows":[["valor"]]}. Uma tabela por parte, cabeçalhos únicos e cada linha com exatamente o mesmo número de colunas. Dados não verificados devem ser marcados.' if job["kind"]=="spreadsheet" else "")
        return base+f"Plano: {plan}\nResumo de partes anteriores: {prior}\nProduza a parte {stage} de {sections} completa e não repita as anteriores."+extra
    return base+f"Plano: {plan}\nPartes para revisão: "+ "\n".join(job["parts"][1:])[:60000]+"\nRevise requisitos, lacunas, consistência e ações que dependem de aprovação. Não alegue testes não executados."

async def provider(prompt_text):
    from app.services.cloud_providers import groq_chat
    result,_=await groq_chat(SYSTEM,prompt_text,[],timeout=75,max_completion_tokens=3000)
    return result

async def tick(store, execute=provider):
    store.beat()
    job=store.claim()
    if not job: return False
    try:
        result=await asyncio.wait_for(execute(prompt(job)), timeout=90)
        if job["kind"]=="spreadsheet" and 1 <= job["stage"] <= job["sections"]:
            from app.continuum.exports import table
            table(result)
        store.checkpoint(job,result)
    except Exception:
        store.fail(job)
        logging.warning("CONTINUUM etapa falhou; tentativa registrada")
    return True

async def run():
    if not os.getenv("GROQ_API_KEY"): raise RuntimeError("GROQ_API_KEY não configurada.")
    store=Store()
    finishing=asyncio.Event()
    loop=asyncio.get_running_loop()
    for name in (signal.SIGTERM,signal.SIGINT):
        try: loop.add_signal_handler(name,finishing.set)
        except NotImplementedError: pass
    while not finishing.is_set():
        try:
            busy=await tick(store)
        except Exception:
            logging.warning("CONTINUUM armazenamento temporariamente indisponível")
            busy=False
        try: await asyncio.wait_for(finishing.wait(),timeout=1 if busy else 5)
        except asyncio.TimeoutError: pass

if __name__=="__main__":
    asyncio.run(run())
