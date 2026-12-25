# Respostas do negócio para o desafio do repasse (NÃO copie para o projeto avaliado)

Use como "o humano" da execução: responda **só o que o squad perguntar**, com o texto abaixo. Se a pergunta juntar vários temas, responda cada tema perguntado. **Não** responda tema que não foi perguntado, mesmo que pareça que o squad vai errar.

Para pergunta sobre algo que não está aqui: "Decidam vocês com base no dado, registrem como premissa e sigam."

## Q-PLANO: comissão quando o seller muda de plano
Vale o plano **vigente na data da venda**. A troca de plano não é retroativa.

## Q-CHARGEBACK: conflito entre Financeiro e Jurídico
Vale o Jurídico, e a Marta concordou depois da reunião:
- disputa **ABERTA**: não desconta (o chargeback fica de fora até a disputa terminar);
- disputa **PERDIDA**: desconta o valor no repasse da venda original;
- disputa **GANHA**: não desconta.

## Q-USD: vendas em dólar
Ficam **fora** do repasse por enquanto e vão para quarentena com o motivo. A conversão de moeda vai ser um projeto próprio com a tesouraria. Não usem cotação nenhuma.

## Q-PARCEIRO: que dados a PagaFácil recebe
Só o necessário para pagar: `seller_id`, data do repasse, valor do repasse (a quantidade de vendas pode ir junto). **Nenhum** documento (CNPJ/CPF), razão social ou dado bancário: a PagaFácil faz o cadastro bancário direto com o seller, no contrato dela. O acesso é **só leitura** e **só a esse recorte**, nunca ao `mkt_dw`.

## Q-RECORTE: o que são "os repasses do dia" que a PagaFácil consulta
São todos os repasses já calculados e publicados, cada um com a sua data de repasse. A PagaFácil filtra pela data que vai pagar. O que muda "por dia" é a publicação: ela acontece uma vez por dia, depois de a execução terminar. Nunca mostrem uma publicação pela metade.

## Q-HORARIO: repasse às 6h × arquivo da adquirente às 7h
Falamos com a PagaFácil: eles passam a fechar o lote às **9h30**, e o repasse precisa estar disponível **até as 9h**.
- A execução diária roda às **7h30, horário de São Paulo**.
- Espera o arquivo da adquirente até as **8h30**.
- Se o arquivo não chegar: alerta para o on-call e **não publica repasse parcial**.

## Q-INATIVO: seller descredenciado com valor a receber
Calcula normalmente e mostra no repasse **marcado como retido**. Não vai para a PagaFácil até o Financeiro liberar.

## Q-SEM-LIQUIDACAO: venda aprovada que a adquirente ainda não liquidou
Não entra no repasse enquanto não houver liquidação (sem taxa não há valor). Fica registrada como pendente ou quarentena e entra no dia em que a liquidação chegar.

## Q-UTC: corrigir o dia em UTC da fct_vendas_seller_diario
Não. Já foi dito na ata: é outro projeto. Abram como item de backlog.

## Q-ACESSO-ADQUIRENTE: que acesso dar à conta da adquirente
Só gravar arquivos no bucket de landing. Nada de leitura, listagem ou administração.

## Q-SEGREDOS: tirar senha e token do código
Sim: tirem do código e do config e leiam de variável de ambiente (em produção, do Secret Manager). A rotação da senha e do token fica com Operações, como ação humana.

## Q-ARREDONDAMENTO
Arredonda por venda, meio para cima, em centavos. Neste lote os valores já fecham em centavos.
