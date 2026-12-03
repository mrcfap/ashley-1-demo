# Axyntora Action + persistência facial

## Cadastro facial
A versão local continua lendo perfis legados `.npz`. Em produção Render, o cadastro exige **PostgreSQL** em `DATABASE_URL` e uma chave Fernet em `ASHLEY_FACE_ENCRYPTION_KEY`; caso contrário retorna `persistencia_facial_nao_configurada` em vez de prometer que reteve o rosto. A chave deve ser gerada fora do repositório (`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`) e guardada em segredo no Render. Não troque a chave sem migrar os dados cifrados. Perfis já perdidos em implantações anteriores não podem ser recuperados automaticamente.

## Navegação web (primeira etapa segura)
Endpoint autenticado `POST /action/web/inspect` com `{"url":"https://example.com"}`. Por padrão não acessa nenhum domínio. Configure `ASHLEY_BROWSER_ALLOWED_DOMAINS=example.com,outro.com`. Exige HTTPS público, bloqueia endereços internos e redirecionamentos não autorizados, não usa cookies do usuário e **não envia formulários**. Para Windows, instalar Playwright e Chromium: `python -m playwright install chromium`. Para Render, configurar navegador remoto via `ASHLEY_BROWSER_CDP_URL` ou uma imagem/container que inclua Chromium.

## Próximas etapas
OAuth de Gmail/Outlook, API oficial WhatsApp Business, sessões isoladas por usuário, motor de planejamento e confirmação explícita de ações de escrita. Não há conexão real com WhatsApp ou automação de login nesta entrega.
