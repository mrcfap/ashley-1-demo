# Axyntora — Correções de confiabilidade (09/12/2026)

## Evidências
- Render: inicialização 13:57:01–13:57:32 (Brasília), /health voltou a 200 às 13:57:44. A causa subjacente do reinício não foi determinada.
- POST /imagem/processar retornou 429 às 13:59:13. A frase "melhore" isolada não era reconhecida como referência visual na interface.
- Groq registrou respostas bem-sucedidas, além de 429 e 413; fallback Gemini existente foi acionado.
- Supabase: três registros estruturados relativos ao nome do cachorro continham Pitu, mas nenhum classificado como fato pessoal confirmado. A consulta anterior por pronome não resolvia o referente.
- O acompanhamento de bem-estar utilizava SQLite local, sujeito à perda em reinicializações de serviços sem disco persistente.

## Mudanças
- Melhorias simples de foto são realizadas diretamente nos pixels com Pillow (contraste, cor e nitidez), sem consumo de cotas de IA. Sem alteração semântica ou promessa de retoque criativo.
- A câmera no modal pode capturar ao executar; comandos de referência sem foto são bloqueados também na API. As fotos anteriores continuam disponíveis durante a conversa, isoladas por persona.
- Análise de foto usa contingência Groq Qwen 3.8 quando Gemini falhar. Retorna descrição textual, jamais imagem. Edições criativas continuam dependentes do provedor de imagem; erro explícito quando indisponível. Agnes segue bloqueada até confirmação da promoção gratuita.
- Fatos pessoais explícitos e correções naturais são reconhecidos sem LLM; prioridade a fatos confirmados, leitura por conta, suporte limitado a pronomes contextualizados e histórico explícito.
- Consentimento de bem-estar persistido no schema privado do PostgreSQL quando DATABASE_URL estiver configurado. Sem migração implícita de antigos consentimentos locais: opção fica desativada até autorização verificável. Armazena somente tema genérico de bem-estar, quando consentido; não promete registro de relatos íntimos ou métricas.
- Aviso de conexão distingue falha de comunicação e anuncia recuperação.
- Fluxos de vídeo, música, memória longa, voz, reconhecimento e demais motores preservados.

## Validação
- Testes Python: 479 aprovados, 3 subtestes aprovados (sem chamadas pagas; mocks/SQLite local).
- Testes JavaScript: upload, análise, edição, captura ao executar, referência original, isolamento por persona, cancelamento e geração nova.
- Testes reais com câmera, cotas dos provedores e processamento criativo ainda dependem da sessão e da disponibilidade das APIs.
- O arquivo ZIP não carrega credenciais .env; configure o ambiente local com os valores privados já existentes.
