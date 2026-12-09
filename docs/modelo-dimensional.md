# Modelo dimensional da MercadoFacil

DDL completo e consulta analítica: [`modelo-dimensional.sql`](modelo-dimensional.sql).
O modelo foi **criado, carregado e consultado de verdade** em DuckDB por
`docs/scripts/testar_modelo_dimensional.py`, sobre a amostra e sobre a escala
(5 milhões de eventos). As validações e os resultados estão em
`docs/dados/{amostra,escala}/modelo_dimensional_*`.

## 1. Processo de negócio e perguntas

Processo modelado: a **jornada de compra no site** (ver, colocar no carrinho,
comprar). O modelo tem de responder sem retrabalho a perguntas como:

- quanto cada categoria fatura por mês, e qual o ticket médio?
- qual a taxa de conversão (compras / visualizações) por categoria, marca,
  mês ou dia da semana?
- em que etapa do funil cada categoria perde o cliente?
- como as notas das reviews se relacionam com as vendas do produto?

## 2. Grão

**Fato principal `fato_evento`: uma linha por evento** (uma linha de
`events.jsonl`, identificada por `event_id`).

Por que o grão mais fino:

- **Todas as perguntas acima saem dele por agregação.** Um grão agregado
  (por exemplo, categoria × dia) já perderia marca, usuário e hora, e
  qualquer pergunta nova exigiria reprocessar a raw.
- **O volume cabe.** Na escala são 5.000.000 de linhas, e o script carrega
  o esquema inteiro e roda a consulta em DuckDB numa máquina de 2 vCPU e
  7 GB de RAM. A 1 TB por base (cenário de `aws-lab/nuvem.md`), o fato ficaria
  em Parquet particionado por mês no S3 e seria consultado pelo Athena.
- **Os três tipos de evento compartilham as mesmas dimensões**, então cabem
  num único fato com a dimensão `dim_tipo_evento`, em vez de três fatos
  (visualização, carrinho, compra) que teriam de ser unidos para montar o
  funil.

Fato secundário **`fato_review`: uma linha por review**. Ele é separado porque
o grão é outro (uma avaliação, não um evento), as medidas são outras (nota,
tokens) e `reviews.jsonl` **não tem data**, logo não se liga a `dim_data`.

## 3. Diagrama

```mermaid
erDiagram
    dim_data        ||--o{ fato_evento : "data_sk"
    dim_produto     ||--o{ fato_evento : "produto_sk"
    dim_usuario     ||--o{ fato_evento : "usuario_sk"
    dim_tipo_evento ||--o{ fato_evento : "tipo_evento_sk"
    dim_produto     ||--o{ fato_review : "produto_sk"
    dim_data        ||--o{ dim_usuario : "primeira_data_sk"

    fato_evento {
        varchar event_id PK "dimensão degenerada"
        int data_sk FK
        int produto_sk FK
        int usuario_sk FK
        smallint tipo_evento_sk FK
        timestamp ts_evento
        smallint hora
        smallint qtd_eventos "aditiva"
        decimal valor_receita "aditiva"
        decimal preco_evento "não aditiva"
        decimal razao_preco "não aditiva"
    }
    fato_review {
        varchar review_id PK "dimensão degenerada"
        int produto_sk FK
        smallint rating "não aditiva"
        varchar sentimento
        smallint qtd_tokens "aditiva"
        smallint qtd_reviews "aditiva"
    }
    dim_data {
        int data_sk PK "AAAAMMDD"
        date data
        smallint ano
        smallint trimestre
        smallint mes
        char ano_mes
        smallint dia_semana
        boolean fim_de_semana
    }
    dim_produto {
        int produto_sk PK "substituta"
        int product_id "natural"
        varchar categoria
        varchar marca
        varchar titulo
        decimal preco_catalogo
        date valido_de
        date valido_ate
        boolean versao_atual
    }
    dim_usuario {
        int usuario_sk PK "substituta"
        char usuario_hash "pseudônimo"
        smallint user_bucket
        int primeira_data_sk FK
    }
    dim_tipo_evento {
        smallint tipo_evento_sk PK
        varchar event_type "natural"
        smallint etapa_funil
        boolean gera_receita
    }
```

