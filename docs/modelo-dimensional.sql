-- =============================================================================
-- Modelo dimensional da MercadoFacil (esquema estrela)
-- Explicação: docs/modelo-dimensional.md
-- Testado em DuckDB por docs/scripts/testar_modelo_dimensional.py, que cria as
-- tabelas, carrega a amostra e a escala e roda a consulta do fim do arquivo.
-- SQL padrão (tipos ANSI); roda também em PostgreSQL. No Athena/Hive viraria
-- CREATE EXTERNAL TABLE sobre Parquet, sem PRIMARY KEY/FOREIGN KEY declaradas.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Dimensão de datas (grão: 1 dia). Chave substituta "inteligente" AAAAMMDD:
-- estável, legível e ordenável; os atributos evitam funções de data na consulta.
-- -----------------------------------------------------------------------------
CREATE TABLE dim_data (
    data_sk         INTEGER      PRIMARY KEY,   -- AAAAMMDD, ex.: 20240101
    data            DATE         NOT NULL UNIQUE,
    ano             SMALLINT     NOT NULL,
    trimestre       SMALLINT     NOT NULL,      -- 1 a 4
    mes             SMALLINT     NOT NULL,      -- 1 a 12
    ano_mes         CHAR(7)      NOT NULL,      -- '2024-01'
    dia             SMALLINT     NOT NULL,
    dia_semana      SMALLINT     NOT NULL,      -- 1 = segunda ... 7 = domingo (ISO)
    nome_dia_semana VARCHAR(10)  NOT NULL,
    fim_de_semana   BOOLEAN      NOT NULL
);

-- -----------------------------------------------------------------------------
-- Dimensão de produto (SCD tipo 2: categoria, marca e preço de catálogo mudam
-- com o tempo e a receita passada deve ficar na categoria da época).
-- product_id é a chave NATURAL (vem da origem); produto_sk é a SUBSTITUTA.
-- -----------------------------------------------------------------------------
CREATE TABLE dim_produto (
    produto_sk       INTEGER       PRIMARY KEY,
    product_id       INTEGER       NOT NULL,     -- chave natural
    categoria        VARCHAR(40)   NOT NULL,
    marca            VARCHAR(40)   NOT NULL,
    titulo           VARCHAR(200)  NOT NULL,
    preco_catalogo   DECIMAL(12,2) NOT NULL,
    valido_de        DATE          NOT NULL,
    valido_ate       DATE          NOT NULL,     -- '9999-12-31' na versão atual
    versao_atual     BOOLEAN       NOT NULL
);
CREATE INDEX ix_dim_produto_natural ON dim_produto (product_id, versao_atual);

-- -----------------------------------------------------------------------------
-- Dimensão de usuário. Não guarda o user_id em claro: usuario_hash é um
-- pseudônimo (SHA-256 do id + segredo guardado fora do DW), conforme a seção
-- de privacidade de docs/fundamentos.md. Sem nome, e-mail ou endereço
-- (minimização, LGPD art. 6º, III).
-- -----------------------------------------------------------------------------
CREATE TABLE dim_usuario (
    usuario_sk       INTEGER      PRIMARY KEY,
    usuario_hash     CHAR(64)     NOT NULL UNIQUE,   -- pseudônimo da chave natural
    user_bucket      SMALLINT     NOT NULL,          -- user_id % 10 (mesma regra das features)
    primeira_data_sk INTEGER      NOT NULL REFERENCES dim_data (data_sk)
);

-- -----------------------------------------------------------------------------
-- Dimensão de tipo de evento (3 linhas). Guarda a ordem no funil e se o evento
-- gera receita, para que nenhuma consulta precise repetir "= 'purchase'".
-- -----------------------------------------------------------------------------
CREATE TABLE dim_tipo_evento (
    tipo_evento_sk   SMALLINT     PRIMARY KEY,
    event_type       VARCHAR(20)  NOT NULL UNIQUE,   -- chave natural
    etapa_funil      SMALLINT     NOT NULL,          -- 1 view, 2 add_to_cart, 3 purchase
    descricao        VARCHAR(40)  NOT NULL,
    gera_receita     BOOLEAN      NOT NULL
);

