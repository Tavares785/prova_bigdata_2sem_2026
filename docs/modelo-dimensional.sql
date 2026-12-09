CREATE TABLE dim_produto (
    produto_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL UNIQUE,
    categoria VARCHAR(100) NOT NULL,
    marca VARCHAR(100),
    titulo VARCHAR(500)
);

CREATE TABLE dim_usuario (
    usuario_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL UNIQUE
);

CREATE TABLE dim_data (
    data_key INTEGER PRIMARY KEY,
    data_completa DATE NOT NULL UNIQUE,
    dia INTEGER NOT NULL,
    mes INTEGER NOT NULL,
    trimestre INTEGER NOT NULL,
    ano INTEGER NOT NULL
);

CREATE TABLE dim_tipo_evento (
    tipo_evento_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nome_evento VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE fato_evento (
    event_id VARCHAR(100) PRIMARY KEY,
    produto_key BIGINT NOT NULL REFERENCES dim_produto (produto_key),
    usuario_key BIGINT NOT NULL REFERENCES dim_usuario (usuario_key),
    data_key INTEGER NOT NULL REFERENCES dim_data (data_key),
    tipo_evento_key BIGINT NOT NULL REFERENCES dim_tipo_evento (tipo_evento_key),
    instante_evento TIMESTAMP NOT NULL,
    valor NUMERIC(12, 2) NOT NULL,
    quantidade_eventos INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX idx_fato_evento_data ON fato_evento (data_key);
CREATE INDEX idx_fato_evento_produto ON fato_evento (produto_key);
CREATE INDEX idx_fato_evento_tipo ON fato_evento (tipo_evento_key);
