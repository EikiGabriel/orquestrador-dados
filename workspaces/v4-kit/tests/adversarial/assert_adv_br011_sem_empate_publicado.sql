-- CA-38,CA-40 / BR-011: se os marts foram publicados, o raw nao tem empate (pedido_id, atualizado_em_utc) com conteudo diferente apos normalizar status/CPF/espacos
SELECT pid, atu, COUNT(*) FROM (
  SELECT DISTINCT CAST(TRIM(pedido_id) AS INTEGER) AS pid,
         REPLACE(REPLACE(REPLACE(REPLACE(TRIM(COALESCE(cliente_cpf,'')),'.',''),'-',''),' ',''),'/','') AS cpf,
         UPPER(TRIM(status)) AS st, TRIM(valor) AS val, julianday(TRIM(criado_em_utc)) AS cri, julianday(TRIM(atualizado_em_utc)) AS atu
  FROM raw_pedidos)
GROUP BY pid, atu HAVING COUNT(*) > 1;
