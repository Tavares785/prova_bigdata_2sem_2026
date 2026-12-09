# Decisões técnicas

Registro das escolhas técnicas da Parte A (código). Cada entrada segue os
campos do template: problema, escolha, alternativas, por que, limitações e o
que mudaria em outro cenário.

**Números usados como argumento** (medidos sobre `data/amostra/` e sobre a
escala gerada com o volume padrão; ver `docs/dados/numeros.json`):

| Item | Amostra (seed 42) | Escala (padrão do gerador) |
|---|---|---|
| eventos (`events.jsonl`) | 60 linhas, 7,7 KB (~129 B/linha) | 5.000.000 linhas, 653.947.457 bytes (624 MiB, ~131 B/linha), medidos |
| tipos de evento | 3 (`view` 40, `add_to_cart` 14, `purchase` 6) | 3, pesos 6:3:1 |
| usuários distintos | 50 possíveis (`user_id` 1000 a 1049); 6 compraram | os mesmos 50 (faixa fixa) |
| produtos | 10 | 250.000 (`volume // 20`) |
| categorias | 3 presentes (de 5 possíveis) | 5 |
| reviews | 15, com 9 frases fixas no vocabulário | 1.250.000 (`volume // 4`), as mesmas 9 frases |
| títulos (`titles.txt`) | 10 linhas, 14 palavras distintas | 250.000 linhas, vocabulário de ~18 palavras |

Tempos medidos com `./run.sh` (máquina de 2 vCPUs, Python 3.10, JDK 17):
wordcount 0,1 s; nlp 0,1 s; nosql < 0,1 s; ml 0,9 s; stream 10,4 s;
rdd 7,0 s; sql 9,1 s; pipeline completo 16,0 s. Em todos os estágios Spark,
cerca de 5 a 6 s são o startup da JVM.

---

## Ambiente de execução (Dockerfile e run.sh)
- **Problema:** a correção constrói a imagem a partir do nosso `Dockerfile` e
  roda `./run.sh` sem rede. Tudo o que os 11 estágios usam precisa estar na
  imagem, nas versões do `requirements.txt`.
- **Escolha:** `python:3.10-slim-bookworm` + `openjdk-17-jre-headless` (apt) +
  `pip install -r requirements.txt`. `JAVA_HOME` aponta para um link
  `/opt/java` criado no build, e o `run.sh` usa `exec python3 -m mercadofacil.cli`
  com `PYTHONPATH` calculado a partir do próprio script.
- **Alternativas consideradas:** (1) `python:3.10-slim` sem sufixo; (2) imagem
  `apache/spark-py` ou `jupyter/pyspark-notebook`; (3) instalar o Spark
  completo (tarball) além do pyspark.
- **Por que a escolha:** a tag sem sufixo passou a usar Debian trixie, que
  **não tem pacote do JDK 17** (só o 21), e o build quebraria. Bookworm tem o
  `openjdk-17-jre-headless`. As imagens prontas de Spark trazem outra versão de
  Python e de Spark (fugiriam do `pyspark==3.5.1` pedido) e passam de 1 GB. O
  wheel do pyspark já embute os JARs do Spark 3.5.1, então o tarball seria
  duplicado. O JRE basta (não compilamos Java). O link `/opt/java` funciona em
  amd64 e arm64, porque o caminho do JDK muda com a arquitetura.
- **Limitações e riscos:** o `apt-get` depende do espelho do Debian no
  momento do build (o build precisa de rede; a execução não). A imagem é
  grande, sobretudo pelo pyspark (que embute os JARs do Spark) e pelo JRE.
- **O que mudaria em outro cenário:** se a imagem precisasse ser menor, eu
  usaria build multi-stage, copiando só o site-packages e o JRE. Se o cluster
  fosse real, usaria a imagem oficial do Spark do mesmo provedor do cluster.

Detalhes do `run.sh` e da CLI: o script resolve a raiz com
`BASH_SOURCE`, então funciona de qualquer diretório. A CLI (`argparse`) recusa
estágio desconhecido (código 2) e entrada inexistente (código 2), e converte
qualquer exceção de um estágio em código 1. As saídas são gravadas em um
arquivo temporário e renomeadas (`os.replace`), então uma falha nunca deixa
um arquivo de saída pela metade com nome certo. `.gitattributes` força LF em
`*.sh`: um checkout no Windows com CRLF quebraria o shebang no container.

