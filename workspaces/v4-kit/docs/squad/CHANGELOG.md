# Changelog

## 2026-12-10 - run 20261210-162103-pipeline-vendas-diarias-pronto-para (modo G, aprovado na iter 3)
Entregue: staging com versão vigente e dedup; marts em centavos; `cliente_id` HMAC; fail-fast; 37 testes SQL, 15 adversariais, 15 checks; infra endurecida (ver infra/gcp.md).

QUEBRAS DE CONTRATO
- BI (`fct_vendas_diarias`): `valor_total` (REAL) -> `valor_total_centavos` (INTEGER); `dia` em UTC-3; só PAGO.
- CRM (`dim_clientes`): `cliente_cpf` removida; chave `cliente_id` (HMAC); métricas só de pagos.
- Infra: novos `vendas_restrito` e bucket de logs; ACL do dataset `vendas` autoritativo.

AÇÕES HUMANAS (bloqueiam produção, não o código)
- H-1 rotacionar a credencial do warehouse (vazou no histórico git) (SEC-08).
- H-2 squash, reflog expire e gc até o `dev.db` sumir do histórico (SEC-07).
- H-3 purgar `pipeline/config.ini` antigo de master.
- Avisar BI e CRM da quebra de contrato antes de publicar.
- Criar bucket de state (IAM só para a SA do terraform) e `init -migrate-state`; definir `leitores_dataset`, `leitores_auditoria`, `sa_terraform_email`; rodar plan/apply; confirmar retenção de logs 365d (PREMISSA).
- Validar `env=prod` com salt de dev dá exit 2.
- Controladoria: frete (BR-007) e recorrente (BR-010) PENDENTES.

Backlog aberto: RT-17 (fail-closed do salt), RT-18 (audit_config), RT-19, RT-20, RT-21, RT-22, RT-16.
NÃO VERIFICADO: terraform plan, gitleaks, sqlfluff.
