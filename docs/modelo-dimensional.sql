-- Modelo dimensional da MercadoFacil (esquema estrela).
-- SQL ANSI. Testado em SQLite 3 (biblioteca padrão do Python) por
-- scripts/validar_modelo_dimensional.py, que carrega a amostra e executa a consulta.
-- Em Athena/Redshift, troque INTEGER PRIMARY KEY por BIGINT e use DECIMAL(18,2) (já usado).

DROP TABLE IF EXISTS fato_evento;
DROP TABLE IF EXISTS fato_review;
DROP TABLE IF EXISTS dim_tempo;
DROP TABLE IF EXISTS dim_produto;
DROP TABLE IF EXISTS dim_usuario;
DROP TABLE IF EXISTS dim_tipo_evento;

CREATE TABLE dim_tempo (
    sk_tempo      INTEGER PRIMARY KEY,      -- AAAAMMDDHH (chave inteligente: facilita partição)
    data          DATE        NOT NULL,
    ano           SMALLINT    NOT NULL,
    mes           SMALLINT    NOT NULL,
    dia           SMALLINT    NOT NULL,
    hora          SMALLINT    NOT NULL,
    dia_semana    SMALLINT    NOT NULL,     -- 0 = domingo
    fim_de_semana BOOLEAN     NOT NULL
);

CREATE TABLE dim_produto (
    sk_produto    INTEGER PRIMARY KEY,      -- chave substituta
    product_id    INTEGER     NOT NULL,     -- chave natural
    categoria     VARCHAR(40) NOT NULL,
    marca         VARCHAR(40) NOT NULL,
    titulo        VARCHAR(200) NOT NULL,
    preco_lista   DECIMAL(18,2) NOT NULL,   -- preço de catálogo vigente na versão
    valido_de     DATE        NOT NULL,     -- SCD tipo 2: histórico de preço e categoria
    valido_ate    DATE,                     -- NULL = versão atual
    atual         BOOLEAN     NOT NULL,
    UNIQUE (product_id, valido_de)
);

CREATE TABLE dim_usuario (
    sk_usuario    INTEGER PRIMARY KEY,
    user_ref      VARCHAR(64) NOT NULL UNIQUE  -- HMAC do user_id (pseudonimizado, ver fundamentos.md)
);

CREATE TABLE dim_tipo_evento (
    sk_tipo_evento SMALLINT PRIMARY KEY,
    event_type     VARCHAR(20) NOT NULL UNIQUE,  -- view, add_to_cart, purchase
    etapa_funil    SMALLINT    NOT NULL          -- 1, 2, 3
);

-- Grão: um evento de navegação/compra (uma linha de events.jsonl).
CREATE TABLE fato_evento (
    event_id       VARCHAR(32) PRIMARY KEY,      -- dimensão degenerada
    sk_tempo       INTEGER  NOT NULL REFERENCES dim_tempo (sk_tempo),
    sk_produto     INTEGER  NOT NULL REFERENCES dim_produto (sk_produto),
    sk_usuario     INTEGER  NOT NULL REFERENCES dim_usuario (sk_usuario),
    sk_tipo_evento SMALLINT NOT NULL REFERENCES dim_tipo_evento (sk_tipo_evento),
    ts             BIGINT   NOT NULL,
    preco          DECIMAL(18,2) NOT NULL,       -- preço praticado no evento
    qtd_evento     SMALLINT NOT NULL DEFAULT 1,  -- aditiva: COUNT via SUM
    receita        DECIMAL(18,2) NOT NULL        -- = preco se purchase, senão 0 (aditiva)
);

-- Grão: uma review (uma linha de reviews.jsonl).
CREATE TABLE fato_review (
    review_id      VARCHAR(32) PRIMARY KEY,
    sk_produto     INTEGER  NOT NULL REFERENCES dim_produto (sk_produto),
    rating         SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    qtd_tokens     INTEGER  NOT NULL,
    sentimento     VARCHAR(3) NOT NULL CHECK (sentimento IN ('pos', 'neg', 'neu'))
);

-- ---------------------------------------------------------------------------
-- Pergunta de negócio: em cada categoria, quantos eventos de cada etapa do funil
-- houve, qual a taxa de conversão de visualização em compra e quanto cada
-- visualização rendeu em receita? (onde investir em tráfego)
-- ---------------------------------------------------------------------------
-- @consulta
SELECT
    p.categoria,
    SUM(CASE WHEN t.event_type = 'view'        THEN f.qtd_evento ELSE 0 END) AS views,
    SUM(CASE WHEN t.event_type = 'add_to_cart' THEN f.qtd_evento ELSE 0 END) AS carrinhos,
    SUM(CASE WHEN t.event_type = 'purchase'    THEN f.qtd_evento ELSE 0 END) AS compras,
    ROUND(100.0 * SUM(CASE WHEN t.event_type = 'purchase' THEN f.qtd_evento ELSE 0 END)
          / NULLIF(SUM(CASE WHEN t.event_type = 'view' THEN f.qtd_evento ELSE 0 END), 0), 2) AS conversao_pct,
    ROUND(SUM(f.receita), 2) AS receita,
    ROUND(SUM(f.receita) / NULLIF(SUM(CASE WHEN t.event_type = 'view' THEN f.qtd_evento ELSE 0 END), 0), 2) AS receita_por_view
FROM fato_evento f
JOIN dim_produto     p ON p.sk_produto     = f.sk_produto
JOIN dim_tipo_evento t ON t.sk_tipo_evento = f.sk_tipo_evento
JOIN dim_tempo       d ON d.sk_tempo       = f.sk_tempo
WHERE d.ano = 2024
GROUP BY p.categoria
ORDER BY receita DESC, p.categoria;
