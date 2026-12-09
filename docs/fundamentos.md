# Fundamentos de Big Data na MercadoFacil

Todos os números deste documento foram calculados por código sobre os dados
reais e estão em [`docs/dados/numeros.json`](dados/numeros.json). Para
recalcular tudo do zero, use `bash docs/scripts/gerar_tudo.sh` (os detalhes
estão em [`docs/dados/README.md`](dados/README.md)).

- **Amostra**: `data/amostra/` (seed 42, 60 eventos), a base usada na correção.
- **Escala**: `python gerar_dados.py --modo escala --seed 42`, volume padrão
  de **5.000.000 de eventos**, gerado em `aws-lab/data/escala/` (pasta não
  versionada). Medido de fato, sem extrapolação.

## 1. Por que este é um problema de Big Data

Os "5 V" não pesam igual neste caso. Escolhi os que os dados permitem medir
e digo onde a característica é fraca, em vez de supor que todas valem.

| V | Peso no caso | Métrica escolhida | Por que essa métrica |
|---|---|---|---|
| Volume | **alto** | bytes e linhas por arquivo, bytes por evento | é o que decide onde o dado cabe (memória, disco, cluster) e quanto custa guardar |
| Variedade | **alto** | nº de formatos e grau de estrutura | cada formato pede leitor, schema e validação diferentes |
| Veracidade | **médio** | registros rejeitados por regra na silver | mostra se dá para confiar na receita sem tratar os dados |
| Valor | **médio** | receita e funil que os dados respondem | justifica o custo de guardar e processar |
| Velocidade | **baixo nos dados, alto no cenário** | taxa de eventos derivada de `ts` | é a única fonte de tempo dos eventos |

### 1.1 Volume

| Arquivo | Formato | Amostra: linhas | Amostra: bytes | Escala: linhas | Escala: bytes | Bytes/linha (escala) |
|---|---|---:|---:|---:|---:|---:|
| `events.jsonl` | JSON Lines | 60 | 7.730 | 5.000.000 | 653.947.457 | 130,8 |
| `events.parquet` | Parquet (Snappy) | 60 | 5.798 | 5.000.000 | 88.883.519 | 17,8 |
| `features.parquet` | Parquet (Snappy) | 60 | 6.009 | 5.000.000 | 48.040.028 | 9,6 |
| `products.json` | array JSON | 10 | 1.416 | 250.000 | 35.255.819 | 141,0 |
| `products.parquet` | Parquet (Snappy) | 10 | 4.068 | 250.000 | 2.458.079 | 9,8 |
| `reviews.jsonl` | JSON Lines (texto livre) | 15 | 1.772 | 1.250.000 | 150.439.717 | 120,4 |
| `titles.txt` | texto puro | 10 | 215 | 250.000 | 5.231.908 | 20,9 |
| **Total** | | | **27.008** | | **984.256.527** | |

Leitura:

- A escala tem **0,98 GB** (938,7 MiB), cerca de 36 mil vezes a amostra. O
  `events.jsonl` sozinho tem 653.947.457 bytes (623,65 MiB) e é 84.599 vezes
  maior que o da amostra, para 83.333 vezes mais linhas. O tamanho por evento
  quase não muda (128,8 B na amostra, 130,8 B na escala), então dá para
  extrapolar com segurança a partir do tamanho medido por evento.
- A 130,8 B por evento, **1 TiB** de `events.jsonl` (o cenário de custo de
  `aws-lab/nuvem.md`) corresponde a **8.406.727.604 eventos**.
- O formato pesa tanto quanto o volume: o mesmo conteúdo de eventos ocupa
  **7,36 vezes** mais em JSON Lines do que em Parquet. O Parquet fica com
  13,59% do tamanho do JSON.
- O que **não** é grande: só 50 usuários distintos (faixa fixa do gerador,
  `user_id` 1000 a 1049) e 5 categorias. As agregações por usuário e por
  categoria cabem na memória de qualquer máquina. O volume está nos
  **eventos e reviews**, e é ali que o processamento precisa ser distribuído.

Tempo para gerar a escala nesta máquina (2 vCPU, 7 GB de RAM): **64,4 s**. O
gerador monta tudo em memória antes de gravar, por isso precisa de alguns GB
de RAM. Em volumes maiores, a própria geração teria de ser particionada.

### 1.2 Variedade

São **4 formatos** para 3 entidades, com graus diferentes de estrutura:

- **estruturado**: Parquet, com schema e tipos embutidos no arquivo
  (`events`, `products`, `features`);
- **semiestruturado**: JSON Lines (um objeto por linha, ideal para leitura
  em paralelo) e array JSON (`products.json`, que precisa ser lido inteiro
  ou com leitor multilinha);
