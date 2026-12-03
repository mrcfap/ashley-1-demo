# Axyntora — auditoria e correções do ZIP de 20/11/2026

## Escopo
Pacote original: `Ashley Oficial final(20261120-190726).zip` (1.427 entradas). Alterações aplicadas somente à cópia local do pacote, sem atualizar GitHub, Render ou dados externos.

## Alterações implementadas
1. `app/services/memoria_compartilhada.py`: histórico por conta de alterações de palavra; correção explícita no formato "Coloque NOVA em vez de ANTIGA"; validação do valor anterior; consulta da sequência e valor vigente.
2. `app/API/app.py`: instruções de conversa mais naturais, sem sugestões insistentes de testes e livros; recomendação de evolução condicionada a pedidos pertinentes; não afirmar leitura/execução sem evidência; envio de áudio TTS em bytes imutáveis para evitar resposta truncada.
3. `app/triad/api.py`: ao perguntar capacidades no chat dual, o modelo recebe inventário conservador de módulos, sem atribuir recursos exclusivos a Ashley ou Ashen.
4. `tests/test_memoria_correcao_palavra.py`: teste automatizado de histórico, consulta e isolamento por conta.

## Verificação
- `python -m compileall -q app/API/app.py app/services/memoria_compartilhada.py app/triad/api.py`: aprovado.
- `python -m pytest -q tests/test_memoria_correcao_palavra.py`: 1 teste aprovado.
- `python -m pytest -q`: coleta interrompida com 7 erros por dependências não instaladas neste ambiente, incluindo `google.genai`; não equivale a falha comprovada da aplicação no Windows do usuário.

## Pendências
- Memória de nomes/pseudônimos: instrução conversacional ajustada, mas persistência estruturada de relações de identidade não implementada nesta entrega.
- Análise de PDF: instruções contra afirmações falsas reforçadas; execução automática de ferramenta no chat para todos os tipos de pedido ainda exige integração e testes ponta a ponta.
- Voz: correção do transporte de arquivo aplicada; sem homologação real com provedores externos ou navegador.
- Visão e idiomas: não homologados neste ambiente.
- Chat dual: inventário integrado ao prompt; depende de teste com provedor real.

## Segurança
O pacote completo preserva arquivos `.env` e bancos locais que já estavam no ZIP original. Trate-o como arquivo privado: não publique o ZIP nem o envie ao GitHub sem revisar segredos e dados pessoais. A aplicação não foi publicada na Render nesta etapa.
