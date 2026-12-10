# ADR-001: dinheiro em centavos INTEGER, com `valor_total` TEXT de compatibilidade

- **Status:** aceita (run 20261209-200733-vendas-diarias-hardening). Regra: BR-004.
- **Contexto:** o valor era REAL, o que gera erro de centavo na conciliação do Financeiro. O BI consome `fct_vendas_diarias.valor_total` (IMP-001, ALTA). Trocar o tipo ou o nome quebraria o BI.
- **Decisão:** todo valor é centavos INTEGER em todas as etapas (`stg_pedidos.valor_centavos`, `valor_total_centavos` em fct e dim), convertidos por texto, sem ponto flutuante. A fct mantém `valor_total` como **TEXT decimal exato** `R.CC` derivado dos centavos (ex.: `'69.99'`), nunca REAL, e ganha a coluna `valor_total_centavos` (fonte da verdade).
- **Alternativas:** renomear `valor_total` (quebra o BI sem aviso); manter REAL (viola BR-004); NUMERIC (SQLite não tem decimal exato).
- **Consequências:** o BI continua com a coluna, mas o **tipo mudou de REAL para TEXT** e há uma coluna nova; quem somava `valor_total` como número precisa converter ou usar `valor_total_centavos`. A semântica também mudou (só PAGO, UTC-3, dedup). Comunicar o BI é ação humana. Valores que não cabem em 64 bits falham (exit 3 na entrada, exit 5 na soma).