Linhas carregadas (validação do script):

| Tabela | Amostra | Escala |
|---|---:|---:|
| `fato_evento` | 60 | 5.000.000 |
| `fato_review` | 15 | 1.250.000 |
| `dim_produto` | 10 | 250.000 |
| `dim_usuario` | 39 | 50 |
| `dim_data` | 1 | 3.473 |
| `dim_tipo_evento` | 3 | 3 |

## 4. Tabelas

| Tabela | Tipo | Origem | Por que existe |
|---|---|---|---|
| `fato_evento` | fato transacional | `events` | medir volume, receita e conversão |
| `fato_review` | fato transacional | `reviews` + saída do estágio `nlp` | medir satisfação por produto/categoria |
| `dim_data` | dimensão conformada | derivada de `ts` | agrupar por mês, trimestre, dia da semana sem funções de data na consulta |
| `dim_produto` | dimensão (SCD tipo 2) | `products` | categoria, marca e preço de catálogo |
| `dim_usuario` | dimensão | `events.user_id` | segmentar clientes sem expor o id |
| `dim_tipo_evento` | dimensão pequena | domínio fixo | ordem no funil e regra "gera receita" num único lugar |

A **hora** fica como coluna no fato (0 a 23), não como dimensão: tem 24
valores e nenhum atributo além do número. `event_id` e `review_id` são
**dimensões degeneradas**: servem para rastrear a linha até a origem, mas não
têm atributos que justifiquem uma tabela.

## 5. Chaves: substitutas e naturais

| Dimensão | Chave natural (origem) | Chave substituta (DW) | Por que a substituta |
|---|---|---|---|
| produto | `product_id` | `produto_sk` (inteiro sequencial) | é **SCD tipo 2**: quando um produto muda de categoria ou preço, ganha uma nova linha (novo `produto_sk`) e as vendas antigas continuam ligadas à categoria da época. A chave natural sozinha não distingue as versões |
| usuário | `user_id` | `usuario_sk` + `usuario_hash` | isola o DW da chave da origem e permite **não guardar o `user_id`**: o hash SHA-256 com segredo externo é um pseudônimo (LGPD, art. 13, § 4º; ver `docs/fundamentos.md`) |
| data | a própria data | `data_sk` = AAAAMMDD | chave "inteligente": estável, ordenável e legível; datas não mudam, então não há risco de reutilização |
| tipo de evento | `event_type` | `tipo_evento_sk` (1, 2, 3) | inteiro pequeno no fato em vez de texto repetido 5 milhões de vezes |

Na carga deste projeto há uma versão por produto (os dados não trazem
histórico de mudanças), com `valido_de` = primeiro dia carregado e
`valido_ate` = 9999-12-31.

## 6. Medidas

| Medida | Tabela | Tipo | Como agregar |
|---|---|---|---|
| `qtd_eventos` (= 1) | `fato_evento` | **aditiva** | `SUM` em qualquer dimensão; filtrada por `dim_tipo_evento` dá views, carrinhos e compras |
| `valor_receita` (`price` se compra, senão 0) | `fato_evento` | **aditiva** | `SUM` em qualquer dimensão. Guardar 0 nos eventos que não são compra evita que alguém some o preço de uma visualização como receita |
| `preco_evento` | `fato_evento` | **não aditiva** | somar preços de eventos diferentes não tem significado; usar `AVG`, `MIN`, `MAX` |
| `razao_preco` (preço do evento / preço de catálogo) | `fato_evento` | **não aditiva** (razão) | média ponderada ou recálculo a partir das somas |
| taxa de conversão, ticket médio | consulta | **não aditivas** (derivadas) | sempre recalcular a partir das somas aditivas (`SUM(compras) / SUM(views)`); nunca somar nem tirar média de taxas já calculadas |
| `rating` | `fato_review` | **não aditiva** | `AVG`; somar notas não tem significado |
| `qtd_tokens`, `qtd_reviews` | `fato_review` | **aditivas** | `SUM` |

