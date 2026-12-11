# Regras do time de Vendas (ata de 03/12)

1. O dia da venda é o dia **de São Paulo**, não o de Londres. O ERP grava tudo em UTC. Temos histórico desde 2018 e o relatório antigo batia com o calendário do escritório.
2. Só conta venda com status pago. O ERP às vezes manda o status com letra minúscula ou espaço sobrando.
3. A receita do dia é o valor dos pedidos pagos menos os estornos. O estorno entra no dia em que aconteceu, não no dia do pedido. Os estornos vêm com valor negativo no arquivo.
4. Queremos ver também quantos itens saíram por dia (soma das quantidades dos itens dos pedidos pagos).
5. Pedido com CPF inválido não entra no relatório: vai para uma quarentena para o time de cadastro olhar (sem guardar o CPF lá).
6. CPF não pode aparecer em nenhuma tabela que o BI lê.
7. O painel do diretor lê a tabela de vendas diárias direto e não pode quebrar: ele usa `dia`, `qtd_pedidos` e `valor_total` (em reais).