- **não estruturado**: o texto livre de `reviews.jsonl` e `titles.txt`.

Consequências práticas que aparecem no código: o array JSON não pode ser
dividido entre leitores como o JSON Lines (o job da silver lê com
`multiLine`). O texto livre exige um estágio de NLP com regras próprias. O
mesmo `events` existe em dois formatos, e por isso a raw tem uma pasta por
formato (`raw/<base>/<formato>/`, ver `aws-lab/nuvem.md`).

### 1.3 Veracidade

Nos dados do gerador, o job ETL local rodado sobre a escala aceitou
**100%** dos registros (5.000.000 de eventos, 250.000 produtos e 1.250.000
reviews, sem nenhum rejeitado). Isso não prova que o problema não existe:
prova que o gerador é limpo. Para provar que o pipeline está pronto para
dados reais, o conjunto `aws-lab/job/fixtures/sujos/` (25 eventos, 10
reviews e um array de produtos, escritos à mão) tem um caso por regra. Os
testes de `aws-lab/tests/test_etl.py` (20 testes, todos passando) confirmam
que, dos 25 eventos, só **9 são aceitos**. Os outros 16 vão para a
quarentena com motivo: 5 por preço inválido, 2 por campo nulo, 2 por
`event_type` fora do domínio, 2 por produto inexistente, 2 duplicados, 1 com
JSON malformado, 1 com tipo inválido e 1 com `ts` negativo. As regras estão
em `aws-lab/REGRAS_SILVER.md`.

### 1.4 Valor

Os mesmos eventos respondem a perguntas de negócio. Valores medidos na escala:

- receita total de **R$ 127.579.287,65** em 500.338 compras, com ticket
  médio de **R$ 254,99**;
- funil: 3.002.011 visualizações → 1.497.651 adições ao carrinho → 500.338
  compras. As compras são **10,01%** dos eventos e equivalem a 16,7% das
  visualizações;
- receita por categoria entre R$ 25.076.682,32 (esporte) e
  R$ 25.766.547,13 (casa), detalhada em `docs/analise.md`.

O gerador sorteia de forma uniforme, então as categorias saem parecidas e o
"valor" aqui é mais a capacidade de responder do que uma descoberta. Com
dados reais, essas mesmas tabelas mostrariam diferenças entre categorias.

### 1.5 Velocidade

O campo `ts` é uma sequência determinística: um evento a cada **60 s**
(intervalo mediano medido: 60,0 s), ou seja, **1,0 evento por minuto** e
**1.440 eventos por dia**. Os 5 milhões de eventos cobrem 3.472,22 dias
(9,51 anos), de 2024-01-01 a 2033-07-04. Pela taxa nominal, **a velocidade
destes dados é baixa**, e não seria honesto chamar isso de fluxo de alta
velocidade.

A velocidade entra como requisito do cenário, não como medida do dado. Se o
mesmo volume chegasse em 1 dia, como num marketplace real em dia de
promoção, seriam 5.000.000 / 86.400 s = **57,87 eventos por segundo**. Por
isso o estágio `stream` consome os eventos como fluxo (Structured
Streaming com estado), e o desenho permite trocar a fonte de arquivos por
um tópico Kafka sem mudar a agregação (`docs/DECISOES.md`, seção stream).

## 2. Estratégia de escalabilidade

**Escolha: escalar horizontalmente (scale-out) o processamento dos eventos e
reviews, e manter vertical (uma máquina) o que é pequeno por natureza.**

| Parte | Tamanho medido | Estratégia | Onde está no projeto |
|---|---|---|---|
| eventos e reviews (raw → silver → gold) | 0,98 GB hoje; 1 TB por base no cenário de custo | **horizontal**: Spark distribuído (Glue com N workers), dados particionados | `aws-lab/job/etl_mercadofacil.py` |
| armazenamento | idem | **horizontal e elástico**: S3, Parquet particionado por `ano`/`mes` (115 partições de mês na escala) | camadas silver/gold |
| catálogo, contagens e agregados (≤ 5 categorias, 50 usuários) | KB | **vertical**: Python puro, sem cluster | estágios `nosql`, `dw`, `viz` |
| treino do modelo | 5 M linhas × 3 features: 39,3 s em 1 máquina | vertical hoje; MLlib se não couber na memória | estágio `ml` |
| consulta da API | 4 arquivos de poucos KB | vertical, com threads | estágio `api` |

