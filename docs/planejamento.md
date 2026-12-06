# Planejamento do projeto — Plataforma de dados da MercadoFacil

> Documento escrito **antes** da implementação. A seção final
> ("Revisão pós-projeto") registra o que mudou em relação a este plano.

## 1. Problema de negócio

A MercadoFacil é um marketplace que gera, a cada interação de usuário, um evento
de navegação (`view`), intenção (`add_to_cart`) ou compra (`purchase`). Hoje esses
dados existem em arquivos soltos (JSON Lines, JSON e Parquet) e ninguém consegue
responder rapidamente perguntas como:

- Quanto cada categoria fatura e quais concentram a receita?
- Quantos clientes efetivamente compram, e quanto cada um gasta?
- O que os clientes dizem dos produtos (reviews) bate com a nota que dão?
- Dá para prever, a partir de atributos simples do evento, se ele vira compra?

O projeto constrói um pipeline ponta a ponta que transforma esses arquivos brutos
em indicadores confiáveis, consultáveis por uma API e, em escala, processados na
AWS.

## 2. Objetivos (mensuráveis)

| # | Objetivo | Métrica de aceite |
|---|---|---|
| O1 | 11 estágios executáveis por `./run.sh` | 11/11 estágios retornam código 0 na amostra, dentro do container, sem rede |
| O2 | Resultados corretos | 100% dos valores conferidos por testes próprios (pytest) contra cálculo independente |
| O3 | Reprodutibilidade | `docker build` + `./run.sh` produzem saída byte a byte idêntica em duas execuções |
| O4 | Pipeline na nuvem | Glue Job em `SUCCEEDED` sobre 5 milhões de eventos; gold consultável no Athena |
| O5 | Qualidade de dados | 100% dos registros da escala classificados em silver **ou** quarentena (nenhum descartado em silêncio) |
| O6 | API | `/health` responde em < 30 s após o start; 5 endpoints + 404/405 cobertos por testes |
| O7 | Custo | Estimativa de custo ponta a ponta para 1 TB por base, com preço unitário e fonte |

## 3. Dados e fontes

Todos os dados vêm do gerador determinístico `gerar_dados.py` (seed 42).

| Arquivo | Formato | Uso no projeto |
|---|---|---|
| `events.jsonl` / `events.parquet` | JSON Lines / Parquet | stream, rdd, sql, job Glue (fato principal) |
| `products.json` / `products.parquet` | array JSON / Parquet | nosql, sql (dimensão produto) |
| `reviews.jsonl` | JSON Lines | nlp |
| `titles.txt` | texto | wordcount |
| `features.parquet` | Parquet | ml |

Volumes: amostra = 60 eventos, 10 produtos, 15 reviews. Escala = 5.000.000 de
eventos, 250.000 produtos, 1.250.000 reviews (o nº de produtos e de reviews deriva
do volume no gerador).

## 4. Ferramentas de Big Data (e por que cada uma)

| Ferramenta | Onde | Por quê |
|---|---|---|
| Python 3.10 | todos os estágios | Linguagem comum ao PySpark, ao scikit-learn e ao gerador de dados |
| MapReduce explícito (map → shuffle → reduce) | wordcount | Mostra o paradigma do Hadoop sem precisar de um cluster YARN/HDFS no container |
| Spark Structured Streaming | stream | Consome os eventos em micro-lotes com estado acumulado; roda local, sem broker |
| Modelo de documentos (coleção + pipeline de agregação) | nosql | O catálogo é semiestruturado e é lido por produto; agregação `$group` por categoria |
| Spark RDD | rdd | API de baixo nível: transformações (`map`, `filter`, `reduceByKey`) e ações explícitas |
| Spark SQL / DataFrames | sql, job Glue | Join + agregação declarativos, otimizados pelo Catalyst, lendo Parquet colunar |
| scikit-learn | ml | Configuração exigida (árvore de decisão, `train_test_split`) |
| http.server (biblioteca padrão) | api | Serviço HTTP multithread sem dependências externas (o container não tem rede) |
| Docker | ambiente | Python 3.10 + JDK 17 fixados, igual ao ambiente de correção |
| Terraform 1.x + provider aws 5.31.0 | nuvem | Infra como código, recriável e destruível no Learner Lab |
| AWS S3, Glue (job + catálogo + crawler), Athena | nuvem | Data lake serverless: armazenamento barato, Spark gerenciado, SQL sob demanda |

## 5. Arquitetura

![Arquitetura](img/arquitetura.png)

Fonte editável: [`img/arquitetura.excalidraw`](img/arquitetura.excalidraw).

Decisões de desenho:

1. **Duas trilhas com a mesma lógica.** A trilha *local* (container Docker) roda os
   11 estágios sobre a amostra e serve a API; a trilha *nuvem* (AWS Learner Lab)
   roda o mesmo raciocínio de silver/gold sobre os 5 milhões de eventos. O job do
   Glue também roda localmente, o que permite testar a lógica sem AWS.
2. **Camadas medalhão (raw → silver → gold).** `raw` é a cópia fiel do que chegou
   (auditoria e reprocessamento); `silver` é a versão tipada e validada, com
   quarentena para o que falhou; `gold` são as tabelas de negócio prontas para
   consulta. Cada camada tem um dono e um contrato diferentes.