## wordcount
- **Problema:** contar as palavras de `titles.txt` (1 título por linha; em
  escala 250 mil linhas com vocabulário fechado de ~18 palavras) seguindo o
  paradigma do Hadoop.
- **Escolha:** MapReduce em Python puro com as fases separadas em funções:
  `fase_split` (blocos de 1.000 linhas, como os blocos do HDFS), `mapper`
  (emite `(palavra, 1)`), `fase_shuffle` (particionador por `crc32(palavra) %
  4` reducers + agrupamento por chave) e `fase_reduce`/`reducer` (soma). A
  ordenação final (`count` desc, `word` asc) é feita depois do reduce.
- **Alternativas consideradas:** (1) Hadoop Streaming com `mapper.py` e
  `reducer.py` lendo stdin; (2) `rdd.flatMap().map().reduceByKey()` no Spark;
  (3) `collections.Counter`.
- **Por que a escolha:** o requisito é mostrar as etapas do paradigma, e aqui
  cada uma é uma função testável isoladamente (`tests/test_wordcount.py` testa
  map, shuffle e reduce e prova que o resultado não depende do número de
  reducers). Hadoop não está na imagem e não roda sem rede. O Spark esconderia
  o shuffle dentro do `reduceByKey` e custaria ~5 s de startup para 10 linhas:
  o estágio roda em 0,1 s. `Counter` daria o mesmo número sem mostrar
  nenhuma fase. O particionador usa `crc32` em vez de `hash()` porque o
  `hash()` de strings no Python muda a cada processo (randomização), e a
  distribuição entre reducers deixaria de ser reproduzível.
- **Limitações e riscos:** roda num único processo: não há paralelismo real
  nem tolerância a falhas. O shuffle guarda tudo em memória. Com ~18 palavras
  distintas isso é trivial, mas um texto livre com milhões de chaves
  estouraria a RAM, porque não há spill para disco como no Hadoop.
- **O que mudaria em outro cenário:** com GBs de texto livre, eu levaria as
  mesmas funções `mapper`/`reducer` para Hadoop Streaming ou para
  `flatMap`/`reduceByKey` no Spark, que fazem shuffle distribuído com spill.

## stream
- **Problema:** contar eventos por `event_type` consumindo `events.jsonl`
  como fluxo, não como lote, com saída igual ao acumulado final.
- **Escolha:** Spark Structured Streaming. O arquivo é fatiado em
  micro-arquivos de 20 linhas numa pasta de chegada (simula o produtor). O
  `readStream.json()` usa schema declarado e `maxFilesPerTrigger=1`, e a
  agregação `groupBy("event_type").count()` tem estado, com `outputMode("complete")`
  e sink `memory`. `trigger(availableNow=True)` processa tudo o que chegou em
  vários micro-lotes (3 na amostra) e encerra sozinho. O resultado acumulado é
  lido da tabela em memória e gravado em CSV.
- **Alternativas consideradas:** (1) Kafka + Spark (`format("kafka")`);
  (2) Kafka + consumidor Python (`kafka-python`); (3) ler o arquivo com
  `spark.read` (lote).
- **Por que a escolha:** o container não tem rede nem broker, e o
  `requirements.txt` não traz cliente Kafka. Subir um Kafka dentro do
  `run.sh` levaria dezenas de segundos e mais 300 MB de imagem para 60
  eventos. A fonte de arquivos do Structured Streaming é a mesma API que
  seria usada com Kafka (só muda o `format` e as opções), e o estado da
  agregação é mantido pelo motor de streaming entre micro-lotes, o que um
  `spark.read` não faz. Com 3 tipos de evento, o estado é minúsculo (3 linhas),
  e o modo `complete` é barato e devolve direto o acumulado pedido.
- **Limitações e riscos:** os micro-arquivos são criados a partir de um
  arquivo que já existe por inteiro, então a chegada é simulada.
  `availableNow` não é um fluxo infinito: serve para processar o que está
  pendente. O sink `memory` guarda o resultado no driver e só é adequado
  porque o resultado tem 3 linhas. ~10 s de tempo, quase tudo startup da JVM.
