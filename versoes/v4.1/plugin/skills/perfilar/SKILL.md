---
name: perfilar
description: Perfila uma tabela, fonte ou arquivo de dados em dev com o agente perfilador-dados (nulos, duplicatas, domínios, fuso, faixas), mascarando dados pessoais. Use quando o usuário pedir /perfilar.
argument-hint: "<tabela | arquivo | fonte> [colunas ou regras de interesse]"
disable-model-invocation: true
---

# Perfil de dados

Pedido: $ARGUMENTS

Chame o agente `perfilador-dados` com o objeto e, se houver, as colunas ou regras de interesse. Ele grava o perfil reutilizável em `.squad/perfis/<objeto>.md`. Mostre ao usuário um resumo e as SURPRESAS. Se alguma surpresa parecer regra de negócio, ofereça registrá-la com `/regras`.

Fora de um run do `/squad`, diga ao agente para usar `avulso-<AAAAMMDD>` como run (os arquivos dele vão para `.squad/runs/avulso-<AAAAMMDD>/`).

Modelo: rode `python3 .squad/bin/squad.py modelo --agente perfilador-dados --dificuldade media` e passe o resultado no parâmetro `model`. No plugin, o agente se chama `data-squad:perfilador-dados`.
