# Tarefa

Deixar o pipeline de vendas diárias pronto para produção: corrigir tudo que violar as regras de negócio ou de segurança e cobrir cada regra com teste.

Origem: `/squad` do usuário em 2026-12-09.
Regras de referência: `.squad/context/regras.md` (BR-001 a BR-015; BR-009 PENDENTE, não bloqueante).
Respostas do usuário já ingeridas (status normalizado, dia por `criado_em_utc` em UTC-3 fixo, última versão por `atualizado_em_utc` com falha em conflito, centavos inteiros, `cliente_id` = HMAC-SHA256 com `SALT_CLIENTE_ID`, sem CPF em `fct_*`/`dim_*`, `dim_clientes` só pedidos pagos). GRANTs/IAM do time de dados = ação humana.
