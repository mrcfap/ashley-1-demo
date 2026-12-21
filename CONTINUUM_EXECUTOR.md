# CONTINUUM — execução durável, versão inicial
Preserva os módulos anteriores de benchmark. Adiciona fila durável, executor separado,
interface e aprovação por conta adulta autenticada. A fila local usa SQLite; em Render
exige DATABASE_URL (Postgres) e um worker em nuvem configurado com a mesma base.
Não há tarefa executada dentro do navegador. Uma tarefa possui planejamento, 1–12
partes, revisão e checkpoints após cada chamada. Modelos são chamados pelo GROQ existente.
O worker usa leases, retomada, limite de três tentativas por etapa e rejeição de gravações
atrasadas depois de cancelamento. Não substitui arquivos nem faz pagamentos/publicações.
A revisão é outra chamada ao mesmo modelo, não uma auditoria independente.

## Operação local
1. Configurar GROQ_API_KEY privadamente. Instalar requirements.txt.
2. Iniciar a aplicação: uvicorn app.API.app:app.
3. Em outro terminal: python -m app.continuum.worker.
4. Entrar na Axyntora e clicar CONTINUUM. Fechar a interface não encerra o worker.
5. Para continuar com o computador desligado, o worker deve estar em uma máquina distinta
   e permanentemente disponível. Nunca cadastrar DATABASE_URL ou chaves no Git.

## Render (ativação pendente)
Criar um **Background Worker** separado, conectado ao mesmo repositório e branch,
runtime Python, comando de build pip install -r requirements.txt, comando de início
python -m app.continuum.worker. Configurar DATABASE_URL e GROQ_API_KEY nos segredos
do serviço; verificar custos antes de criar. A aplicação e worker precisam compartilhar
a base Postgres. Validar heartbeat, tarefa sintética, fechamento da interface, retomada
e download antes de anunciar operação em produção. Nenhum novo serviço foi provisionado
por este pacote.

## Limitações desta versão
Exporta Markdown, DOCX e XLSX (planilhas com tabelas estruturadas). Programas são propostas de
código não executado, músicas são letras/especificações (não áudio), logística não consulta
transportadoras. Os sandboxes são lógicos (dados por tarefa); não há sandbox de SO para
executar código arbitrário. O conteúdo fornecido é enviado ao Groq com confirmação do usuário.
Não há garantia de livro completo ou qualidade editorial; requer revisão. O limite de
12 partes e 3.000 tokens por chamada controla o consumo; cada etapa pode ser repetida.
O PostgreSQL e o provedor reais precisam ser homologados em ambiente controlado.
