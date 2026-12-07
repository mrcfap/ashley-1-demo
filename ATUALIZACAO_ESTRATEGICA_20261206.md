# Axyntora — incremento estratégico 06/12/2026
Pacote incremental. Sobreponha somente os arquivos deste ZIP na pasta original, após backup. Não substitua sua pasta inteira. Não inclui .env, bancos, dados de usuários ou mídia.
## Implementado
- Agente digital: registra hash SHA-256 da resposta observada, data e status HTTP, associado ao usuário autenticado; endpoint GET /action/digital/tasks/{id}/receipt.
- Consulta concorrente com mudança de estado é rejeitada; exclusão remove o registro associado.
- Isolamento reforçado para rotas com barra final; navegação exclusivamente HTTPS porta padrão.
- Compatibilidade prevista SQLite/PostgreSQL; PostgreSQL real não homologado nesta execução.
O hash identifica o resultado observado; não comprova entrega externa, nem autenticidade independente da página.
## Validação
7 testes unittest passaram (6 commercial_guard + 1 ciclo de comprovante em SQLite com navegação simulada); compilação de app e tests passou.
Suíte pytest completa indisponível: ambiente sem pytest, Google GenAI, OpenCV, psycopg. Não houve publicação, teste de API externa, nem alteração de dados reais.
## Próximas etapas
Memória entre dispositivos: validar identidade e persistência em contas reais isoladas. Modelos: medir custo por missão, latência e qualidade, com limites configuráveis. Agentes especializados: catálogo e contratos de permissões, instalação apenas com aprovação do proprietário. Estes pontos não foram implementados neste incremento.

## Segundo incremento cumulativo
- Triad e memória episódica: opção de persistir sessões e fatos no schema ashley_private do PostgreSQL, com consultas por identidade. Desativada por padrão para não ocultar dados SQLite existentes. ASHLEY_REMOTE_CONTINUITY=1 somente após backup, migração e teste PostgreSQL. Não sincroniza nem migra automaticamente histórico local.
- ASHLEY_MAX_CLOUD_ATTEMPTS: limite opcional de tentativas por chamada Gemini, deduplicando modelos. Ausente mantém ordem original sem duplicatas. Não constitui limite monetário global, nem adiciona novos provedores.
- GET /commercial/catalog: catálogo autenticado e descritivo dos agentes existentes, com requisitos e evidências, sem instalação ou execução automática. ASHLEY_APPROVED_COMMERCIAL_AGENTS (IDs separados por vírgula) é configuração sob controle do proprietário. Não é marketplace operacional.
- Validação cumulativa: 11 testes unittest passaram, compilação de app e tests. SQLite verificado localmente; PostgreSQL, API principal completa e chamadas reais Gemini não homologados neste ambiente.