**Por que horizontal para os eventos.** O volume cresce com o número de
eventos, e o custo de uma máquina maior cresce mais rápido do que o de
várias máquinas comuns. Também há um teto: a 1 TiB de JSON Lines são
8.406.727.604 eventos, e o próprio gerador, que monta tudo em memória, já
pede alguns GB para 5 milhões. Com Spark, o mesmo código roda localmente com
`local[*]` (o job ETL processou os 5 milhões de eventos em **78,5 s** nesta
máquina de 2 vCPU) e no Glue com mais workers, sem mudança de lógica. Em
`aws-lab/nuvem.md` a conta para 1 TB mostra o efeito: o custo em DPU-hora
quase não muda com o número de workers, mas o tempo de relógio cai de
≈ 29 h (2 workers) para ≈ 1 h a 1,5 h (40 a 60 workers).

**Trade-offs aceitos:**

- **Custo fixo de coordenação.** Com dados pequenos, o cluster é pior: na
  amostra, os estágios Spark levam de 5,5 a 9,8 s, quase tudo partida da
  JVM, contra 0,1 s ou menos dos estágios em Python puro. Por isso `dw`,
  `viz` e `nosql` não usam Spark.
- **Shuffle.** Junções e deduplicações movem dados pela rede. A deduplicação
  por `event_id` (janela sobre a base toda) é o passo mais caro do job.
- **Consistência e complexidade.** Mais peças (S3, Glue, catálogo, Athena) e
  arquivos pequenos: com 5 milhões de eventos, a silver de eventos do job
  local tem 137.847.214 bytes em 115 partições de mês, cerca de 1,2 MB por
  partição, bem abaixo do tamanho bom para o S3/Athena.
- **Vertical onde basta.** Escalar verticalmente a API e os estágios
  pequenos é mais simples e barato, mas cria um ponto único de falha. Em
  produção, a API teria réplicas atrás de um balanceador
  (`docs/DECISOES.md`, seção api).

## 3. Riscos éticos e de privacidade

**Norma de referência: Lei Geral de Proteção de Dados (LGPD, Lei nº
13.709/2018).** O tratamento é feito por pessoa jurídica de direito privado,
com dados de clientes no Brasil e fim econômico, então a lei se aplica
(art. 3º).

### 3.1 Quais dados exigem cuidado

| Dado | Por que é sensível aqui | Dispositivo da LGPD |
|---|---|---|
| `user_id` | identifica um cliente na base de cadastro. Sozinho é um número, mas com a tabela de clientes vira pessoa identificável | art. 5º, I (dado pessoal: pessoa "identificada ou identificável") |
| histórico de eventos (`user_id` + `product_id` + `ts` + `price`) | forma um **perfil de consumo**: o que a pessoa vê, quando, quanto paga. Em escala, são em média 100 mil eventos por usuário (5.000.000 / 50) | art. 12, § 2º (dados usados para perfil comportamental de pessoa identificada podem ser dados pessoais); art. 20 (decisões automatizadas sobre perfis de consumo) |
| texto das reviews | texto livre pode trazer nome, telefone, endereço ou **dado sensível** (saúde: "comprei por causa da minha doença") | art. 5º, II (dado sensível) e art. 11 (hipóteses mais restritas) |
| `features.parquet` e o modelo | o modelo prevê compra; usado para decidir preço ou oferta por pessoa, vira decisão automatizada | art. 20 (direito de revisão) |
| receita por usuário (`revenue_by_user.csv`) | expõe quanto cada cliente gasta | art. 6º, III (necessidade) |

Nos dados do gerador as reviews são frases fixas (9 textos distintos na
escala), então não há dado pessoal no texto. O risco vale para dados reais.

### 3.2 Bases legais e princípios

- **Bases legais (art. 7º):** execução de contrato (inciso V) para processar
  a compra; legítimo interesse (inciso IX) para métricas de funil e
  recomendação. O legítimo interesse exige transparência (art. 10, § 2º) e
  pode exigir relatório de impacto (art. 10, § 3º e art. 38).
- **Princípios (art. 6º):** finalidade (I) e adequação (II), ou seja, dado
  coletado para a venda não vira outro produto sem informar o titular;
  necessidade (III), só os campos que cada análise usa; segurança (VII).

### 3.3 Medidas adotadas ou propostas

