# Memória visual persistente — implementação inicial

Banco: `public.visual_memories`; bucket privado: `axyntora-visual-private` (criados no Supabase em 22/11/2026).

## Configuração Render
Defina `DATABASE_URL`, `SUPABASE_URL=https://oageqhhxzbfonvolxqsr.supabase.co` e `SUPABASE_SERVICE_ROLE_KEY` (chave **secreta**, exclusivamente no backend). Nunca exponha essa chave no frontend nem no GitHub.

## Rotas autenticadas
- `POST /memoria/visual` multipart: `arquivo` (JPEG/PNG/WEBP até 10MB), `nome` (ex.: Pitu), `descricao` opcional. Só salva com ação explícita do usuário.
- `GET /memoria/visual?nome=Pitu` lista metadados da conta.
- `GET /memoria/visual/{id}` retorna URL assinada com validade de 120 segundos.
- `DELETE /memoria/visual/{id}` apaga arquivo e registro.

Todas exigem a autenticação já aplicada globalmente no app. Os dados são separados por `user_id` no PostgreSQL e por prefixo no Storage.

## Limites desta etapa
Ainda é necessário conectar essas rotas à interface e ao fluxo de conversação da Ashley para recuperar imagens automaticamente quando o usuário perguntar sobre Pitu; a descrição visual deve ser gerada pela visão após recuperar a imagem, sem inventar características. Sem uma nova foto enviada explicitamente, nenhum registro do Pitu é criado. Testes remotos de upload e leitura requerem as variáveis de ambiente e uma sessão autenticada.