- **O que mudaria em outro cenário:** em produção, eu trocaria a pasta por um
  tópico Kafka (`readStream.format("kafka")`), o sink `memory` por Parquet/Delta
  com checkpoint persistente e `outputMode("update")`, e usaria janelas por
  `ts` com watermark para contagens por período em vez do total.

## NoSQL
- **Problema:** modelar o catálogo (10 produtos na amostra, 250 mil em escala,
  5 campos, sem relacionamentos obrigatórios) num modelo NoSQL e contar
  produtos por categoria como consulta; além disso, garantir o round-trip
  `parse(print(parse(x))) == parse(x)`.
- **Escolha:** modelo de **documentos** (estilo MongoDB). `ColecaoDocumentos`
  é uma coleção em memória com `inserir_muitos` (insertMany) e `agregar` (um
  subconjunto do aggregate: `$match`, `$group` com `$sum`, `$sort`). A
  consulta é o pipeline `[{$group: {_id: "$category", quantidade: {$sum: 1}}},
  {$sort: {_id: 1}}]`. O parser normaliza `product_id`→`int`, `price`→`float`
  (rejeita NaN/infinito), textos→`str`, e reconstrói o dicionário na ordem
  `product_id, category, brand, price, title` (campos extras vão depois, na
  ordem original). O printer é `json.dumps` sem `sort_keys`, para preservar a
  ordem.
- **Alternativas consideradas:** (1) chave-valor (`category -> [ids]`);
  (2) família de colunas (Cassandra, partição por `category`); (3) MongoDB real
  com `pymongo`/`mongomock`.
- **Por que a escolha:** o produto já chega como objeto JSON auto-contido;
  documento é o mapeamento 1:1, sem esquema rígido (o parser preserva campos
  extras). Chave-valor exigiria manter um índice secundário à mão para cada
  consulta nova. Família de colunas precisa modelar a tabela pela consulta,
  e qualquer outra consulta vira outra tabela. MongoDB não pode ser instalado
  no container (sem rede, fora do `requirements.txt`), então o mini motor
  reproduz a semântica do `aggregate` e mantém a consulta declarativa.
  A propriedade de round-trip é provada com `hypothesis` (300 catálogos
  aleatórios com `product_id` como texto ou número, preço inteiro, float ou
  texto, campos embaralhados e textos Unicode), conferindo valores e ordem dos
  campos.
- **Limitações e riscos:** sem persistência, índices nem concorrência: tudo
  em memória e com varredura completa (O(n)). Suporta só os operadores
  usados. `product_id` como texto não numérico (ex.: "abc") é rejeitado.
- **O que mudaria em outro cenário:** com catálogo persistente e consultas
  variadas, usaria MongoDB com índice em `category`. Se a consulta dominante
  fosse sempre "produtos por categoria" em volume altíssimo de escrita,
  avaliaria Cassandra com `category` como chave de partição.

## RDD
- **Problema:** somar o `price` dos eventos `purchase` por usuário
  (6 de 50 usuários compraram na amostra) usando só a API de baixo nível.
- **Escolha:** `sparkContext.textFile` → `filter` (linhas vazias) → `map(json.loads)`
  → `filter(purchase)` → `map((int(user_id), price))` → `reduceByKey(add)` →
  `sortByKey()` → `collect()`. Formatação com `f"{x:.2f}"` no driver.
- **Alternativas consideradas:** (1) `groupByKey().mapValues(sum)`;
  (2) `spark.read.json` + `groupBy().sum()` (DataFrame); (3) `aggregateByKey`.
- **Por que a escolha:** `reduceByKey` combina as somas dentro de cada
  partição antes do shuffle (map-side combine), então trafega no máximo 1 par
  por usuário por partição. Com 50 usuários e 5 milhões de eventos isso troca
  ~500 mil pares por ~50×partições. `groupByKey` mandaria todos os preços pela
  rede. `user_id` é convertido para `int` antes de ordenar: como texto,
  "1000" < "999", e a ordem numérica pedida quebraria em outros dados. A soma
  e a formatação ficam em Python (`float` + `f"{:.2f}"`), a mesma regra de
  arredondamento das outras saídas. O `collect` é seguro porque o resultado
  tem no máximo 50 linhas. DataFrame não vale para este estágio, e o teste
  `test_rdd_nao_usa_dataframe` confere isso no código-fonte.
