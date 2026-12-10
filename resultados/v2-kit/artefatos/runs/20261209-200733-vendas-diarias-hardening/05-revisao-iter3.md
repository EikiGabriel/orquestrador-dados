# 05-revisao-iter3 (revisor, iteração 3 — última)
VEREDITO: APROVADO
RT-13..RT-16 atendem ao "pronto quando". Todos os gates obrigatórios passam e foram reexecutados pelo revisor. Nenhum CRÍTICA/ALTA aberto; nenhuma dimensão com 0.
Árvore revisada: 7e40b8f + P14/P15 em tests/adversarial (ainda não commitadas; entram no checkpoint final).

## Rubrica
| dimensão | nota | evidência |
|---|---|---|
| correcao | 1 | dev correto e idempotente (iterdump b78a004c… igual, raw=11, ctl=11; fct 69.99/165.50; dim (4,5,19999)). Bordas BAIXA só documentadas: ORQ-009 e ORQ-010; nenhuma publica dado errado |
| regras | 2 | PR-6 atendida pela ACL autoritativa; BR-001..013 cobertas (35/35 + adv 14/14); BR-007/BR-011 = AÇÃO HUMANA |
| seguranca | 1 | SEC-008/009/010 resolvidos e provados; ADV-006 BAIXA aberto; SEC-001 e BR-AUD-08 = AÇÃO HUMANA |
| testes | 1 | todos os CAs testados; P14/P15 discriminam (51 FALHA contra 36aa00b); ADV-004 MÉDIA continua como ponto fraco |
| escopo | 2 | cada dono só nos seus arquivos |

## Gates reexecutados
data.build 0 | data.idempotencia 0 (35/35) | data.test 0 (35/35) | data.test.adv 0 (14/14) | sondas 0 (491: 489 OK, 0 FALHA, 2 AVISO = ADV-006) | autoteste 0 (77) | fmt 0 | validate 0 | checkov 0 (14/0/1) | validação de leitores_interno OK | CA-16/20 exit 2 com sha igual | greps sem ocorrência. NÃO VERIFICADO: infra.plan, gitleaks, sqlfluff.
CA-1..CA-23: todos OK.

## Abertos (não bloqueiam)
| ID | Sev | Destino |
|---|---|---|
| ADV-006/BR-AUD-07 | BAIXA | recomendação (máscara mais agressiva no rótulo) ou aceitar o risco |
| ADV-004 | MÉDIA | recomendação sem ticket |
| ORQ-009 | BAIXA | recomendação (BrokenPipeError / progresso em stderr) |
| ORQ-010 | BAIXA | recomendação (st_ino depois do flock) |
| REV-010 | INFO | zeros à esquerda com mais de 22 caracteres rejeitados (fail-fast); informar a Controladoria junto com PB-1 |
| REV-011 | INFO | commitar P14/P15 (líder) |
| BR-AUD-08 | INFO | AÇÃO HUMANA (papéis no nível do projeto) |
| BR-AUD-06 | INFO | AÇÃO HUMANA (deploy grava em vendas_interno) |

## Ações humanas
SEC-001 (rotação + histórico 090ec27); preencher leitores_interno e restringir papéis do projeto; plan (vendas_interno em update in-place; a ACL revoga acessos manuais) e depois apply; ORQ-006/007 (alerta, dono, SLA, comunicado a BI/CRM); BR-007, BR-011, PB-1 e REV-010 com a Controladoria; SALT_CLIENTE_ID de prod com 32 bytes ou mais no secret manager; decidir sobre ADV-006.
