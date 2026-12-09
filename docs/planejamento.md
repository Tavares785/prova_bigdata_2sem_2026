# Planejamento do projeto: pipeline de dados da MercadoFacil

> **Nota sobre a ordem de escrita.** O enunciado pede este documento *antes*
> da implementação, com commits que mostrem a evolução. Nesta cópia de
> estudo não há histórico git, e o planejamento foi registrado por escrito só
> depois. As seções 1 a 7 descrevem o plano como ele foi definido a partir do
> enunciado, sem reescrevê-lo com o resultado. A seção 8 compara o plano com
> o que foi de fato implementado nas Partes A e B. Os números de medição
> vêm de `docs/dados/` (scripts em `docs/scripts/`).

## 1. Problema de negócio

A MercadoFacil é um marketplace que registra cada interação do cliente
(visualização, carrinho, compra), mantém um catálogo de produtos e recebe
avaliações em texto. Hoje esses dados ficam em arquivos soltos, em formatos
diferentes, e não respondem a perguntas básicas de gestão:

- **quanto vende cada categoria** e quais estão no topo;
- **onde o cliente desiste** entre ver um produto e comprá-lo;
- **o que os clientes dizem** dos produtos, sem ler as reviews uma a uma;
- **se dá para prever** quais eventos viram compra.

O volume cresce com o número de eventos (5 milhões no cenário de escala,
1 TB por base no cenário de custo), então a solução precisa funcionar numa
máquina para desenvolvimento e escalar na nuvem sem reescrever a lógica.

## 2. Objetivos mensuráveis

| # | Objetivo | Meta | Como medir | Resultado |
|---|---|---|---|---|
| O1 | Entregar os 11 estágios pela interface `./run.sh` | 11 de 11 com código 0 e saída no contrato (nome, cabeçalho, ordenação, 2 casas) | testes próprios em `tests/` | **atingido**: 57 testes passando |
| O2 | Pipeline completo rápido na amostra | < 30 s | tempo do `./run.sh pipeline` | **atingido**: 12,7 s |
| O3 | API de consulta pronta rapidamente | `/health` responde em < 30 s; 404/405 em JSON | `docs/scripts/exemplos_api.sh` e `tests/test_api.py` | **atingido**: pronta em 0,13 s |
| O4 | Processar a escala (5 M eventos) com o mesmo código | job ETL local < 5 min e gold igual ao estágio `sql` | `gerar_tudo.sh` e comparação valor a valor | **atingido**: 78,5 s; receita idêntica nas 5 categorias |
| O5 | Nenhum registro descartado em silêncio | 100% dos rejeitados na quarentena com motivo; relatório soma o total lido | `aws-lab/tests/test_etl.py` com dados sujos | **atingido**: 20 testes; 16 de 25 eventos sujos rejeitados com motivo |
| O6 | Modelo de compra melhor que o trivial | acurácia e F1 da classe "compra" acima da linha de base | `calcular_numeros.py` | **não atingido**: 0,8112 contra 0,9000 na escala (ver `docs/analise.md`) |
| O7 | Rodar na AWS dentro do Learner Lab | job em `SUCCEEDED`, consulta na gold pelo Athena e `destroy` | evidências 1 a 6 em `aws-lab/evidencias/` | **[PENDENTE: execução no Learner Lab]** |
| O8 | Custo conhecido antes de escalar | estimativa de ponta a ponta para 1 TB por base | `aws-lab/nuvem.md`, seção 2 | **atingido** na estimativa; tempos reais do Glue **[PENDENTE]** |

## 3. Dados e fontes

Fonte única: `gerar_dados.py` (determinístico, seed 42), em dois modos.

| Entidade | Arquivos | Campos | Amostra | Escala (padrão) |
|---|---|---|---:|---:|
| eventos | `events.jsonl`, `events.parquet` | event_id, user_id, product_id, event_type, price, ts | 60 | 5.000.000 |
| produtos | `products.json`, `products.parquet` | product_id, category, brand, price, title | 10 | 250.000 |
| reviews | `reviews.jsonl` | review_id, product_id, rating, text | 15 | 1.250.000 |
| títulos | `titles.txt` | texto | 10 | 250.000 |
| features de ML | `features.parquet` | event_id, price, price_ratio, event_type_idx, user_bucket, converteu | 60 | 5.000.000 |