-- -----------------------------------------------------------------------------
-- FATO PRINCIPAL. Grão: UM EVENTO de navegação/compra (uma linha de
-- events.jsonl), o nível mais fino disponível.
-- event_id fica como dimensão degenerada (não tem atributos próprios).
-- -----------------------------------------------------------------------------
CREATE TABLE fato_evento (
    event_id         VARCHAR(20)   PRIMARY KEY,                       -- dimensão degenerada
    data_sk          INTEGER       NOT NULL REFERENCES dim_data (data_sk),
    produto_sk       INTEGER       NOT NULL REFERENCES dim_produto (produto_sk),
    usuario_sk       INTEGER       NOT NULL REFERENCES dim_usuario (usuario_sk),
    tipo_evento_sk   SMALLINT      NOT NULL REFERENCES dim_tipo_evento (tipo_evento_sk),
    ts_evento        TIMESTAMP     NOT NULL,                          -- instante exato (UTC)
    hora             SMALLINT      NOT NULL,                          -- 0 a 23, filtro barato
    qtd_eventos      SMALLINT      NOT NULL DEFAULT 1,                -- aditiva
    valor_receita    DECIMAL(12,2) NOT NULL,                          -- aditiva: price se purchase, senão 0
    preco_evento     DECIMAL(12,2) NOT NULL,                          -- não aditiva entre eventos (média)
    razao_preco      DECIMAL(8,4)  NOT NULL                           -- não aditiva: preco_evento / preco_catalogo
);

-- -----------------------------------------------------------------------------
-- FATO SECUNDÁRIO. Grão: UMA REVIEW. reviews.jsonl não tem data, por isso
-- não há data_sk (limitação registrada no .md).
-- -----------------------------------------------------------------------------
CREATE TABLE fato_review (
    review_id        VARCHAR(20)   PRIMARY KEY,                       -- dimensão degenerada
    produto_sk       INTEGER       NOT NULL REFERENCES dim_produto (produto_sk),
    rating           SMALLINT      NOT NULL CHECK (rating BETWEEN 1 AND 5),  -- não aditiva (média)
    sentimento       VARCHAR(3)    NOT NULL CHECK (sentimento IN ('pos', 'neu', 'neg')),
    qtd_tokens       SMALLINT      NOT NULL,                          -- aditiva
    qtd_reviews      SMALLINT      NOT NULL DEFAULT 1                 -- aditiva
);

-- =============================================================================
-- CONSULTA ANALÍTICA
-- Pergunta de negócio: "Em cada mês, qual categoria converte melhor as
-- visualizações em compras, quanto ela faturou e qual o ticket médio?"
-- (taxa de conversão = compras / visualizações; ticket = receita / compras)
-- =============================================================================
-- consulta
SELECT
    d.ano_mes,
    p.categoria,
    SUM(CASE WHEN t.etapa_funil = 1 THEN f.qtd_eventos ELSE 0 END)            AS visualizacoes,
    SUM(CASE WHEN t.etapa_funil = 2 THEN f.qtd_eventos ELSE 0 END)            AS carrinhos,
    SUM(CASE WHEN t.gera_receita   THEN f.qtd_eventos ELSE 0 END)             AS compras,
    ROUND(100.0 * SUM(CASE WHEN t.gera_receita THEN f.qtd_eventos ELSE 0 END)
          / NULLIF(SUM(CASE WHEN t.etapa_funil = 1 THEN f.qtd_eventos ELSE 0 END), 0), 2)
                                                                             AS taxa_conversao_pct,
    SUM(f.valor_receita)                                                      AS receita,
    ROUND(SUM(f.valor_receita)
          / NULLIF(SUM(CASE WHEN t.gera_receita THEN f.qtd_eventos ELSE 0 END), 0), 2)
                                                                             AS ticket_medio,
    RANK() OVER (PARTITION BY d.ano_mes ORDER BY
          SUM(CASE WHEN t.gera_receita THEN f.qtd_eventos ELSE 0 END) * 1.0
          / NULLIF(SUM(CASE WHEN t.etapa_funil = 1 THEN f.qtd_eventos ELSE 0 END), 0) DESC)
                                                                             AS posicao_no_mes
FROM fato_evento       f
JOIN dim_data          d ON d.data_sk        = f.data_sk
JOIN dim_produto       p ON p.produto_sk     = f.produto_sk
JOIN dim_tipo_evento   t ON t.tipo_evento_sk = f.tipo_evento_sk
GROUP BY d.ano_mes, p.categoria
ORDER BY d.ano_mes, posicao_no_mes, p.categoria;
