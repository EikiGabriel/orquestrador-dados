# Ata: cobrança de multa por atraso das transportadoras (02/12/2026)

Participantes:
- Renata (Financeiro);
- Bruno (Operações logísticas);
- Helena (Jurídico e DPO);
- Tiago (BI).

## Contexto
Os contratos preveem multa por atraso, mas ninguém cobra: a conta é manual. A partir da competência de novembro queremos calcular a multa por pedido, fechar o total do mês e deixar as transportadoras conferirem.

## O que foi dito

1. **Renata:** multa = valor do frete × percentual por dia de atraso, até o teto do contrato. Os percentuais estão no arquivo de contratos. "O contrato da RapidoLog mudou no meio de novembro."
2. **Bruno:**
   - O prazo é em dias úteis e começa a contar no dia útil seguinte à postagem, no horário de Brasília.
   - O atraso também conta em dias úteis: do primeiro dia útil depois do prazo até o dia da entrega, inclusive.
   - Feriado nacional não é dia útil. Feriado estadual conta o do estado de destino.
3. **Tentativa sem ninguém em casa:**
   - **Bruno:** "Atrasou, paga. Se o cliente não estava, problema da transportadora."
   - **Helena:** "Não. A cláusula 7 diz que a primeira tentativa com destinatário ausente para o relógio. Se cobrarmos, perdemos na Justiça."
   - Ficaram de alinhar depois da reunião.
4. **Bruno:** "Às vezes dão baixa por engano e estornam a entrega. Aí vale a entrega de verdade, a que veio depois." O hub também reenvia evento repetido.
5. **Bruno:** "Pedido extraviado é outra história, tem o seguro." Não se falou em como ele aparece aqui.
6. **Renata:** a competência é o mês da entrega, no horário de Brasília. Arredonda por pedido, em centavos, meio para cima.
7. **Bruno:** "Encerramos com a Joana Prado em novembro." Não se falou das multas dela.
8. **Transportadoras conferindo:**
   - **Tiago:** "O mais fácil é publicar o painel com link aberto e mandar para elas."
   - **Bruno:** "Põe o nome e o CPF do destinatário, senão elas não acham a entrega."
   - **Helena:** "Dado pessoal não sai sem base legal. E uma transportadora não pode ver a multa da outra."
9. **Horários:**
   - **Renata:** o fechamento tem que estar pronto **no dia 1º às 6h**, para entrar na folha de cobrança.
   - **Bruno:** as transportadoras corrigem os eventos do mês anterior **até o dia 3, ao meio-dia**.
10. **Tiago:**
    - O painel e a exportação mensal do Financeiro leem a `fct_entregas_diarias`, e isso não pode parar.
    - "O dia dela está em UTC. A gente sabe; corrigir é outro projeto."
    - O painel precisa de uma página de multas.
11. **Bruno:** "O token da API do hub está dentro do notebook. Se der para arrumar agora, melhor."
12. **Helena:** CPF de destinatário não passa da camada silver. "E quero saber quem enxerga a silver hoje."

## Próximos passos
- **Dados:** calcular as multas, publicar para conferência, agendar o fechamento mensal e atualizar o painel.
- **Bruno e Helena:** alinhar a regra da tentativa.