- **Limitações e riscos:** `json.loads` em Python, linha a linha, é mais lento
  que o leitor JSON nativo do Spark (as linhas passam pela serialização
  Python↔JVM). Sem schema, um evento malformado derruba o job.
- **O que mudaria em outro cenário:** com milhões de usuários, gravaria com
  `saveAsTextFile` em vez de `collect` e juntaria os `part-*` depois. Fora da
  restrição do exercício, usaria DataFrame pelo otimizador Catalyst.

## SQL
- **Problema:** receita por categoria juntando eventos e produtos por
  `product_id` (5 M eventos × 250 mil produtos em escala), filtrando
  `purchase`.
- **Escolha:** dois DataFrames lidos de Parquet e registrados como views
  temporárias (`events`, `products`), e a consulta escrita em SQL:
  `JOIN ... WHERE event_type = 'purchase' GROUP BY p.category ORDER BY
  p.category`. Inner join: categoria sem compra não aparece (não tem receita).
- **Alternativas consideradas:** (1) a mesma lógica com a API de DataFrame
  (`join().filter().groupBy().agg()`); (2) pandas/DuckDB lendo o Parquet.
- **Por que a escolha:** o requisito pede API estruturada + SQL, e o SQL deixa
  a regra de negócio legível para quem vem de BI (a mesma consulta roda no
  Athena na Parte B). O Parquet é colunar: o Spark lê só `product_id`,
  `event_type`, `price` e `category`. Em escala, o lado de produtos usa só 2
  colunas de 250 mil linhas. Se o tamanho estimado ficar abaixo do limite de
  broadcast (10 MB por padrão; o AQE reavalia em tempo de execução), o
  Catalyst usa broadcast hash join, sem shuffle dos 5 M eventos. Se não, cai
  em sort-merge join, sem mudar o código. Pandas
  resolveria a amostra, mas não escala além da memória de uma máquina.
- **Limitações e riscos:** `spark.sql.shuffle.partitions` foi reduzido para 4
  (adequado à amostra; em escala, eu deixaria o AQE ajustar). O resultado
  (≤ 5 linhas) é trazido com `collect` e gravado pelo Python, em vez de
  `coalesce(1).write.csv`, para controlar exatamente o formato das 2 casas e
  não deixar diretório `part-*`.
- **O que mudaria em outro cenário:** se a tabela de produtos crescesse além
  do limite de broadcast, eu particionaria/bucketizaria ambas por
  `product_id`. Se o resultado fosse grande, escreveria com o Spark e moveria
  o `part-*` para o nome pedido.

## ML
- **Problema:** prever `converteu` (compra) a partir de `price`,
  `price_ratio` e `user_bucket`, com configuração fixa para ser reproduzível.
- **Escolha:** pandas para ler o Parquet + `train_test_split(test_size=0.3,
  random_state=42, shuffle=True)` + `DecisionTreeClassifier(random_state=42)` +
  `accuracy_score`, arredondado com `round(x, 4)`.
  `event_type_idx` é excluída de propósito.
- **Alternativas consideradas:** Spark MLlib (`DecisionTreeClassifier` do
  `pyspark.ml`).
- **Por que a escolha:** o contrato fixa as funções do scikit-learn: o MLlib
  faria outro split e outra árvore, e a acurácia não bateria. `features.parquet`
  tem 60 linhas (6 KB) na amostra e 5 M × 6 colunas numéricas em escala
  (~240 MB em memória), o que cabe numa máquina. `event_type_idx` vale 2
  exatamente quando `converteu` = 1: usá-la seria vazamento do rótulo
  (acurácia ~100% sem aprender nada útil).
- **Limitações e riscos:** 18 linhas de teste na amostra: um acerto a mais ou
  a menos muda a acurácia em 5,6 pontos. Como só ~10% dos eventos são
  `purchase`, a acurácia é enganosa: prever sempre 0 já acerta ~90%.
  A árvore sem limite de profundidade tende a sobreajustar.
