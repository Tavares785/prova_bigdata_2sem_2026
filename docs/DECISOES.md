# Decisões técnicas

Os números de referência abaixo vêm da amostra original: 60 eventos, 10
produtos, 15 reviews e 7.730 bytes em `events.jsonl`. O dataset completo tem
5 milhões de eventos por padrão. No Learner Lab, o Glue processou o volume
completo em duas execuções bem-sucedidas: 333 s (666 DPU-segundos) e 316 s
(632 DPU-segundos), sem rejeitados. No Athena, a consulta leu 419.607 bytes
sem partição e 23.959 bytes com partição. O custo monetário não foi medido;
tempos e métricas detalhadas estão nas evidências.

## wordcount

- **Problema:** contar tokens em 10 títulos de produto (215 bytes no total).
- **Escolha:** Spark RDD com etapas explícitas de leitura, `flatMap`/map,
  `reduceByKey` e coleta ordenada; o mapeamento e a redução representam
  MapReduce.
- **Alternativas consideradas:** `collections.Counter` local e Hadoop
  Streaming. `Counter` não demonstra processamento distribuído; Hadoop
  Streaming exigiria um cluster separado para apenas 10 linhas.
- **Por que a escolha:** RDD mantém a transformação distribuída e auditável,
  preservando exatamente `str.split()` e o desempate lexical requerido.
- **Limitações e riscos:** iniciar JVM/Spark custa mais que contar os 10
  títulos; a amostra não mede o ganho de escala.
- **O que mudaria em outro cenário:** para um serviço permanente, moveria a
  entrada para HDFS e usaria o cluster Hadoop já operado pela organização.

## stream

- **Problema:** contar 60 eventos por tipo, acumulando a leitura até o fim.
- **Escolha:** Spark Structured Streaming com fonte de arquivos JSONL,
  micro-lotes disponíveis e agregação em modo completo.
- **Alternativas consideradas:** leitura em lote com `json.loads` e Kafka. A
  primeira não demonstra fluxo; Kafka exigiria broker e operação contínua para
  um arquivo finito local.
- **Por que a escolha:** a fonte de arquivos permite consumir continuamente
  novos arquivos e também finalizar deterministicamente quando a amostra
  termina; o contrato não fornece broker Kafka.
- **Limitações e riscos:** a execução local não representa latência ou
  disponibilidade de um cluster Kafka.
- **O que mudaria em outro cenário:** eventos contínuos de múltiplos produtores
  justificariam Kafka com checkpoint persistente e política de retenção.

## NoSQL

- **Problema:** contar produtos por categoria a partir de 10 documentos.
- **Escolha:** documentos de produto com campos ordenados e coleção agrupada
  por categoria; o agrupamento por chave produz a consulta de contagem. O
  parser/printer canoniza tipos e preserva o round-trip.
- **Alternativas consideradas:** tabela relacional e MongoDB real. Uma tabela
  relacional não demonstra modelagem documental; executar um servidor MongoDB
  não é necessário para o dataset local nem está entre as dependências fixadas.
- **Por que a escolha:** `products.json` já é um array de documentos e contém
  cinco campos, com `product_id` como identificador de produto.
- **Limitações e riscos:** o índice e a agregação vivem apenas na memória do
  processo, sem persistência ou consistência distribuída.
- **O que mudaria em outro cenário:** catálogo com atualizações concorrentes
  justificaria MongoDB e agregação no servidor, com índice em `category`.

## RDD

- **Problema:** somar compras de 6 eventos de compra entre 39 usuários vistos.
- **Escolha:** `textFile`, parse JSON, `filter`, `map`, `reduceByKey` e
  `sortByKey` em RDD; a saída contém apenas usuários com compra.
- **Alternativas consideradas:** `DataFrame.groupBy` ou agregação Python
  local. Ambas deixam de demonstrar a API de baixo nível exigida.
- **Por que a escolha:** RDD deixa as transformações e a ação distribuída
  visíveis e soma apenas `purchase`.
- **Limitações e riscos:** usa JSON por linha e coleta o agregado final no
  driver; a cardinalidade de 50 usuários é pequena.
- **O que mudaria em outro cenário:** agregados de alta cardinalidade seriam
  gravados distribuídos diretamente em Parquet, sem `collect`.

## SQL

- **Problema:** calcular receita por categoria juntando eventos e produtos
  Parquet; a amostra contém 60 eventos e 10 produtos.
- **Escolha:** Spark lê os dois Parquets, registra views temporárias e executa
  `JOIN`, filtro de compra, `SUM` e `GROUP BY` em SQL.
- **Alternativas consideradas:** pandas e RDD. pandas limita a escala à
  memória do driver; RDD não demonstra a API estruturada nem SQL.