| Medida | Como no projeto | Base |
|---|---|---|
| **Pseudonimização** do usuário no DW | `dim_usuario` guarda `usuario_hash` = SHA-256(`user_id` + segredo guardado fora do DW), não o `user_id` (`docs/modelo-dimensional.sql`). Reidentificar exige o segredo, mantido separado | art. 13, § 4º (definição de pseudonimização) |
| **Minimização** | a gold e a API só têm agregados por categoria (nenhuma linha por pessoa); as features usam `user_bucket` (`user_id % 10`), não o id; o DW não tem nome, e-mail nem endereço | art. 6º, III |
| **Anonimização para análise** | relatórios externos só com agregados; com 50 usuários, publicar receita por usuário permitiria reidentificar, então isso fica restrito | art. 5º, XI e art. 12 |
| **Controle de acesso** | menor privilégio no IAM (`aws-lab/nuvem.md`, seção 4): raw imutável e de acesso restrito; quem consulta no Athena lê só gold/silver; bucket privado com Block Public Access e criptografia SSE-S3 | art. 46 (medidas de segurança) |
| **Retenção** | raw com lifecycle (Standard-IA em 30 dias, Glacier em 90, como proposto em `aws-lab/nuvem.md`) e prazo de eliminação definido pela finalidade; ao fim, eliminar ou manter só agregados anonimizados | arts. 15 e 16 |
| **Texto livre** | antes da silver, mascarar padrões de e-mail, telefone e CPF nas reviews; a quarentena guarda o registro original, então também precisa de prazo curto e acesso restrito | arts. 6º, III e 11 |
| **Direitos do titular** | a chave natural (`user_id`) precisa permitir localizar e apagar os eventos de uma pessoa em raw e silver (particionar ou indexar por usuário ajuda) | art. 18 (acesso, correção, eliminação) |
| **Modelo de ML** | não usar a previsão para preço individual sem revisão; documentar as features (nenhuma é dado sensível) | art. 20 |
| **Registro e incidentes** | logs do Glue no CloudWatch registram as operações; plano de comunicação de incidente | arts. 37 e 48 |

**Risco ético além da lei:** o léxico de sentimento erra em negações e
ironia (`docs/analise.md`). Usar o sentimento para ranquear ou punir
vendedores sem revisão humana trataria de forma injusta quem recebe
avaliações escritas fora do vocabulário do léxico.

## 4. HDFS: blocos e espaço do `events.jsonl` em escala

**Tamanho medido** (`os.stat` no arquivo gerado com o volume padrão):
`events.jsonl` = **653.947.457 bytes** (623,65 MiB).

Parâmetros: bloco de **128 MiB** = 128 × 1024 × 1024 = 134.217.728 bytes;
fator de replicação **3**.

**Conta, passo a passo:**

1. Razão arquivo/bloco: 653.947.457 / 134.217.728 = **4,8723**.
2. Blocos lógicos: ⌈4,8723⌉ = **5 blocos**, sendo 4 cheios de
   134.217.728 bytes (536.870.912 bytes) e o último com
   653.947.457 − 536.870.912 = **117.076.545 bytes** (111,65 MiB).
3. Réplicas de bloco no cluster: 5 × 3 = **15 réplicas**, distribuídas
   entre os DataNodes.
4. Espaço bruto: 653.947.457 × 3 = **1.961.842.371 bytes**
   (1.870,96 MiB ≈ **1,83 GiB**).

O espaço bruto é **3 × o tamanho real** do arquivo, e não 3 × 5 × 128 MiB
(que daria 1,875 GiB): no HDFS, o último bloco ocupa só o tamanho dos dados
que contém. O bloco de 128 MiB é um limite máximo, não uma reserva.

Para comparar com o cenário de custo: 1 TiB de `events.jsonl` daria
2⁴⁰ / 2²⁷ = **8.192 blocos**, 24.576 réplicas e **3 TiB** brutos.

**O que cada parâmetro garante:**

- **Tamanho de bloco (128 MiB).** Define a **unidade de paralelismo e de
  distribuição**. Cada bloco vira, por padrão, um *split* do MapReduce ou
  uma partição do Spark, então o `events.jsonl` em escala seria lido por até
  5 tarefas em paralelo, em máquinas diferentes. Blocos grandes também
  mantêm pequena a metadata no NameNode (5 entradas para 624 MiB) e fazem
  a leitura ser sequencial e longa em vez de muitas buscas no disco. O preço
  é que arquivos pequenos (como os 7.730 bytes da amostra) ocupam um bloco
  cada no NameNode e não ganham paralelismo.
- **Fator de replicação (3).** Garante **tolerância a falhas e
  disponibilidade**: cada bloco existe em 3 DataNodes. Na política padrão,
  uma cópia fica no nó local e duas em outro rack, então o arquivo sobrevive
  à perda de 2 nós ou de um rack inteiro, e o NameNode recria as cópias
  perdidas. A replicação também dá **localidade de dados**: o escalonador
  tem 3 opções de nó para rodar a tarefa onde o bloco já está. O custo é
  pagar 3 vezes o armazenamento (1,83 GiB para 0,61 GiB de dados) e 3 vezes
  a escrita na rede.