## 7. Validação feita

`testar_modelo_dimensional.py` verifica, na amostra e na escala:

- o fato tem **uma linha por evento** (60 e 5.000.000);
- **nenhuma chave estrangeira órfã** (0 nas duas bases);
- a receita por categoria calculada no modelo é **igual, valor a valor**, à
  saída do estágio `sql` (`revenue_by_category.csv`) da mesma base.

As três verificações passaram nas duas bases.

## 8. Consulta analítica

**Pergunta de negócio:** *"Em cada mês, qual categoria converte melhor as
visualizações em compras, quanto ela faturou e qual o ticket médio?"* Ela
ajuda a decidir onde investir em tráfego (categoria que converte bem) e onde
investir em página e preço (categoria com muita visualização e pouca compra).

A consulta (no fim de `modelo-dimensional.sql`) usa as três dimensões e só
medidas aditivas. As taxas são recalculadas a partir das somas, e `RANK()`
ordena as categorias dentro de cada mês.

**Resultado na amostra** (`docs/dados/amostra/modelo_dimensional_consulta.csv`):

| ano_mes | categoria | views | carrinhos | compras | conversão (%) | receita (R$) | ticket (R$) | posição |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2024-01 | moda | 8 | 3 | 2 | 25,00 | 251,16 | 125,58 | 1 |
| 2024-01 | eletronicos | 16 | 4 | 2 | 12,50 | 679,58 | 339,79 | 2 |
| 2024-01 | livros | 16 | 7 | 2 | 12,50 | 885,52 | 442,76 | 2 |

Leitura: na amostra, **moda** é a categoria que mais converte (2 compras em 8
visualizações) e também a que menos fatura, porque o ticket é o menor. É o
tipo de contraste que a receita sozinha (estágio `dw`) não mostra. Com 2
compras por categoria, porém, a diferença não tem valor estatístico.

**Resultado na escala** (`docs/dados/escala/modelo_dimensional_consulta.csv`,
575 linhas = 115 meses × 5 categorias). Primeiro mês:

| ano_mes | categoria | views | carrinhos | compras | conversão (%) | receita (R$) | ticket (R$) | posição |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2024-01 | livros | 5.343 | 2.632 | 895 | 16,75 | 223.501,34 | 249,72 | 1 |
| 2024-01 | moda | 5.425 | 2.685 | 908 | 16,74 | 236.092,21 | 260,01 | 2 |
| 2024-01 | eletronicos | 5.333 | 2.678 | 886 | 16,61 | 228.451,21 | 257,85 | 3 |
| 2024-01 | casa | 5.497 | 2.678 | 897 | 16,32 | 223.565,87 | 249,24 | 4 |
| 2024-01 | esporte | 5.239 | 2.691 | 853 | 16,28 | 218.189,30 | 255,79 | 5 |

Nos 115 meses, a conversão mensal de uma categoria variou entre **14,51% e
20,70%**, e a categoria líder mudou de mês para mês: casa e esporte ficaram
em 1º em 27 meses cada, livros em 22, moda em 21 e eletrônicos em 18. Sem
uma categoria que lidere de forma consistente, a diferença é compatível com
o sorteio uniforme do gerador. Com dados reais, uma categoria que liderasse
na maioria dos meses seria um sinal que vale investigar.

## 9. Limitações e evolução

- `reviews` não tem data: não dá para relacionar a nota com as vendas do
  mesmo período. Com a data da review, `fato_review` ganharia `data_sk`.
- O gerador não liga eventos numa sessão (a view e a compra do mesmo
  usuário não são o mesmo "caminho"). Por isso a conversão aqui é razão de
  volumes, não conversão por cliente. Uma `dim_sessao`, ou um fato de
  snapshot acumulado por sessão, permitiria medir o funil por pessoa.
- Para o painel diário, um **fato agregado** (categoria × dia × tipo de
  evento) evitaria varrer 5 milhões de linhas a cada consulta. A gold
  `funil_por_categoria` da Parte B já é uma versão desse agregado, sem o dia.
