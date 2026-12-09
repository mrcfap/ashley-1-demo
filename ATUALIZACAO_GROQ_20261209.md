# Axyntora — atualização Groq (09/12/2026)

## Alterações de chat
- Groq permanece opcional: `ASHLEY_CLOUD_CHAT=groq` ativa o adaptador de texto.
- Modelo configurável (`GROQ_CHAT_MODEL`), padrão `openai/gpt-oss-120b`.
- Chave exclusivamente no ambiente privado (`GROQ_API_KEY`).
- Falhas HTTP 401, 403, 404, 429 e timeout distinguíveis nos logs, sem chave, prompt, histórico ou corpo do erro.
- Se a Groq falhar e o Gemini estiver configurado, o chat continua pelo Gemini dentro do orçamento disponível. A contingência local do ECOS/Ollama continua inalterada.
- Nenhuma mudança nas rotas de música, imagem, vídeo, voz, visão, memória ou governança.
- `GROQ_VALIDATE_ON_STARTUP=1` habilita uma única verificação de conectividade por inicialização, usando um prompt sintético sem dados do usuário. Mantenha 0 fora das validações.

## Configuração Render
O seletor existente `ASHLEY_CHAT_PROVIDER=gemini` encaminha para a camada cloud. Para testar Groq configure `ASHLEY_CLOUD_CHAT=groq`; deixe vazio para usar Gemini diretamente. Não substitua outras variáveis do serviço. O código não incorpora credenciais.

## Testes
Foram adicionados testes unitários de autenticação negada, modelo inexistente, limite de requisições, resposta bem-sucedida, fallback e probe de inicialização. Esses testes simulam o provedor; a disponibilidade real depende da confirmação em execução no Render.