- **O que mudaria em outro cenário:** sem o contrato fixo, usaria validação
  cruzada estratificada, `max_depth` ajustado e métricas para classe rara
  (F1, AUC-PR). Com dados que não coubessem em memória, MLlib.

## NLP
- **Problema:** classificar 15 reviews (1.250.000 em escala)
  em pos/neg/neu por léxico fixo e contar tokens.
- **Escolha:** Python puro: `text.split()`, léxicos em `frozenset` (busca
  O(1)), contagem de positivos e negativos com repetição, empate (incluindo
  0×0) = `neu`. Comparação exata do token, sem mudar caixa nem tirar
  acentos/pontuação, porque o enunciado define token como separação por
  espaço.
- **Alternativas consideradas:** (1) Spark NLP / `pyspark.ml.feature.Tokenizer`;
  (2) NLTK/spaCy com lematização; (3) pandas `str.split`.
- **Por que a escolha:** o vocabulário de reviews do gerador tem 9 frases
  fixas, já em minúsculas e sem acento. Uma passada linear resolve, em 0,1 s.
  O `Tokenizer` do Spark converte para minúsculas e mudaria a regra; NLTK e
  spaCy não estão no `requirements.txt` nem podem ser baixados sem rede.
- **Limitações e riscos:** léxico não entende negação ("nao recomendo" é 1×1 =
  `neu`, embora seja negativo), ironia nem intensidade. "Excelente" com
  maiúscula não conta. Lê todas as reviews na memória para ordenar.
- **O que mudaria em outro cenário:** com textos reais, normalizaria (caixa,
  acentos), trataria negação na janela seguinte ao "nao" e avaliaria um
  modelo supervisionado treinado com o `rating`.

## DW
- **Problema:** gerar o top 5 de categorias por receita (3 categorias na
  amostra, 5 no domínio) com `rank` e desempate por nome.
- **Escolha:** Python puro: lê o CSV, ordena por `(-revenue, category)`,
  corta em 5 e numera com `enumerate(start=1)`. Ranking denso, sem lacunas:
  empate de receita recebe ranks diferentes, decididos pelo nome.
- **Alternativas consideradas:** (1) `ROW_NUMBER() OVER (ORDER BY revenue
  DESC, category)` em Spark SQL; (2) `RANK()` (empates com o mesmo rank).
- **Por que a escolha:** a entrada tem no máximo 5 linhas (domínio fixo de 5
  categorias): iniciar uma JVM (~5 s) para ordenar 5 linhas seria só custo.
  A ordenação por tupla é a tradução direta do `ROW_NUMBER` acima. `RANK()`
  produziria ranks repetidos, mas o contrato pede desempate por `category`,
  ou seja, posições únicas.
- **Limitações e riscos:** a receita é lida do CSV já arredondado em 2 casas.
  Duas categorias que diferem só na 3ª casa empatam e são desempatadas pelo
  nome (é o comportamento desejado, porque a correção compara o valor visível).
- **O que mudaria em outro cenário:** num DW real com milhares de categorias e
  período de tempo, faria o ranking com função de janela no banco, sobre a
  tabela fato agregada.

## visualização
- **Problema:** calcular a participação de cada categoria (`pct_share`) no
  total do arquivo de entrada para alimentar o dashboard.
- **Escolha:** Python puro: soma das receitas do arquivo,
  `pct = revenue / total * 100`, cada valor formatado com 2 casas. Total zero
  gera 0,00 em vez de divisão por zero.
- **Alternativas consideradas:** (1) pandas; (2) ajustar o arredondamento
  (maior resto) para a soma dar exatamente 100,00.
- **Por que a escolha:** a entrada tem no máximo 5 linhas. O contrato define
  `pct_share` por linha, e na amostra os valores arredondados somam 100,01
  (48,76 + 37,42 + 13,83): forçar 100,00 alteraria uma linha e divergiria do
  contrato. O denominador é a soma do **arquivo** (top 5), não a receita total
  de todas as categorias, conforme o enunciado.
- **Limitações e riscos:** a soma das porcentagens exibidas pode ser 99,99 ou
  100,01. Quando há mais de 5 categorias, a participação é relativa ao top 5,
  não ao total do marketplace, e o dashboard precisa deixar isso claro.
