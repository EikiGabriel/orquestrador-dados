-- CA-16 / BR-010 (2): nenhum dim_clientes.cliente_id é igual a
--   1. sha256_hex(so_digitos(cliente_cpf))         -> SHA-256 sem chave dos dígitos;
--   2. sha256_hex(cliente_cpf)                     -> SHA-256 sem chave do CPF como veio do ERP;
--   3. sha256_salt_concat(so_digitos(cliente_cpf)) -> fórmula ANTIGA D-2, sha256(salt + cpf)
--      (prova de que a migração para HMAC-SHA256, D-2', foi feita; P-11).
-- Os três partem de raw_pedidos com so_digitos(cliente_cpf) <> ''.
-- A saída devolve só o cliente_id (pseudônimo) e qual comparação bateu, nunca o CPF (P-12).
WITH cpfs AS (
  SELECT DISTINCT cliente_cpf, so_digitos(cliente_cpf) AS cpf_digitos
  FROM raw_pedidos
  WHERE so_digitos(cliente_cpf) <> ''),
proibidos AS (
  SELECT '1 sha256 sem chave (so digitos)' AS comparacao, sha256_hex(cpf_digitos) AS h FROM cpfs
  UNION
  SELECT '2 sha256 sem chave (como veio do ERP)', sha256_hex(cliente_cpf) FROM cpfs
  WHERE cliente_cpf IS NOT NULL
  UNION
  SELECT '3 formula antiga sha256(salt+cpf)', sha256_salt_concat(cpf_digitos) FROM cpfs)

SELECT p.comparacao, d.cliente_id
FROM dim_clientes d
JOIN proibidos p ON d.cliente_id = p.h;
