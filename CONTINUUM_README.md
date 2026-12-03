# Axyntora Continuum — Protótipo verificável

Este é o **primeiro passo**, não um agente autoevolutivo pronto. O módulo `app/continuum/benchmark.py` registra resultados de tarefas offline em SQLite, separa treino de conjunto inédito, calcula taxas de sucesso e registra falhas e duração. Nenhum dado pessoal é necessário.

Execução: `python -m app.continuum.benchmark --db data/continuum_benchmark.sqlite3`.

Testes: `python -m pytest tests/test_continuum_benchmark.py -q`.

**Limitações:** as tarefas são sintéticas e o executor é determinístico; os 100 desafios web, memória entre sessões, comparação com baseline de LLM, aprendizado com feedback, recuperação após falhas e auditoria completa ainda precisam de integração e avaliação real. Não apresentar a taxa do exemplo como desempenho da Ashley.

**Próximas etapas:** definir 100 tarefas reais com critérios de aprovação, criar baseline, conectar planner/critic/memória de forma isolada, introduzir avaliação de segurança, testar no Windows e no Render antes de produção.
