---
name: regras
description: Registra regras de negócio e contexto do projeto via agente regras-negocio. Aceita texto livre ou caminho de arquivo (PRD, ata, planilha exportada). Use quando o usuário pedir /regras ou quiser ensinar ao squad uma regra, um termo ou um contexto de negócio.
argument-hint: "<texto da regra ou caminho do arquivo>"
disable-model-invocation: true
---

# Registrar regras de negócio

Material do usuário: $ARGUMENTS

1. Se o material for um caminho de arquivo, confirme que ele existe. O agente lê o arquivo; você não precisa colar o conteúdo.
2. Chame o agente `regras-negocio` em modo **INGERIR**, passando o material completo (ou o caminho).
3. Mostre ao usuário, de forma enxuta:
   - as regras criadas ou alteradas (ID e título);
   - a **tabela de cobertura** dos 10 temas: dinheiro, moeda, datas e prazo, terceiros, eventos tardios, registros que não se encaixam, escopo, conflitos, segredos, código existente;
   - os **conflitos**;
   - as **perguntas**, numeradas, cada uma com nível (A ou B) e a opção recomendada, para o usuário responder de uma vez;
   - as linhas `VISTO:` (riscos no código existente), que viram item com dono no próximo `/squad`.
4. Se o usuário responder, chame o `regras-negocio` em INGERIR de novo, só com as respostas. É um agente novo, não continuação do anterior.

Para consultar: `/regras listar` → leia `.squad/context/regras.md` e mostre uma tabela ID | título | status | domínio.

Fora de um run do `/squad`, diga ao agente para usar `avulso-<AAAAMMDD>` como run (os arquivos dele vão para `.squad/runs/avulso-<AAAAMMDD>/`).

Modelo: rode `python3 .squad/bin/squad.py modelo --agente regras-negocio --dificuldade media --modo INGERIR` e passe o resultado no parâmetro `model`. No plugin, o agente se chama `data-squad:regras-negocio`.
