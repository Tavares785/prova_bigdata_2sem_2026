-- Modelo dimensional (esquema estrela) da MercadoFacil
-- Dialeto: SQL ANSI (testado mentalmente para PostgreSQL / Amazon Redshift).
-- Grão da fato principal: 1 linha por evento de interação (view, add_to_cart, purchase).

-- ---------------------------------------------------------------------------
-- Dimensões
-- ---------------------------------------------------------------------------
CREATE TABLE dim_data (
    data_sk          INTEGER      PRIMARY KEY,      -- AAAAMMDD (chave inteligente: facilita partição)
    data             DATE         NOT NULL UNIQUE,
    ano              SMALLINT     NOT NULL,
    trimestre        SMALLINT     NOT NULL,
    mes              SMALLINT     NOT NULL,
    nome_mes         VARCHAR(12)  NOT NULL,
    dia              SMALLINT     NOT NULL,
    dia_semana       SMALLINT     NOT NULL,         -- 1 = domingo
    nome_dia_semana  VARCHAR(12)  NOT NULL,
    fim_de_semana    BOOLEAN      NOT NULL
);

CREATE TABLE dim_hora (
    hora_sk          SMALLINT     PRIMARY KEY,      -- 0..23
    hora             SMALLINT     NOT NULL,
    periodo          VARCHAR(10)  NOT NULL          -- madrugada / manha / tarde / noite
);

CREATE TABLE dim_produto (
    produto_sk       INTEGER      PRIMARY KEY,      -- chave substituta
    product_id       BIGINT       NOT NULL,         -- chave natural (catálogo)
    titulo           VARCHAR(200) NOT NULL,
    categoria        VARCHAR(50)  NOT NULL,
    marca            VARCHAR(50)  NOT NULL,
    preco_catalogo   DECIMAL(12,2) NOT NULL,
    faixa_preco      VARCHAR(20)  NOT NULL,         -- ate_100 / 100_300 / acima_300
    -- SCD tipo 2: preço e categoria mudam com o tempo e a análise histórica
    -- precisa da versão vigente na data do evento.
    valido_de        DATE         NOT NULL,
    valido_ate       DATE         NOT NULL DEFAULT DATE '9999-12-31',
    versao_atual     BOOLEAN      NOT NULL DEFAULT TRUE
);
CREATE INDEX ix_dim_produto_natural ON dim_produto (product_id, valido_de);

CREATE TABLE dim_usuario (
    usuario_sk       INTEGER      PRIMARY KEY,
    user_hash        CHAR(64)     NOT NULL UNIQUE,  -- HMAC do user_id (pseudonimização, LGPD)
    user_bucket      SMALLINT     NOT NULL,         -- user_id % 10 (segmento usado no ML)
    primeira_compra  DATE                           -- atualizado pelo ETL (SCD tipo 1)
);

CREATE TABLE dim_tipo_evento (
    tipo_evento_sk   SMALLINT     PRIMARY KEY,
    tipo_evento      VARCHAR(20)  NOT NULL UNIQUE,  -- view / add_to_cart / purchase
    etapa_funil      SMALLINT     NOT NULL          -- 1, 2, 3 (ordem no funil)
);

