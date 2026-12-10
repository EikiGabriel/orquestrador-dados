# ADR-003: fail-fast em dado de entrada inválido
- Status: aceita (BR-011, BR-012; 06-decisoes-humano.md item 2).
- Contexto: escolher versão ou corrigir valor em silêncio produz receita errada.
- Decisão: validar antes de publicar; falha encerra com exit 2, mensagem `ERRO:` e transação revertida (marts anteriores intactos). Casos: empate de versão, valor/ID/timestamp inválidos, salt ausente ou fraco fora de dev.
- Consequências: o pipeline pode parar por dado ruim do ERP; a correção é na fonte. Risco aceito: falso positivo por formato de timestamp diferente (falha segura). Limitação SEC-10 (salt curto aceito sem `env`) em RT-17.
