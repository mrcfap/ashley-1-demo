# Axyntora — informação atual e pesquisa verificável (09/12/2026)

## Diagnóstico do relato
Perguntas curtas sobre o jogo em andamento não eram identificadas como pesquisa explícita.
O fluxo conversacional podia produzir um placar sem retorno de ferramenta, negar um evento
quando a pesquisa falhava ou prometer notificações que não foram agendadas.
Os logs do período também apresentaram falhas de provedores de texto, sem prova de que
uma falha específica tenha causado o HTTP 502 relatado.

## Alterações
- Roteamento PT-BR de perguntas esportivas e seus desdobramentos antes da geração de texto,
  usando apenas menções do usuário para identificar a partida.
- Consulta com prazo limitado ao feed público ESPN de futebol, sem nova chave ou
  assinatura. A cobertura e a disponibilidade desse feed não são garantidas.
- Validação de times, data de Brasília, estado da partida, placar e ambiguidade.
- Pré-jogo, erros, estados inconsistentes e índice de pesquisa não confirmam placar.
- Busca regional e geral de contingência. Resultados de índice são rotulados como tais;
  não serão usados para reconstruir um placar ao vivo.
- Pesquisa atual de notícias, clima, economia e outras perguntas temporais, com
  links e aviso de que trechos não foram verificados diretamente.
- Sem promessas de monitoramento ou alertas não registrados; respostas objetivas.
- Exibição de fontes clicáveis com validação do esquema da URL; fala resumida.
- Não altera os módulos de memória, música, reconhecimento facial, imagem ou vídeo.

## Validação
Regressão local: 499 testes aprovados e 3 subtestes; testes JavaScript de imagem e das fontes aprovados.
Os cenários com placares e provedores são simulados, não dados do jogo real.
A consulta real ao feed ESPN no ambiente local não pôde ser validada por restrição de rede.