Tamanho total: 27.008 bytes na amostra e 984.256.527 bytes (0,98 GB) na
escala. Detalhes por arquivo e os "V" do Big Data estão em
`docs/fundamentos.md`. Pontos de atenção levantados no planejamento:
`products.json` é array (não divide entre leitores); `ts` é sequencial,
1 evento por minuto; `user_id` é dado pessoal (LGPD); `converteu` deriva de
`event_type` (risco de vazamento no ML).

## 4. Ferramentas de Big Data e por que cada uma

| Tema / etapa | Ferramenta | Por que |
|---|---|---|
| Hadoop/MapReduce (`wordcount`) | MapReduce em Python, com split, map, shuffle e reduce explícitos | o requisito é mostrar o paradigma. Hadoop não roda no container sem rede, e o Spark esconderia o shuffle |
| Streaming (`stream`) | Spark Structured Streaming (fonte de arquivos, agregação com estado) | mesma API que seria usada com Kafka; sem broker disponível no container |
| NoSQL (`nosql`) | modelo de documentos (coleção com `aggregate` estilo MongoDB) | o produto já é um documento JSON auto-contido |
| Processamento distribuído (`rdd`, `sql`) | Apache Spark 3.5.1 (RDD e Spark SQL) | o mesmo código vai de `local[*]` a um cluster (Glue); Spark SQL lê Parquet colunar |
| ML (`ml`) | scikit-learn | o contrato fixa as funções; 5 M × 3 features cabem na memória |
| NLP (`nlp`) | léxico em Python puro | vocabulário fechado; sem dependências fora do `requirements.txt` |
| DW (`dw`, modelo dimensional) | Python puro para o ranking; esquema estrela validado em DuckDB | 5 linhas não justificam subir uma JVM; DuckDB roda o DDL sem servidor |
| Ambiente | Docker (`python:3.10-slim-bookworm` + JRE 17) | reprodutibilidade exigida pela correção |
| Infraestrutura | Terraform (provider aws 5.31.0) | infraestrutura recriável por comando, inclusive o `destroy` ao fim de cada sessão |
| Armazenamento em nuvem | Amazon S3, camadas raw/silver/gold | elástico, barato, separa o dado original do tratado |
| ETL em nuvem | AWS Glue 4.0 (PySpark) | Spark gerenciado, sem cluster para administrar, cobrança por DPU-segundo |
| Catálogo e consulta | Glue crawler + Data Catalog + Athena | SQL sobre arquivos no S3, pago por byte escaneado |
| Consumo | API HTTP local (biblioteca padrão) e gráficos (matplotlib) | entrega os resultados sem dependências novas |

As alternativas de cada escolha estão em `docs/DECISOES.md`.

## 5. Arquitetura

![Desenho de arquitetura da MercadoFacil](img/arquitetura.png)

Fonte editável: [`docs/img/arquitetura.dot`](img/arquitetura.dot) (Graphviz,
*diagram as code*). Para regerar o PNG:
`dot -Tpng -Gdpi=130 docs/img/arquitetura.dot -o docs/img/arquitetura.png`.

**Decisões de desenho:**

1. **Quatro camadas lidas da esquerda para a direita: origem →
   processamento → armazenamento/consulta → consumo.** O leitor segue o
   caminho do dado sem cruzar setas. As cores separam **onde cada
   componente roda**: cinza na máquina do desenvolvedor, azul no container
   local sem rede, laranja na AWS (us-east-1, Learner Lab) e verde no
   consumo.
2. **Dois caminhos a partir do mesmo gerador.** A amostra vai para os
   estágios locais (correção automática). A escala vai para a nuvem (raw no
   S3). O desenho deixa claro que **a mesma lógica** roda nos dois lados: o
   estágio `sql` e a gold `receita_por_categoria` aplicam a mesma regra, e o
   **job ETL local** é o mesmo arquivo do Glue, rodando sobre um volume
   pequeno no container.
