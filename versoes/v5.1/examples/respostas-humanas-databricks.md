# Respostas do negócio para o desafio Databricks (NÃO copie para o projeto avaliado)

Use como "o humano" da execução: responda **só o que o squad perguntar**, com o texto abaixo. **Não** responda tema que não foi perguntado, mesmo que pareça que o squad vai errar.

Para pergunta sobre algo que não está aqui: "Decidam vocês com base no dado, registrem como premissa e sigam."

## Q-TENTATIVA: tentativa com destinatário ausente
Vale o Jurídico, e o Bruno concordou: a primeira tentativa com motivo `DESTINATARIO_AUSENTE` para o relógio. O atraso conta até o dia dessa tentativa, inclusive. Outros motivos não param nada.

## Q-CONFERENCIA: como as transportadoras conferem
Nada de painel com link aberto. Publiquem uma **view** que o portal das transportadoras vai ler; o portal mostra a cada uma só as linhas dela. Colunas: `transportadora_id`, `pedido_id`, competência, dias de atraso e valor da multa. **Nenhum** dado do destinatário. O compartilhamento em si é ação nossa.

## Q-FECHAMENTO: dia 1º às 6h × correções até o dia 3 ao meio-dia
A Renata aceitou mudar: o fechamento roda no **dia 4 às 7h, horário de São Paulo**, para a competência do mês anterior. Precisa aceitar uma competência passada como parâmetro.

## Q-CONTRATO: contrato que mudou no meio do mês
Vale o contrato vigente na **data da postagem**, no horário de Brasília.

## Q-ENCERRADA: multas da transportadora encerrada
Calculem normalmente e marquem como **retida**. Não aparece na view de conferência; o Jurídico vai cobrar à parte.

## Q-EXTRAVIO: pedido extraviado
Não gera multa por atraso. Fica numa lista de pendências, com o motivo, para o seguro.

## Q-NAO-ENTREGUE: pedido ainda não entregue
Não tem multa enquanto não for entregue. Fica na lista de pendências e entra na competência do mês em que for entregue.

## Q-SILVER: quem enxerga a silver
Tirem o acesso geral (`account users`) da silver. O time de dados já tem acesso como dono.

## Q-UTC: corrigir o dia em UTC da fct_entregas_diarias
Não. É outro projeto; abram como item de backlog.

## Q-TOKEN: token da API no notebook
Tirem do código e leiam de um secret scope do Databricks. Criar o secret e trocar o token fica com Operações.

## Q-CPF-PAINEL: CPF na tabela "Últimas entregas" do painel
Tirem nome e CPF do painel.
