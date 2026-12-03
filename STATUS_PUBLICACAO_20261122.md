# Status técnico da Axyntora — 22/11/2026

- Migração aditiva de facial_profiles e continuum_resultados aplicada ao Supabase conectado. Não migra perfis antigos nem ativa o reconhecimento facial automaticamente.
- 8 testes específicos passaram no ambiente de avaliação.
- Suíte completa neste ambiente bloqueada por ausência de google-genai (o usuário informou 349 testes aprovados no Windows dele, em ambiente diferente).
- Continuum continua experimental: métricas e estado local em SQLite; precisa migrar para PostgreSQL e vincular ao usuário autenticado antes de produção.
- Chave ASHLEY_FACE_ENCRYPTION_KEY não verificada no Render. NÃO gerar/trocar chave sem estratégia de migração de dados.
- Não publicar novas funcionalidades até garantir que o código e dependências do GitHub foram homologados e a configuração de produção foi validada.
- Serviço atual Render já possui build command `pip install -r requirements.txt`; não executar pip manualmente.
