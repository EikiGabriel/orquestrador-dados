# ADR-004: `cliente_id` em HMAC-SHA256 no lugar do CPF

- **Status:** aceita. Política do humano, item 3. Regras: BR-005, BR-006, BR-013, PR-4, PR-11, PR-14.
- **Contexto:** o CRM precisava reconhecer o cliente recorrente sem receber o CPF (LGPD). Hash simples de CPF é reversível por força bruta.
- **Decisão:** `cliente_id = HMAC-SHA256(chave = SALT_CLIENTE_ID em UTF-8, mensagem = dígitos do CPF)`, hex minúsculo, 64 caracteres. Os dígitos entram como vieram (sem completar zeros nem validar dígito verificador). Sem salt (ausente, vazio ou só espaços), o pipeline falha com exit 2; não há valor padrão. O HMAC é calculado em Python (função SQL `hmac_cliente`), porque o SQLite não o tem. Salt com menos de 32 bytes gera só um aviso em stderr (sem mostrar valor nem tamanho), porque o salt de dev tem 11 bytes e foi definido pelo usuário. Em produção, 32 bytes ou mais do secret manager.
- **Alternativas:** SHA-256 sem chave (reversível); manter o CPF (viola BR-005).
- **Consequências:** **quebra intencional para o CRM**: `cliente_cpf` sai e `cliente_id` entra, sem view de compatibilidade. O salt de produção precisa ser estável, pois trocá-lo muda todos os ids. Provisionar o salt é ação humana. `cliente_recorrente` (2 ou mais pedidos pagos) é PREMISSA (BR-011).