3. **Formato colunar nas camadas tratadas.** Silver e gold em Parquet, porque o
   Athena cobra por byte escaneado e as consultas leem poucas colunas.
4. **Consumo desacoplado.** A API só lê os arquivos já calculados (não recalcula
   nada), então pode subir em segundos e escalar horizontalmente.
5. **Infra efêmera.** Tudo na AWS é criado e destruído por Terraform a cada sessão
   do Lab, porque as credenciais e o orçamento são temporários.

## 6. Riscos

| Risco | Prob. | Impacto | Mitigação |
|---|---|---|---|
| Sessão do Learner Lab expira (~4 h) no meio da execução | Alta | Médio | Rodar primeiro com volume pequeno; `terraform destroy` ao fim de cada sessão; scripts idempotentes |
| SCP bloqueia `aws_s3_bucket` e criação de IAM | Certa | Alto | Bucket por alternativa (CloudFormation via Terraform); usar a LabRole existente por ARN |
| Diferença de arredondamento de `float` na soma distribuída | Média | Alto (nota da regra) | Somar em `DECIMAL` (exato para preços com 2 casas) e formatar só na escrita |
| Ambiente de correção diferente do local (CRLF, Python 3.13 local) | Média | Alto | `.gitattributes` forçando LF; validar sempre dentro do container com `--network none` |
| Spark lento ou sem memória no container | Baixa | Médio | `local[2]`, poucas partições de shuffle, UI desligada |
| Vazamento de credenciais AWS | Média | Alto | Credenciais só em `~/.aws`; `.gitignore` cobre tfvars, estado e credenciais |

## 7. Cronograma

| Etapa | Entregáveis | Prazo (a partir de 05/12/2026) |
|---|---|---|
| 1. Planejamento | este documento, arquitetura | Dia 1 |
| 2. Ambiente | Dockerfile, `run.sh`, CLI | Dia 1 |
| 3. Estágios de lote | wordcount, stream, nosql, rdd, sql, ml, nlp | Dias 1–2 |
| 4. Encadeados e API | dw, viz, pipeline, api + testes | Dia 2 |
| 5. Nuvem | Terraform, job Glue, execução no Lab, evidências | Dias 2–3 |
| 6. Documentação | fundamentos, modelo dimensional, visualização, análise, decisões, nuvem | Dias 3–4 |
| 7. Revisão e entrega | revisão do desenho, `USO_DE_IA.md`, PR de entrega | Dia 4 |

## 8. Revisão pós-projeto

O desenho final está em `img/arquitetura.png`. O que mudou em relação ao plano, e por quê:

| Planejado | O que aconteceu | Por quê |
|---|---|---|
| `raw/` com os arquivos soltos | `raw/<arquivo>/<arquivo>` (uma pasta por arquivo, conteúdo intacto) | O Athena e o Glue tratam uma **pasta** como tabela. Com tudo junto, uma tabela sobre `raw/` leria todos os arquivos misturados, e a comparação JSON × Parquet exigia uma tabela só de eventos |
| O job relê a quarentena para contar os motivos | Conta no DataFrame antes de gravar | 1ª execução no Glue falhou: com dados limpos a quarentena é vazia e não há Parquet para reler. Virou teste de regressão |
| Stream com micro-lotes fixos de 20 linhas | Até ~10 micro-lotes, com leitura em fluxo | Em escala seriam 250 mil arquivos e o arquivo inteiro na memória |
| Spark local "pronto" no container | Arquivo de hosts próprio para a JVM | Sem rede, a JVM esperava timeouts de DNS do hostname do container (stack traces e segundos perdidos por execução) |
| Gráficos gerados no container | Gerados fora do container (matplotlib) | matplotlib não está no `requirements.txt`, e os gráficos são artefato de documentação, não um estágio |
| Gerar o dataset em escala no container | Gerado no host | O gerador monta os 5 milhões de eventos na memória e precisa de mais de 3 GB, e o Docker tinha 2,9 GB |
| — | Tabela gold extra `receita_mensal` (particionada por ano) e métricas da execução em `metricas/` | Série temporal para o dashboard; métricas auditáveis de cada execução |

Objetivos (seção 2), conferidos ao final:

| # | Resultado |
|---|---|
| O1 | 11/11 estágios com código 0 no container sem rede |
| O2 | 29 testes próprios passando (regras recalculadas de forma independente) |
| O3 | Amostra regenerada idêntica byte a byte; saídas determinísticas (somas em decimal) |
| O4 | Glue Job `SUCCEEDED` com 5 milhões de eventos em 138 s; gold consultada no Athena |
| O5 | 100% dos registros em silver ou quarentena (5.000.000 + 0 em escala; 10 de 10 registros inválidos injetados foram isolados) |
| O6 | API pronta em menos de 1 s; 8 testes incluindo concorrência (100 requisições, 20 clientes) |
| O7 | Estimativa para 1 TB por base em `aws-lab/nuvem.md` (≈ US$ 6.718/mês com reprocessamento diário completo; ≈ US$ 340/mês incremental) |