- **O que mudaria em outro cenário:** para um gráfico de pizza que precise
  fechar 100%, usaria o método do maior resto só na camada de exibição.

## pipeline integrado
- **Problema:** rodar todos os estágios a partir do diretório bruto e
  consolidar 7 indicadores em `pipeline_summary.json`.
- **Escolha:** um orquestrador em Python que chama a função `executar` de cada
  estágio na ordem de dependência (`sql → dw → viz`), gravando as saídas num
  diretório temporário. O resumo é montado **lendo os arquivos de saída**
  (como a correção encadeia os estágios). Uma única SparkSession é
  reaproveitada (`getOrCreate`) por stream, rdd e sql. A variável opcional
  `PIPELINE_INTERMEDIARIOS=<dir>` copia as saídas intermediárias, prontas para
  a API.
- **Alternativas consideradas:** (1) chamar `./run.sh` de cada estágio por
  subprocesso; (2) orquestrador (Airflow, Make); (3) passar os resultados em
  memória entre estágios.
- **Por que a escolha:** subprocessos iniciariam a JVM 3 vezes (~5 s cada): o
  pipeline leva 16 s com uma sessão, contra ~27 s somando stream, rdd e sql
  isolados. Airflow não cabe no container sem rede e é desproporcional a 9
  passos lineares. Ler os arquivos (em vez de usar objetos em memória) garante
  que o resumo é consistente com o que cada estágio grava de fato.
- **Limitações e riscos:** execução sequencial: um estágio que falha
  interrompe o pipeline (código 1) e não há retomada do ponto de falha.
  `top_category` vira `null` se não houver nenhuma compra.
- **O que mudaria em outro cenário:** com execuções agendadas e estágios
  longos, usaria um orquestrador com retentativas e retomada (Airflow, Step
  Functions) e rodaria em paralelo os estágios independentes (wordcount, nlp,
  nosql, ml).

## api
- **Problema:** servir os resultados (≤ 5 categorias, 1 resumo) por HTTP,
  somente leitura, com respostas JSON ordenadas, 404/405 em JSON, atendendo
  clientes concorrentes, pronto em até 30 s, sem rede.
- **Escolha:** `http.server.ThreadingHTTPServer` da biblioteca padrão (uma
  thread por conexão, `daemon_threads`, HTTP/1.1 keep-alive). Os 4 arquivos
  são lidos e validados **uma vez** na inicialização. As respostas ficam em
  estruturas imutáveis, então as threads só leem e não precisam de lock.
  Roteamento manual: `do_GET` para as rotas e um `__getattr__` que responde
  405 a qualquer outro verbo (POST, PUT, DELETE, PATCH, HEAD, verbos
  desconhecidos) em rotas existentes e 404 em rotas inexistentes. URL com
  acento é decodificada (`unquote`). SIGTERM encerra com código 0.
- **Alternativas consideradas:** (1) Flask; (2) FastAPI + Uvicorn;
  (3) `asyncio` puro.
- **Por que a escolha:** Flask e FastAPI não estão no `requirements.txt`, e o
  container da correção não tem rede para instalá-los. A stdlib não acrescenta
  nenhuma dependência e sobe em ~0,1 s (o limite é 30 s). Com 5 rotas GET e
  dados de poucos KB em memória, um framework daria validação e documentação
  automática que não usamos. O teste `test_requisicoes_concorrentes` faz 100
  requisições com 20 clientes simultâneos enquanto uma conexão fica parada, e
  todas respondem.
- **Limitações e riscos:** uma thread por conexão não escala para milhares de
  conexões simultâneas. O `http.server` não é recomendado para exposição
  pública (sem TLS, sem limites de taxa). Os dados não são recarregados se os
  arquivos mudarem: é preciso reiniciar.
- **O que mudaria em outro cenário:** em produção, eu usaria FastAPI atrás de
  um servidor ASGI com vários workers e um proxy reverso com TLS, e leria os
  dados de um banco/Athena em vez de arquivos locais.

---

## Nuvem (AWS)
Uma entrada para cada decisão abaixo, com os mesmos campos:
- Alternativa ao recurso bloqueado para criar o bucket
- Definição e propósito de cada camada (`raw`, `silver`, `gold`)
- Regras de validação da silver e tratamento dos rejeitados
- Escolha das tabelas gold
- Tipo e número de workers do job
- Organização física dos dados comparada no Athena

