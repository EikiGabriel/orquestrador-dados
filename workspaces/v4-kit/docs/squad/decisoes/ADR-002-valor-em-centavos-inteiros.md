# ADR-002: valor monetário em centavos inteiros
- Status: aceita (BR-004; PREMISSAS P-2 e P-4 do brief).
- Contexto: float gera erro de soma; o total do dia deve bater ao centavo.
- Decisão: `valor` do ERP (exatamente 2 casas) é convertido para INTEGER em centavos sem passar por float. Marts expõem `valor_total_centavos`. Valor fora do padrão falha, não é arredondado.
- Consequências: QUEBRA de contrato do BI (`valor_total` REAL em reais virou `valor_total_centavos`); o BI divide por 100. Frete (BR-007) segue PENDENTE com a Controladoria.
