# Axyntora — fluxo visual integrado (09/12/2026)

- Interface principal: Gerar imagem reúne upload PNG/JPEG/WebP, captura de câmera, instruções, execução e cancelamento.
- Com referência, o pedido é encaminhado para análise visual ou edição com os pixels da imagem; sem referência, a geração textual existente permanece. Uma solicitação que exige uma fotografia não gera outra imagem fictícia.
- A última fotografia e a referência original permanecem apenas na conversa corrente da página; são descartadas ao iniciar nova conversa. Não são gravadas no armazenamento do navegador. Captura de câmera explícita, sem cadastro biométrico automático. A câmera do modal é desligada ao fechar.
- A edição usa Gemini com a foto anexada e não Cloudflare texto-para-imagem; geração sem referência conserva o roteamento anterior. Não foram ativados planos pagos. Resultado em produção depende da disponibilidade e cota da API Gemini.
- Limites da fotografia: 10 MB/20 megapixels; normalização de até 2048 px por dimensão, metadados removidos. Arquivos temporários eliminados após o processamento; o resultado é protegido pela sessão autenticada.
- A API de arquivos comum também encaminha fotografias à visão; documentos continuam no extrator de texto.
- Inclui a integração Groq anterior e o ajuste de vídeo (consulta assíncrona Gemini, até 1050 s).
- Validação local: 472 testes Python e 3 subtestes, além de teste de handlers JS com câmera/rede simuladas. O Chromium não está disponível neste ambiente; a câmera física e as respostas reais dos provedores exigem homologação em produção.
- ZIP de distribuição: use a configuração .env que já possui; credenciais não são incluídas. Mantenha cópia de segurança dos seus dados e .env antes de atualizar.