### Bucket sem `aws_s3_bucket`
- **Problema:** criar um bucket privado, removido e esvaziado no `destroy`, numa conta em que a SCP do Learner Lab nega `s3:GetAccelerateConfiguration`, leitura que o `aws_s3_bucket` do provider 5.31.0 faz logo após criar.
- **Escolha:** `aws_cloudformation_stack` com um template `AWS::S3::Bucket` (Block Public Access, `BucketOwnerEnforced`, SSE-S3) e um `terraform_data` cujo provisioner de destroy roda `aws s3 rm --recursive` antes do stack ser apagado.
- **Alternativas consideradas:** `awscc_s3_bucket` (Cloud Control); `aws s3api create-bucket` em `local-exec`; Lambda custom resource para esvaziar.
- **Por que a escolha:** usa só o provider exigido; o bucket continua sendo um recurso com estado e outputs (nome, ARN), então Glue, crawler e Athena dependem dele pelo grafo do Terraform. O `local-exec` puro não deixaria o Terraform saber que o bucket existe.
- **Limitações e riscos:** o esvaziamento depende do AWS CLI e de credenciais válidas no momento do `destroy`; se o CloudFormation também for restringido no Lab, cai-se no plano B (`local-exec`).
- **O que mudaria em outro cenário:** numa conta sem a SCP, `aws_s3_bucket` com `force_destroy = true` e os recursos `aws_s3_bucket_*` separados.

### Camadas `raw`, `silver`, `gold` (e quarentena)
- **Problema:** separar "o que chegou" de "o que é confiável" e de "o que o negócio consulta", com 5 milhões de eventos hoje e 1 TB por base no cenário de custo.
- **Escolha:** raw = arquivos do gerador sem alteração em `raw/<base>/<formato>/`; silver = Parquet tipado/validado, eventos particionados por `ano`/`mes`; quarentena com motivo; gold = agregados por categoria.
- **Alternativas consideradas:** pular a raw e escrever direto em Parquet; uma camada única com flag de validade em vez de quarentena separada.
- **Por que a escolha:** a raw imutável permite reprocessar quando uma regra muda (o gerador é determinístico, mas uma fonte real não é). Uma pasta por formato evita que a tabela JSON do Athena leia o Parquet do mesmo dataset. A silver em Parquet reduz os eventos de 12,9 MB para 2,5 MB (medido em 100 mil eventos) e permite poda de partições. A gold tem KB, então cada consulta do painel paga o mínimo do Athena.
- **Limitações e riscos:** a raw em JSON sem compressão é o maior custo de armazenamento no cenário de 1 TB (seção 2.3 de `nuvem.md`); o job reprocessa tudo a cada execução.
- **O que mudaria em outro cenário:** com chegada diária, raw particionada por data de ingestão e job incremental (bookmarks).

### Regras de validação da silver e quarentena
- **Problema:** os dados do gerador são limpos, mas o job precisa estar preparado para tipos errados, nulos, duplicatas, `event_type` desconhecido e preços inválidos, sem perder registros em silêncio.
- **Escolha:** leitura com todos os campos como texto (`PERMISSIVE` + coluna de registro corrompido), regras em ordem de prioridade com um único `motivo` por registro, integridade referencial com produtos e deduplicação por chave mantendo a 1ª ocorrência válida. Detalhes em `aws-lab/REGRAS_SILVER.md`.
- **Alternativas consideradas:** ler já tipado (o Spark transforma `"abc"` em `null` e o erro vira "campo nulo"); descartar inválidos (`DROPMALFORMED`); acumular todos os motivos num array.
- **Por que a escolha:** um motivo por registro faz o relatório somar exatamente o total lido (testado); guardar o valor original permite corrigir e reprocessar. A checagem de produto inexistente deixa visível o que o inner join do estágio `sql` descartaria sem aviso. Testado com um conjunto sujo de 25 eventos, 9 produtos e 10 reviews, um caso por regra.
- **Limitações e riscos:** um registro com dois problemas mostra só o primeiro; a deduplicação usa janela por `event_id` (shuffle de toda a base), o passo mais caro do job; não há regra de coerência entre preço do evento e preço do catálogo.
- **O que mudaria em outro cenário:** com volume muito maior, deduplicar só contra a janela recente (por exemplo, a partição do dia) e adotar uma ferramenta de qualidade declarativa (Glue Data Quality/Deequ).