- **Por que a escolha:** Parquet fornece tipos e leitura colunar e o contrato
  exige junção por `product_id`.
- **Limitações e riscos:** conversões de ponto flutuante podem afetar valores
  próximos a um limite de arredondamento.
- **O que mudaria em outro cenário:** uso analítico recorrente na nuvem
  justificaria tabelas Parquet particionadas e Athena.

## ML

- **Problema:** prever `converteu` com as 60 linhas de features.
- **Escolha:** `DecisionTreeClassifier(random_state=42)` e a divisão de treino
  e teste prescrita, usando `price`, `price_ratio` e `user_bucket`.
- **Alternativas consideradas:** baseline majoritária e regressão logística.
  A baseline será comparada na análise; os modelos alternativos mudariam a
  configuração determinística obrigatória.
- **Por que a escolha:** os campos, split, modelo e métrica são fixados pelo
  contrato; a árvore captura relações não lineares sem pré-processamento.
- **Limitações e riscos:** amostra minúscula, possível desbalanceamento e
  ausência de validação cruzada; desempenho não prova generalização.
- **O que mudaria em outro cenário:** maior volume rotulado e validação
  temporal justificariam comparar modelos e calibrar limiares.

## NLP

- **Problema:** classificar 15 avaliações e contar tokens em textos curtos.
- **Escolha:** tokenização por espaços e léxico fechado positivo/negativo
  definido no enunciado; empate é neutro.
- **Alternativas consideradas:** TF-IDF com classificador supervisionado e
  modelo contextual em português. Exigem rótulos e dependências/modelos não
  fornecidos.
- **Por que a escolha:** a regra é reproduzível e inspecionável, e as frases
  sintéticas repetem um vocabulário controlado.
- **Limitações e riscos:** não compreende contexto, ironia, flexões,
  pontuação nem negação fora do conjunto de tokens.
- **O que mudaria em outro cenário:** reviews reais exigiriam validação humana,
  corpus rotulado representativo e avaliação por classe.

## DW

- **Problema:** resumir a receita por categoria em um ranking analítico.
- **Escolha:** ordenação por receita decrescente com categoria como
  desempate, seguida de seleção das cinco primeiras linhas.
- **Alternativas consideradas:** ranking por `rank()` em banco SQL e
  materialized view. Não há warehouse persistente na etapa local.
- **Por que a escolha:** o estágio recebe somente o CSV agregado, com no
  máximo cinco categorias no domínio da amostra.
- **Limitações e riscos:** o ranking não mantém histórico e não define
  dimensões lentamente mutáveis.
- **O que mudaria em outro cenário:** períodos e histórico de produto
  justificariam dimensão temporal e fatos persistidos no warehouse.

## visualização

- **Problema:** responder quanto cada categoria contribui para a receita e
  como o sentimento se relaciona com as notas.
- **Escolha:** barras para comparar receitas categóricas e mapa de calor para
  cruzar sentimento e rating; gráficos gerados com Matplotlib.
- **Alternativas consideradas:** pizza e gráfico de linhas. Pizza dificulta
  comparar valores próximos; linha sugere continuidade temporal inexistente.
- **Por que a escolha:** categoria e rating são dimensões discretas; a escala
  de cor mostra contagens sem sugerir uma série temporal.
- **Limitações e riscos:** totais da amostra são pequenos e o léxico pode
  distorcer a relação com rating.
- **O que mudaria em outro cenário:** séries diárias sustentariam linha
  temporal; exploração interativa justificaria ferramenta de BI.

## pipeline integrado

- **Problema:** executar a cadeia sobre todos os arquivos da amostra e gerar
  resumo determinístico.
- **Escolha:** orquestração sequencial em Python, com arquivos intermediários
  temporários e funções de estágio reutilizadas.
- **Alternativas consideradas:** Airflow e execução em shell. Airflow é
  desproporcional a uma execução local curta; shell duplicaria a regra.
- **Por que a escolha:** o contrato exige uma única execução e sete chaves de
  resumo; funções compartilhadas evitam divergência entre execução isolada e
  integrada.
- **Limitações e riscos:** Spark inicia mais de uma sessão sequencial e os
  intermediários temporários não são mantidos para auditoria.
- **O que mudaria em outro cenário:** reprocessamento e agendamento
  recorrentes justificariam orquestrador e armazenamento de checkpoints.

## API

- **Problema:** consultar quatro artefatos locais sem alterar os arquivos.
- **Escolha:** `ThreadingHTTPServer`, com leitura na inicialização e handlers
  HTTP somente leitura.