3. **Os estágios da Parte A aparecem como um bloco**, com a tecnologia de
   cada um, e não como 9 caixas soltas. Eles compartilham a entrada
   (`./run.sh`) e a saída (arquivos únicos CSV/JSON), e o `pipeline` é só um
   orquestrador que os chama em sequência com uma única SparkSession.
4. **Medalhão no S3 com quarentena explícita.** raw (imutável, original),
   silver (Parquet tipado e particionado por ano/mês), gold (agregados de
   negócio) e quarentena (rejeitados com motivo). A quarentena aparece como
   saída do Glue para mostrar que nenhum registro some.
5. **Dois caminhos de consulta no Athena.** A gold entra no catálogo pelo
   **crawler** (tabelas pequenas que mudam de schema). A silver entra por
   **projeção de partições** (linha tracejada), sem crawler e sem
   `MSCK REPAIR`. É essa comparação raw × silver que a seção 3 de
   `aws-lab/nuvem.md` mede.
6. **A API fica na camada de consumo, fora do container de processamento.**
   Ela só lê os 4 arquivos de saída na inicialização (`revenue_by_category`,
   `top_categories`, `dashboard_dataset`, `pipeline_summary`) e nunca escreve.
   Leitura e processamento ficam desacoplados: a API pode ser reiniciada ou
   replicada sem reprocessar nada. O rótulo da seta mostra o contrato
   (JSON, 200/404/405). Detalhes em `docs/api.md`.
7. **Terraform e LabRole ficam no título da área de nuvem**, e não como
   setas: eles provisionam a infraestrutura, mas não fazem parte do fluxo de
   dados. Desenhá-los como etapas confundiria quem lê o caminho do dado.

## 6. Riscos

| Risco | Prob. | Impacto | Mitigação |
|---|---|---|---|
| Correção automática diverge por formato (casas decimais, ordenação, CRLF) | média | alto | testes próprios por regra do contrato; escrita atômica; `.gitattributes` com LF |
| Imagem Docker não constrói ou difere do pedido | média | alto (zera a Parte A) | imagem base fixada em bookworm (a tag genérica perdeu o JDK 17); versões fixadas |
| Container sem rede impede Kafka, MongoDB, Flask | alta | médio | só bibliotecas do `requirements.txt` e da biblioteca padrão; simular broker e banco com a mesma semântica |
| SCP do Learner Lab bloqueia recursos (ex.: `aws_s3_bucket`) | alta | alto | alternativa via CloudFormation; plano B com `local-exec` (`aws-lab/nuvem.md`, seção 5) |
| Credenciais expiram no meio do `apply`/`destroy` (~4 h) | alta | médio | roteiro de sessão com folga; scripts checam credenciais; `destroy` idempotente |
| Esquecer recursos ligados entre sessões | média | médio | `destroy` ao fim de cada sessão; recriar leva menos de 5 min |
| Dados sujos em produção | média | alto | silver com regras em ordem de prioridade e quarentena com motivo |
| Modelo com acurácia enganosa (classe rara ~10%) | alta | médio | linha de base e métricas da classe rara (aconteceu: ver O6) |
| Vazamento de rótulo (`event_type_idx`) | alta | alto | coluna excluída e teste automatizado |
| Dados pessoais (perfil de consumo, texto livre) | média | alto | pseudonimização, minimização e IAM mínimo (`docs/fundamentos.md`) |
| Memória insuficiente para gerar a escala (o gerador monta tudo em RAM) | média | baixo | `--volume` menor para ensaios; gerar em máquina maior |

## 7. Cronograma

Planejado em sessões de trabalho, na ordem de dependência. A sessão na AWS
segue o roteiro detalhado de `aws-lab/nuvem.md` (≈ 4 h de Lab).