-- ---------------------------------------------------------------------------
-- Fatos
-- ---------------------------------------------------------------------------
-- Fato transacional: 1 linha por evento.
CREATE TABLE fato_evento (
    event_id         VARCHAR(32)  PRIMARY KEY,      -- dimensão degenerada (rastreabilidade até a silver)
    data_sk          INTEGER      NOT NULL REFERENCES dim_data (data_sk),
    hora_sk          SMALLINT     NOT NULL REFERENCES dim_hora (hora_sk),
    produto_sk       INTEGER      NOT NULL REFERENCES dim_produto (produto_sk),
    usuario_sk       INTEGER      NOT NULL REFERENCES dim_usuario (usuario_sk),
    tipo_evento_sk   SMALLINT     NOT NULL REFERENCES dim_tipo_evento (tipo_evento_sk),
    ts_epoch         BIGINT       NOT NULL,
    -- medidas
    preco_evento     DECIMAL(12,2) NOT NULL,        -- semiaditiva por natureza: só some em compras
    valor_receita    DECIMAL(12,2) NOT NULL,        -- = preco_evento se purchase, senão 0 (aditiva)
    qtd_evento       SMALLINT     NOT NULL DEFAULT 1, -- aditiva (contagens do funil)
    qtd_compra       SMALLINT     NOT NULL,          -- 1 se purchase, senão 0 (aditiva)
    razao_preco      DECIMAL(8,4) NOT NULL           -- preco_evento / preco_catalogo (não aditiva)
);
CREATE INDEX ix_fato_evento_data ON fato_evento (data_sk);
CREATE INDEX ix_fato_evento_produto ON fato_evento (produto_sk);

-- Fato de reviews: 1 linha por review (grão diferente, por isso fato separada).
CREATE TABLE fato_review (
    review_id        VARCHAR(32)  PRIMARY KEY,
    produto_sk       INTEGER      NOT NULL REFERENCES dim_produto (produto_sk),
    rating           SMALLINT     NOT NULL CHECK (rating BETWEEN 1 AND 5),
    qtd_tokens       SMALLINT     NOT NULL,
    sentimento       VARCHAR(3)   NOT NULL CHECK (sentimento IN ('pos', 'neu', 'neg')),
    qtd_review       SMALLINT     NOT NULL DEFAULT 1
);

-- Agregado (fato periódica): receita e funil por dia e produto. Alimenta dashboards
-- sem varrer a fato transacional; equivale às tabelas gold do data lake.
CREATE TABLE fato_funil_diario (
    data_sk          INTEGER      NOT NULL REFERENCES dim_data (data_sk),
    produto_sk       INTEGER      NOT NULL REFERENCES dim_produto (produto_sk),
    qtd_view         INTEGER      NOT NULL,
    qtd_carrinho     INTEGER      NOT NULL,
    qtd_compra       INTEGER      NOT NULL,
    valor_receita    DECIMAL(14,2) NOT NULL,
    PRIMARY KEY (data_sk, produto_sk)
);

-- ---------------------------------------------------------------------------
-- Consulta analítica
-- Pergunta de negócio: "Em cada categoria, que fração dos itens colocados no
-- carrinho vira compra, por trimestre, e quanto de receita deixamos de capturar
-- (carrinhos não convertidos × ticket médio da categoria)?"
-- Uso: priorizar em que categoria investir em recuperação de carrinho abandonado.
-- ---------------------------------------------------------------------------
WITH base AS (
    SELECT d.ano,
           d.trimestre,
           p.categoria,
           SUM(CASE WHEN t.tipo_evento = 'add_to_cart' THEN f.qtd_evento ELSE 0 END) AS carrinhos,
           SUM(f.qtd_compra)                                                       AS compras,
           SUM(f.valor_receita)                                                    AS receita
    FROM   fato_evento f
    JOIN   dim_data        d ON d.data_sk        = f.data_sk
    JOIN   dim_produto     p ON p.produto_sk     = f.produto_sk
    JOIN   dim_tipo_evento t ON t.tipo_evento_sk = f.tipo_evento_sk
    GROUP  BY d.ano, d.trimestre, p.categoria
)
SELECT ano,
       trimestre,
       categoria,
       carrinhos,
       compras,
       ROUND(100.0 * compras / NULLIF(carrinhos, 0), 2)                         AS pct_carrinho_vira_compra,
       ROUND(receita / NULLIF(compras, 0), 2)                                   AS ticket_medio,
       ROUND((carrinhos - compras) * receita / NULLIF(compras, 0), 2)           AS receita_potencial_nao_capturada,
       RANK() OVER (PARTITION BY ano, trimestre
                    ORDER BY (carrinhos - compras) * receita / NULLIF(compras, 0) DESC) AS prioridade
FROM   base
ORDER  BY ano, trimestre, prioridade;
