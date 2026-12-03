# Axyntora Continuum — integração e validação

Integrado a PlannerAshley, CriticAshley e MemoriaLongoPrazo. O experimento compara uma estratégia básica e uma estratégia predefinida de normalização. A melhoria só é ativada com aprovação explícita, persistida em memória e medida sobre tarefas inéditas separadas do treino. **Não constitui treinamento de modelo nem aprendizado autônomo geral.**

Comando de avaliação local:

```powershell
python -m pytest tests/test_continuum_integracao.py tests/test_continuum_benchmark.py -q
python -m app.continuum.integracao --promover
```

A execução do teste de integração isolado passou (5 testes); a suíte completa não pôde ser coletada neste ambiente porque faltam dependências do projeto (incluindo `google.genai`). O módulo não está conectado ao endpoint público da Ashley e não foi implantado no Render. Não publicar sem revisão de segurança, configuração do banco e teste de produção. 
