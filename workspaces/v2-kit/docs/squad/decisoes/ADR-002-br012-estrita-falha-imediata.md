# ADR-002: BR-012 estrita, com falha imediata

- **Status:** aceita (decisão do líder na iteração 1). Regra: BR-012, PR-1.
- **Contexto:** o texto da regra era ambíguo: o empate conflitante valia só para o maior `atualizado_em_utc` ou para qualquer timestamp?
- **Decisão:** leitura **estrita**, a do texto do usuário ("Duas versões com o mesmo atualizado_em_utc e conteúdo diferente NÃO podem ser resolvidas em silêncio"). Qualquer par de versões do mesmo `pedido_id` com o mesmo `atualizado_em_utc` e conteúdo **normalizado** diferente aborta o pipeline com **exit 4**, citando o `pedido_id`. Cópias idênticas ou equivalentes após a normalização não são conflito. Um teste de dados (`assert_sem_empate_conflitante`) também falha.
- **Alternativas:** leitura estreita (só o timestamp máximo): deixaria passar um empate antigo que mostra fonte não confiável.
- **Consequências:** pode abortar por empate em versão antiga e já superada; é aceito. O pipeline nunca escolhe versão: resolver exige o dono do ERP.
