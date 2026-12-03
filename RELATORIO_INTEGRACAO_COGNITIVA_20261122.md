# Integração cognitiva — 22/11/2026

- Sincronizados na branch GitHub `feature/visao-multiusuario-20261122`: politica_esforco.py, execucao_segura.py, recuperacao_contextual.py, auditoria_codigo.py, cognitivo_router.py e app/API/app.py.
- Adicionadas rotas autenticadas POST /cognitivo/planejar e POST /cognitivo/contexto.
- A rota de contexto só retorna documentos consentidos pertencentes ao usuário autenticado.
- Executor paralelo disponível para integração posterior com ferramentas aprovadas.
- Auditoria estática disponível por importação Python, sem endpoint de execução remota.
- 7 testes específicos aprovados no ambiente desta execução.
- Não foi possível homologar a suíte completa anteriormente por falta de google.genai no ambiente de teste.
- NÃO foram alterados Render, Supabase, main nem recursos de produção.
- NÃO foi integrada execução automática de agentes ao chat, nem reconhecimento facial automático.
- Gemini 4 Neon NÃO foi ativado nem validado por API.
- O ZIP contém possíveis dados privados, bancos e segredos da pasta original: não compartilhar publicamente.