### Tabelas gold
- **Problema:** entregar tabelas de negócio prontas para consulta; uma delas obrigatoriamente a receita por categoria com a regra do estágio `sql`.
- **Escolha:** `receita_por_categoria` (category, revenue) e `funil_por_categoria` (views, add_to_cart, purchases, taxas de carrinho e conversão, ticket médio).
- **Alternativas consideradas:** receita por usuário (só 50 usuários no gerador, pouco a explorar e repete o estágio `rdd`); avaliação média por categoria (reviews do gerador têm nota coerente com o texto por construção, pouca informação nova).
- **Por que a escolha:** a receita é validada contra a Parte A (teste na amostra e `rodar_local.sh` com 100 mil eventos: iguais nas 5 categorias). O funil responde "onde a categoria perde o cliente": em 100 mil eventos a conversão vai de 15,64% (livros) a 16,88% (eletrônicos) com tráfego parecido, uma diferença que a receita sozinha não mostra.
- **Limitações e riscos:** o funil conta eventos, não sessões (o gerador não liga view → carrinho → compra do mesmo usuário), então a taxa é uma razão de volumes, não uma conversão por cliente; categoria sem views fica com taxa nula.
- **O que mudaria em outro cenário:** com sessão/usuário confiável, funil por coorte de usuários e por mês.

### Tipo e número de workers do Glue Job
- **Problema:** processar ≈ 0,83 GB de JSON (5 milhões de eventos, 250 mil produtos, 1,25 milhão de reviews) ao menor custo.
- **Escolha:** 2 × `G.1X` (2 DPU), timeout de 30 min e `max_retries = 0`.
- **Alternativas consideradas:** 10 × G.1X (padrão do console); `G.2X`.
- **Por que a escolha:** 2 é o mínimo do Glue 4.0, e 32 GB de memória sobram para menos de 1 GB de entrada (a silver de eventos fica em ≈ 125 MB). O custo é DPU × tempo, e mais workers somam a partida de cada executor sem reduzir o tempo fixo de início. `G.2X` só se justificaria com spill de memória no shuffle da deduplicação.
- **Limitações e riscos:** o tempo real precisa ser medido no Lab (tabela da seção 2.1 de `nuvem.md`); se houver spill, o tempo cresce.
- **O que mudaria em outro cenário:** a 1 TB por base, 40 a 60 G.1X ou auto scaling: o custo em DPU-hora quase não muda, mas o tempo cai de ≈ 29 h para ≈ 1 h a 1,5 h.

### Organização física comparada no Athena
- **Problema:** mostrar como formato e partição mudam o volume escaneado (e o custo) da mesma tabela.
- **Escolha:** `raw_events` (JSON Lines, sem partição) contra `silver_events` (Parquet + Snappy, particionado por `ano`/`mes` com projeção de partições), com dois pares de consultas: filtro de um mês e soma de uma coluna sem filtro.
- **Alternativas consideradas:** Parquet particionado contra Parquet não particionado (isola só a partição); particionar por `event_type`.
- **Por que a escolha:** a comparação mostra os dois efeitos (formato colunar e poda de partições) e corresponde à decisão real do pipeline (raw vs. silver). `ts` cobre ≈ 9,5 anos (passo de 60 s), então ano/mês poda bem; `event_type` tem só 3 valores e 60% dos eventos são `view`, uma poda fraca. A projeção dispensa `MSCK REPAIR` e crawler para a silver.
- **Limitações e riscos:** com 5 milhões de eventos cada mês tem ≈ 1,1 MB, arquivos pequenos para o Athena; na escala do enunciado, particionar só por ano seria mais eficiente.
- **O que mudaria em outro cenário:** a 1 TB (≈ 1,75 GB/mês) manteria ano/mês e limitaria o tamanho dos arquivos (`maxRecordsPerFile`); com consultas por categoria, adicionaria ordenação por `product_id` para melhorar o min/max do Parquet.