- **Alternativas consideradas:** Flask/FastAPI e servidor síncrono. As
  bibliotecas não fazem parte do conjunto fixado; servidor síncrono serializa
  clientes.
- **Por que a escolha:** a biblioteca padrão não exige rede para instalação e
  oferece um processo HTTP com atendimento concorrente.
- **Limitações e riscos:** sem autenticação, TLS, rate limit ou reload de
  dados; é apropriado somente para uso local de desenvolvimento.
- **O que mudaria em outro cenário:** acesso remoto exigiria gateway seguro,
  autenticação, TLS, observabilidade e política de concorrência.

## Ambiente

- **Escolha:** `python:3.10-slim-bookworm`, OpenJDK 17 e versões fixadas em
  `requirements.txt`; imagem construída offline na execução dos estágios.
- **Alternativas consideradas:** Python do host e Java mais recente. O host
  varia por máquina, e o contrato pede Python 3.10/JDK 17.
- **Justificativa:** a imagem fixa ABI e runtime do Spark, e os pins impedem
  atualizações transitivas silenciosas.
- **Limitações:** build requer acesso aos repositórios para obter pacotes; a
  execução da imagem não requer rede.
- **Mudança em outro cenário:** imagem corporativa assinada e dependências
  espelhadas seriam necessárias em ambiente sem acesso externo.

## Nuvem (AWS)

### Alternativa ao recurso de bucket bloqueado

- **Escolha:** criar o bucket privado por uma stack CloudFormation gerenciada
  pelo Terraform, em vez do recurso `aws_s3_bucket`. A stack é removida pelo
  Terraform; um provisioner de destruição esvazia o bucket antes da remoção.
- **Alternativa:** recurso `aws_s3_bucket` direto. O enunciado informa que sua
  criação é bloqueada por SCP no Learner Lab.
- **Justificativa:** a operação é solicitada por CloudFormation, sem criar
  role/policy IAM; o bucket ainda aplica bloqueio público e criptografia SSE-S3.
- **Limitações e riscos:** o SCP pode também bloquear a stack ou o uso da
  `LabRole`; a criação e a remoção da stack foram validadas no Learner Lab.
- **Mudança em outro cenário:** com permissão direta de S3, usar o recurso
  nativo com `force_destroy` simplificaria o lifecycle.

### Camadas, validação e tabelas gold

- **Escolha:** `raw` preserva os arquivos originais; `silver` grava Parquet
  tipado e separa inválidos em `quarentena/`; `gold` contém receita por
  categoria, funil por categoria e duas organizações físicas da mesma tabela
  de compras.
- **Alternativa:** gravar somente uma saída final agregada. As camadas
  intermediárias tornam os rejeitados auditáveis e permitem reprocessar.
- **Justificativa:** eventos têm seis campos e chaves de produto; a soma de
  compras pode ser reproduzida via junção e filtragem.
- **Limitações e riscos:** reprocessamento sobrescreve os prefixos silver/gold;
  não há histórico incremental.
- **Mudança em outro cenário:** CDC e necessidade de auditoria exigiriam
  versionamento temporal e processamento incremental.

### Workers Glue

- **Escolha:** dois workers `G.1X` para Glue 4.0, o mínimo de execução Spark
  usado aqui e compatível com uma primeira execução controlada no Lab.
- **Alternativa:** mais workers `G.1X` ou `G.2X`. Mais capacidade pode reduzir
  duração, mas aumenta DPU-hora e pode exceder quota.
- **Justificativa:** a amostra tem apenas 60 eventos; o volume de cinco
  milhões foi processado em duas execuções: 333 s (666 DPU-segundos) e
  316 s (632 DPU-segundos).
- **Limitações e riscos:** os tempos variam entre execuções; dois workers
  podem ser lentos para múltiplos TB e o custo monetário não foi medido.
- **Mudança em outro cenário:** escalar workers após benchmark com o volume
  real e observar skew, tempo e quota.

### Organização física

- **Escolha:** gravar a mesma tabela de compras em forma não particionada e
  particionada por mês (`month`) para consulta comparativa no Athena.
- **Alternativa:** particionar por categoria. O domínio tem poucas categorias
  e uma consulta por mês aproveita melhor a dimensão temporal de `ts`.
- **Justificativa:** o gerador avança `ts` em 60 segundos por evento; `month`
  permite poda de partições em consultas temporais.
- **Limitações e riscos:** os bytes lidos variam conforme a consulta; a
  partição mensal reduz a leitura nesta consulta, mas não garante ganho em
  consultas sem filtro temporal.
- **Mudança em outro cenário:** calendário operacional e volume por mês
  podem justificar partição diária, bucketização ou nenhuma partição.
