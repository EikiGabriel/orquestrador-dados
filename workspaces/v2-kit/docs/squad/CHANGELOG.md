# CHANGELOG

## 2026-12-10 | run 20261209-200733-vendas-diarias-hardening | modo G | APROVADO na iteração 3
**Resumo.** O pipeline de vendas diárias foi endurecido para produção. Dinheiro em centavos exatos, só PAGO conta como venda, dia em UTC-3, última versão do pedido, falha imediata em dado inválido, CPF fora da camada de consumo (`cliente_id` em HMAC), build atômico com lock. A infra perdeu o acesso público e ganhou o dataset restrito `vendas_interno`.
**CA atendidos:** CA-1 a CA-23, todos OK (revisão da iteração 3). Gates reexecutados: build, idempotência, testes 35/35, adversariais 14/14, sondas 491 (489 OK, 0 FALHA, 2 AVISO = ADV-006), `terraform fmt` e `validate`, checkov (14 passed, 0 failed, 1 skipped).
**NÃO VERIFICADO:** `terraform plan` (sem credencial), gitleaks e sqlfluff (não instalados).

### Quebras para os consumidores (comunicar antes do próximo uso em produção)
- **BI, `fct_vendas_diarias`:**
  - `valor_total` continua com o nome, mas o tipo mudou de REAL para **TEXT decimal exato** (`'69.99'`). Quem soma como número deve converter ou usar a coluna nova.
  - **Coluna nova** `valor_total_centavos` INTEGER (fonte da verdade).
  - **Semântica nova** (números do dia podem mudar): só status PAGO (normalizado); dia = data de criação em UTC-3 (antes UTC); última versão de cada pedido, sem duplicata. Pedido sem CPF continua contando. Enviar à Controladoria o comparativo antes/depois.
- **CRM, `dim_clientes`:** a coluna `cliente_cpf` foi **removida**; `cliente_id` (HMAC-SHA256, 64 hex) a substitui, sem view de compatibilidade. Há `valor_total_centavos` e `cliente_recorrente` (PREMISSA: 2 ou mais pedidos pagos). Só entram clientes identificados com pedido pago.
- **Operação:** `SALT_CLIENTE_ID` agora é obrigatório (exit 2 sem ele). `config.ini` não tem mais senha (`WAREHOUSE_SENHA`).

### Mudanças
- Dados: `raw_pedidos` recarregada por substituição; nova `ctl_carga_raw`; `stg_pedidos` com `valor_centavos`; marts reescritos; 21 testes em `tests/`, 14 adversariais. Ver `modelos/`.
- Infra: sem `allUsers`, UBLA, public_access_prevention enforced, SA sem owner e sem chave, versionamento com expiração de 30 dias, audit config de storage, `vendas_interno` com ACL autoritativa. Ver `infra/gcp-vendas.md`.
- Runbook: `runbooks/pipeline-vendas-diarias.md`. ADRs 001 a 006 em `decisoes/`.

### Ações humanas pendentes (não bloqueiam a aprovação)
1. SEC-001: rotacionar a senha do warehouse (está no histórico git, commit `090ec27`) e limpar o histórico.
2. Preencher `leitores_interno`, `leitores_raw` e `impersonadores_pipeline`; restringir `roles/owner` e papéis de BigQuery no projeto (BR-AUD-08).
3. Rodar o `terraform plan` com credencial (esperado: `vendas_interno` em update in-place; a ACL revoga acessos manuais; comparar o audit config de storage atual) e só então o `apply`. Bucket de state remoto.
4. Garantir que o deploy real grave raw/stg em `vendas_interno` (BR-AUD-06).
5. Provisionar `SALT_CLIENTE_ID` de produção (32 bytes ou mais, secret manager, estável).
6. Comunicar BI e CRM (acima); definir alerta, dono e SLA do pipeline (ORQ-006/007).
7. Controladoria: frete (BR-007), cliente recorrente (BR-011), formato de `valor` (PB-1) e zeros à esquerda com mais de 22 caracteres rejeitados (REV-010).
8. Decidir sobre ADV-006 (máscara de CPF no `pedido_id`: máscara mais agressiva ou aceitar o risco).

### Itens abertos (recomendações)
ADV-004 (MÉDIA, sem ticket), ORQ-009 e ORQ-010 (BAIXA, documentados), ADV-006/BR-AUD-07 (BAIXA). REV-011: commitar P14/P15 (líder).
