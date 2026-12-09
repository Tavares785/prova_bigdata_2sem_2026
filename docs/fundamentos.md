# Fundamentos de Big Data

## Características do problema MercadoFacil

**Volume.** A amostra tem 60 eventos em 7.730 bytes de JSONL, 10 produtos,
15 reviews e 60 linhas de features. O dataset escala gerado com seed 42 contém
5.000.000 eventos, 250.000 produtos, 1.250.000 reviews e 5.000.000 linhas de
features. O `events.jsonl` mediu 653.947.457 bytes (623,7 MiB), ou 130,79 bytes
por evento, antes de compressão. Esse tamanho é medido nesta geração, não
extrapolado da amostra.

**Variedade.** O mesmo domínio chega como JSONL (`events`, `reviews`), array
JSON (`products`), Parquet (`events`, `products`, `features`) e texto (`titles`).
Os arquivos combinam registros tabulares, semiestruturados e texto livre.
Parquet reduz leituras desnecessárias em análises colunares, enquanto JSONL
permite ingestão incremental por linha.

**Velocidade.** `ts` é uma sequência determinística com intervalo fixo de 60
segundos. Cinco milhões de eventos representariam cerca de 9,5 anos nessa
cadência. Portanto, a amostra **não comprova alta velocidade de chegada**:
streaming é um requisito de processamento e uma capacidade futura, não uma
medição de tráfego em tempo real. O estágio `stream` consome o arquivo por
micro-lotes.

**Veracidade.** Na amostra, existem 39 usuários distintos entre 60 eventos,
seis compras e preços de evento entre R$ 23,84 e R$ 520,12. Essas métricas
ajudam a detectar campos nulos, duplicatas, tipos inválidos, preços não
positivos e eventos fora do domínio antes de gerar tabelas analíticas.

**Valor.** A receita de compra é calculada a partir de `purchase`, valor e
categoria do produto. Reviews também permitem comparar sentimento lexical com
rating, mas a amostra tem somente 15 registros e não sustenta uma conclusão
estatística sobre clientes reais.

## Estratégia de escalabilidade

O pipeline usa processamento distribuído apenas nos pontos que o demonstram:
RDD para mapa/redução, Structured Streaming para arquivos de eventos e Spark
SQL para a junção Parquet. Em escala AWS, Glue processa os mesmos conjuntos em
Parquet e grava dados rejeitados separadamente. A API e as transformações
pequenas permanecem locais.

O trade-off é custo e complexidade de inicialização: Spark é excessivo para 60
eventos, mas evita uma mudança de paradigma quando o volume cresce. A
configuração inicial de dois workers G.1X deve ser revisada com benchmark
representativo; não se presume que seja suficiente para múltiplos terabytes.
Partições temporais em compras permitem reduzir o volume lido por consultas
Athena, ao custo de arquivos pequenos se houver poucas linhas por mês.

## Privacidade e ética

`user_id` e o histórico de navegação/compra podem ser dados pessoais quando
associados a uma pessoa identificável. O dataset deste exercício é sintético,
mas uma versão de produção deve aplicar a Lei Geral de Proteção de Dados
(LGPD, Lei nº 13.709/2018): finalidade e necessidade (art. 6º), base legal
apropriada para o tratamento (art. 7º) e medidas técnicas e administrativas
de segurança (art. 46). O rating e o texto de reviews também podem conter
informações pessoais inseridas espontaneamente.

Medidas recomendadas: coletar somente campos necessários, pseudonimizar
identificadores, limitar acesso por função, usar criptografia em trânsito e em
repouso, definir retenção e descarte, auditar consultas e evitar expor linhas
individuais em dashboards. A pseudonimização reduz risco, mas não transforma
automaticamente os dados em anônimos.

## HDFS: blocos e replicação

O arquivo gerado `events.jsonl` tem 653.947.457 bytes para 5.000.000 eventos:

```text
653.947.457 bytes ≈ 623,7 MiB

Blocos = ceil(653.947.457 / (128 × 1.048.576))
       = ceil(4,87) = 5 blocos lógicos

Com fator de replicação 3:
5 blocos × 3 réplicas = 15 blocos físicos
15 × 128 MiB = 1.920 MiB = 1,875 GiB de capacidade bruta alocada
```

O tamanho de bloco de 128 MiB reduz a quantidade de metadados e permite que
blocos sejam processados em paralelo. A replicação 3 mantém cópias em nós
distintos para tolerar falhas de disco/nó. A última réplica pode ocupar menos
que um bloco completo; 1,875 GiB representa a capacidade de blocos provisionada,
não o payload útil exato. A conta usa o tamanho medido do arquivo de cinco milhões de linhas; não inclui
os outros formatos, produtos, reviews nem features.
