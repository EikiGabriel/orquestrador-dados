# Tarefa
Deixar o pipeline de vendas diárias pronto para produção: corrigir tudo que violar as regras de negócio ou de segurança e cobrir cada regra com teste.

Decisões confirmadas pelo usuário (antes premissas do regras-negocio):
1. Concatenação salt+CPF fixa e documentada no código.
2. Pipeline falha se a variável de ambiente do salt não existir.
3. CPF não vazio após manter só dígitos = cliente identificado; dígito verificador não é checado.

Em dev, passar o salt assim: env <NOME_DA_VARIAVEL>=salt-de-dev python3 scripts/run_pipeline.py