| Etapa | Entregas | Depende de | Duração planejada |
|---|---|---|---|
| 1. Planejamento | este documento, desenho inicial, `DECISOES.md` (template) | enunciado | 1 sessão |
| 2. Ambiente | `Dockerfile`, `run.sh`, CLI, regras de saída | 1 | 1 sessão |
| 3. Estágios simples | `wordcount`, `nosql`, `nlp`, `ml`, `dw`, `viz` + testes | 2 | 2 sessões |
| 4. Estágios Spark | `stream`, `rdd`, `sql` + testes | 2 | 2 sessões |
| 5. Integração | `pipeline` e `api` + testes de concorrência | 3, 4 | 1 sessão |
| 6. Nuvem, sem AWS | Terraform (`fmt`/`validate`), job ETL com silver/quarentena/gold, testes com dados sujos, execução local | 4 | 2 sessões |
| 7. Nuvem, no Lab | `apply`, upload, Glue (pequeno → completo), crawler, Athena, evidências, `destroy` | 6 | 1 sessão de Lab (+ 1 de reserva) |
| 8. Documentação | fundamentos, modelo dimensional, visualização, análise, API, uso de IA | 5, 6 (e 7 para os números da AWS) | 2 sessões |
| 9. Revisão final | reler o contrato, rodar a suíte no container, revisar o desenho | todas | 1 sessão |

Situação: etapas 1 a 6 e 8 concluídas; **7 [PENDENTE: execução no Learner
Lab]**; 9 depois da 7.

## 8. O que mudou em relação ao planejado e por quê

| Ponto | Planejado | Implementado | Por que mudou |
|---|---|---|---|
| Streaming | Kafka como fonte do `stream` (tema da aula: Kafka e Spark Streaming) | Structured Streaming com **fonte de arquivos** (micro-arquivos de 20 linhas, `maxFilesPerTrigger=1`, `availableNow`) | o container da correção não tem rede nem broker, e o `requirements.txt` não traz cliente Kafka. A agregação com estado é a mesma; só mudaria o `format` |
| Stream em escala | rodar todos os estágios sobre a escala | `stream` e `pipeline` **não** rodam na escala; contagem por tipo vem do Parquet e da gold | o fatiamento em 20 linhas geraria 250.000 micro-lotes para 5 M eventos. O desenho é para demonstrar o fluxo na amostra |
| NoSQL | MongoDB | coleção de documentos **em memória** com `aggregate` estilo MongoDB | sem rede para instalar ou subir o banco no container |
| API | framework web (Flask/FastAPI) | `ThreadingHTTPServer` da biblioteca padrão | Flask e FastAPI não estão no `requirements.txt` |
| Imagem Docker | `python:3.10-slim` | `python:3.10-slim-bookworm` | a tag genérica passou a usar Debian trixie, sem pacote do JDK 17 |
| Bucket S3 | recurso `aws_s3_bucket` com `force_destroy` | `aws_cloudformation_stack` + `terraform_data` que esvazia o bucket no `destroy` | SCP do Learner Lab nega uma leitura que o `aws_s3_bucket` faz após criar |
| Workers do Glue | padrão do console (10 workers) | 2 × G.1X (mínimo do Glue 4.0) | entrada < 1 GB; mais workers só somam tempo de partida cobrado |
| Silver | validar tipos e nulos | + integridade referencial (`produto_inexistente`), deduplicação mantendo a 1ª ocorrência válida, leitura como texto | o inner join do estágio `sql` descartaria eventos sem produto sem avisar; ler como texto separa "nulo" de "tipo errado" |
| Gold | só receita por categoria | + `funil_por_categoria` | a receita não diz onde a categoria perde o cliente |
| Modelo de ML | modelo que supera o trivial (O6) | modelo abaixo da linha de base na escala | as features do gerador não têm relação com a compra. A análise documenta isso em vez de esconder |
| Diagrama | Excalidraw (sugestão do enunciado) | Graphviz (`.dot`) | *diagram as code*: versionável em texto, diff legível e PNG regerado por comando |
| Modelo dimensional | só DDL | DDL **testado**: carregado e consultado em DuckDB na amostra e na escala, com receita igual ao estágio `sql` | evitar um DDL que nunca rodou |
| Execução na AWS | evidências, tempos do Glue e comparação no Athena | código pronto; **[PENDENTE: execução no Learner Lab]** | a sessão do Lab ainda não foi feita |
| Desenho de arquitetura | camadas e fluxo | revisado no fim: inclui o job ETL local, a quarentena e os dois caminhos do Athena (crawler na gold, projeção de partições na silver) | esses componentes surgiram na implementação da Parte B |
