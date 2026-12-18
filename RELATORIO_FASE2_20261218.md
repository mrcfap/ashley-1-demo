# Axyntora — Ashley/Ashen | Fase 2, 18/12/2026

## Entregas
- PostgreSQL para memória episódica explícita, fila persistente de simulação causal, monitores, alertas e registro de decisões. V71 preserva marcos biográficos mediante consentimento.
- Migração aditiva: `app/operations/continuous_schema.sql`. Seis tabelas novas em esquema privado; RLS habilitada e acesso direto revogado para anon, authenticated e service_role. O servidor usa a conexão PostgreSQL configurada. Não há migração automática de dados antigos de SQLite para PostgreSQL, nem importação de dados privados.
- O worker calcula exclusivamente cenários determinísticos já solicitados, serializados por transação. A hospedagem gratuita pode dormir; não há promessa de execução 24/7.
- Novas rotas sob `/agentes/operacoes`: plano, revisão, avaliação da política MCP, indicadores METACORE, IMPACT, cenários ORACLE e diagnóstico de provedores. Requer sessão de adulto administrador que corresponda a ASHLEY_EVOLUTION_OWNER_USER_ID. Não escreve código, não executa ferramentas e não publica alterações.
- DARWIN e IMMUNIS mantêm a promoção bloqueada; revisão sintática não equivale a revisão de segurança, testes executados ou autorização.
- Diagnóstico de Gemini/Groq: configuração é diferente de resposta real. Probe explícito envia somente uma mensagem de teste fixa, com timeout e limite de saída; pode consumir cota. Nenhuma credencial é devolvida.
- Inventário de capacidades consulta as rotas reais do OpenAPI, inclusive routers incluídos; estados conservadores.
- Testes locais: 514 aprovados e três subtestes aprovados. Provedores simulados nos testes. Migração aplicada no Supabase; checagem real de privilégios/RLS e transação sintética revertida, zero registros residuais.
- O linter informa tabelas privadas com RLS sem políticas, comportamento intencional para impedir acesso direto. Dois avisos preexistentes sobre a função de evento `public.rls_auto_enable()` (Security Definer); metadados confirmam função de event trigger, vinculada a um gatilho. Não foi alterada a função gerenciada.

## Operação
- Com DATABASE_URL e migração aplicada, o motor contínuo usa PostgreSQL por padrão. ASHLEY_CONTINUOUS_ENABLED=0 desabilita seu worker. Sem DATABASE_URL, desenvolvimento local usa SQLite; no Render sem armazenamento persistente explícito a função fica desabilitada.
- `GET /cognitivo/continuo/status` requer autenticação e verifica acesso às tabelas. O log `CONTINUOUS_STORAGE_READY backend=postgres` distingue prontidão real de simples configuração.
- Em caso de indisponibilidade do PostgreSQL, a API devolve 503 sem revelar credenciais e o worker tenta novamente depois de 30 segundos; não troca silenciosamente para banco efêmero.
- A evolução autônoma real de código continua dependente de aprovação humana, ambiente isolado e testes independentes. A fila V22 permanece disponível conforme a governação anterior; os novos endpoints são para diagnóstico e plano/revisão, não despacho de ações externas.
- Visão/câmera, voz, imagem, vídeo, música, modelos externos e os módulos experimentais sem conexão homologada ainda requerem teste de ponta a ponta com permissões e cotas reais. Não confundir presença de código ou teste unitário com verificação integral de todos os motores V1–V100.
- Este pacote omite credenciais, bancos de dados operacionais, caches e arquivos privados. O original deve ser preservado.
