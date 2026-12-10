# ADR-001: CPF substituído por cliente_id (HMAC-SHA256)
- Status: aceita (regras BR-005, BR-006, BR-012; 06-decisoes-humano.md item 3).
- Contexto: camadas de consumo não podem conter CPF (LGPD), mas o CRM precisa reconhecer o mesmo cliente.
- Decisão: `cliente_id` = HMAC-SHA256(SALT_CLIENTE_ID, CPF só dígitos), hex minúsculo de 64 chars, calculado em Python. Troca no lugar em dim_clientes (sem v2 nem view com CPF). Sem salt o pipeline falha; sem salt padrão embutido.
- Consequências: QUEBRA de contrato do CRM (coluna `cliente_cpf` removida). Rotação do salt muda todos os ids. CPF permanece só em stg/raw restritos.
- Ação humana: avisar o CRM antes de publicar; guardar o salt de produção no secret manager.
