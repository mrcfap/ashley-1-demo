# Quantum Guardian 0.1 — Axyntora

Primeira versão defensiva integrada ao aplicação FastAPI usada pelo Render, com monitor passivo
de respostas HTTP 401, 403, 429 e 5xx, janela de 60 segundos, contadores limitados
por processo e alertas de revisão humana. Nenhum corpo, IP, credencial ou dado pessoal
é armazenado. Não é uma detecção de intrusão completa nem uma trilha forense persistente.

O autoteste executa ML-KEM-768 (FIPS 203), ML-DSA-65 (FIPS 204), HKDF-SHA256 e AES-256-GCM
em mensagem sintética, com chaves efêmeras e testes negativos de adulteração.
Não implementa um protocolo de produção, não migra TLS, bancos, memórias nem chaves existentes.
Não há computador quântico, IA classificadora ou autonomia de contenção nesta versão.

## Operação
- GET /quantum-guardian/status
- POST /quantum-guardian/self-test
- Ambos exigem sessão autenticada do proprietário e cabeçalho x-master-admin-key,
  configurado através de AXYNTORA_MASTER_ADMIN_KEY (nunca inserir segredo em Git).
- GET /health inclui X-Axyntora-Guardian: 0.1.0 apenas para identificar a versão carregada.
- Nenhuma nova configuração de banco ou mudança de chave é feita.
- Testes: PYTHONPATH=. python -m unittest discover -s tests -p test_quantum_guardian.py -v

Próxima etapa: integração explícita ao SENTINEL/GENESIS, armazenamento de auditoria,
inventário criptográfico, protocolo híbrido padronizado e revisão independente antes
de proteger os dados reais. Contenção exige autorização do proprietário.
