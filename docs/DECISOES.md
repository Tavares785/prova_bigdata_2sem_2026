# Decisões técnicas

Fatos dos dados usados como base para as decisões (medidos com o gerador, seed 42):

| Fato | Amostra | Escala |
|---|---|---|
| Eventos | 60 | 5.000.000 |
| Produtos | 10 | 250.000 |
| Reviews | 15 | 1.250.000 |
| Usuários distintos (faixa fixa) | ≤ 50 | 50 (user_id 1000–1049) |
| Categorias | 5 | 5 |
| Tipos de evento (pesos do funil) | view 6 : add_to_cart 3 : purchase 1 | idem |
| Preço do catálogo | R$ 10 a R$ 500, 2 casas | idem |

Duas consequências guiam quase todas as escolhas: (1) as **chaves de agrupamento
têm cardinalidade minúscula** (5 categorias, 3 tipos, 50 usuários), então todo
resultado agregado cabe na memória do driver e pode ser escrito como arquivo único
sem risco; (2) **valores monetários com 2 casas** permitem somas exatas em
decimal, eliminando a variação de arredondamento que somas de `float` em paralelo
produzem.

---

## Ambiente (Dockerfile)
- **Problema:** a correção constrói a imagem e roda `./run.sh` sem rede, com Python 3.10 + JDK 17.
- **Escolha:** `python:3.10-slim-bookworm` + `openjdk-17-jre-headless` (apt) + `procps` + `pip install -r requirements.txt`. `JAVA_HOME` aponta para um link estável `/opt/java` (funciona em amd64 e arm64). O `Dockerfile` também normaliza para LF e dá `chmod +x` em todo `*.sh`.
- **Alternativas consideradas:** (a) `eclipse-temurin:17` + instalar Python 3.10 (Python viria de PPA/compilação, build mais longo e frágil); (b) imagem `apache/spark-py` (traz Spark próprio, versão de Python diferente da pedida e duplicaria o PySpark do requirements).
- **Por que a escolha:** a imagem oficial do Python garante exatamente 3.10; o Debian bookworm tem JDK 17 no repositório oficial; o `pyspark==3.5.1` do pip já traz os JARs do Spark, então não é preciso baixar nada em tempo de execução. Só o JRE (sem compilador) basta para rodar Spark.
- **Limitações e riscos:** a imagem fica grande (~1 GB, a maior parte é PySpark e JRE). A instalação do apt não é fixada por versão de pacote (a tag do Debian fixa a série 17).
- **O que mudaria em outro cenário:** em produção, faria build multi-stage e fixaria a imagem base por digest.

## wordcount
- **Problema:** contar palavras de `titles.txt` (1 título por produto: 10 linhas na amostra, 250 mil em escala) seguindo o paradigma MapReduce.
- **Escolha:** MapReduce implementado em Python com as fases explícitas em funções separadas: `input_splits` → `mapper` → `combiner` → `partitioner` + `shuffle_and_sort` → `reducer`. Os map tasks rodam em paralelo num `ProcessPoolExecutor` (4 mappers, 3 reducers), e o particionamento usa `crc32(chave) % R`.
- **Alternativas consideradas:** (a) `Counter(texto.split())`: correto, mas não mostra nenhuma etapa do paradigma; (b) Hadoop Streaming com `mapper.py`/`reducer.py`: exigiria um Hadoop instalado no container, sem ganho para 10 linhas; (c) Spark RDD `flatMap/reduceByKey`: o RDD já é avaliado no estágio rdd e esconde o shuffle dentro do `reduceByKey`.
- **Por que a escolha:** cada etapa do Hadoop fica visível e testável isoladamente. O `combiner` reproduz a otimização real do Hadoop (soma local antes do shuffle): com o vocabulário controlado dos títulos (5 adjetivos × 8 substantivos × 5 marcas = 18 palavras distintas), ele reduz os pares que atravessam o shuffle de 3 por título para no máximo 18 por mapper. Usei `crc32` em vez de `hash()` porque o `hash` de strings do Python muda entre processos (PYTHONHASHSEED), e o mesmo termo precisa ir sempre ao mesmo reducer.
- **Limitações e riscos:** roda numa máquina só e o shuffle é em memória, sem tolerância a falhas nem localidade de dados (o que o HDFS + YARN dariam).
- **O que mudaria em outro cenário:** com arquivos de GB/TB em várias máquinas, usaria Spark ou Hadoop de fato, mantendo as mesmas funções `mapper`/`reducer`.

## stream
- **Problema:** contar eventos por `event_type` consumindo `events.jsonl` como fluxo, e entregar o total acumulado.
- **Escolha:** Spark Structured Streaming. O arquivo é fatiado em arquivos de 20 linhas num diretório de chegada; `readStream.json` com `maxFilesPerTrigger=1` processa um arquivo por micro-lote (3 na amostra); `groupBy("event_type").count()` com `outputMode("complete")` mantém o estado entre micro-lotes no checkpoint; `trigger(availableNow=True)` consome tudo e encerra; o resultado é lido do memory sink.
- **Alternativas consideradas:** (a) Kafka + Spark: o tópico seria a fonte natural do fluxo, mas exige um broker (Zookeeper/KRaft) dentro do container sem rede, com muito mais pontos de falha para 60 eventos; (b) gerador Python linha a linha com contador: é iteração, não uma ferramenta de streaming com estado e checkpoint; (c) `trigger(once=True)`: processaria tudo num único lote, o que é um lote disfarçado.
- **Por que a escolha:** é a mesma API que leria de Kafka (bastaria trocar `.json(dir)` por `.format("kafka")`); o estado acumulado e o checkpoint são exatamente o que o requisito pede ("resultado acumulado depois de consumir todo o arquivo"); `availableNow` + `maxFilesPerTrigger` garante vários micro-lotes de verdade e terminação determinística.
- **Limitações e riscos:** a fonte de arquivos não tem semântica de offset/replay de um broker; subir a JVM leva alguns segundos (o lote em si é desprezível na amostra).
- **O que mudaria em outro cenário:** com eventos chegando continuamente de vários produtores, Kafka (ou Amazon Kinesis/MSK na AWS) como fonte e `trigger(processingTime=...)` com watermark por `ts`.

## NoSQL
- **Problema:** consultar o catálogo (array JSON de produtos com 5 campos) e contar produtos por categoria, com parser/printer idempotentes.
- **Escolha:** modelo de **documentos**: classe `DocumentCollection` com índice primário por `product_id`, índice secundário por `category` e um pipeline de agregação no estilo MongoDB (`$match`, `$group` com `$sum`, `$sort`). A contagem é `aggregate([{"$group": {"_id": "$category", "quantidade": {"$sum": 1}}}, {"$sort": {"_id": 1}}])`. O round-trip é provado com testes baseados em propriedades (hypothesis, 300 catálogos aleatórios, incluindo `product_id`/`price` como texto).
- **Alternativas consideradas:** (a) chave-valor (`product_id → JSON`): bom para buscar um produto, mas a contagem por categoria exigiria varrer e desserializar todos os valores fora do banco; (b) colunar (Cassandra), com a categoria como partition key: contagem barata, mas o modelo é orientado à consulta e cada nova consulta exige nova tabela; (c) MongoDB/TinyDB reais: não estão no `requirements.txt` e o container não tem rede para instalar.
- **Por que a escolha:** cada produto é uma entidade autocontida, lida inteira (página de produto) e de esquema semiestruturado (um produto de moda pode ganhar `tamanho`, um livro `isbn`). Esse é o caso de uso de banco de documentos. A agregação roda "dentro" da coleção, como num banco real.
- **Limitações e riscos:** é em memória e de um processo, sem persistência, replicação ou sharding; o pipeline implementa só os operadores usados.
- **O que mudaria em outro cenário:** em produção, MongoDB/DynamoDB com o mesmo modelo de documento; com milhões de produtos e consulta por categoria frequente, um índice por `category` no banco (já previsto na classe).

## RDD
- **Problema:** receita por usuário (soma do `price` das compras), só para quem comprou, ordenada por `user_id` numérico.
- **Escolha:** `sc.textFile → filter(linhas não vazias) → map(json.loads) → filter(purchase) → map((user_id int, Decimal(price))) → reduceByKey(add) → sortByKey → collect`.
- **Alternativas consideradas:** (a) `groupByKey().mapValues(sum)`: leva todos os preços de cada usuário pelo shuffle; (b) DataFrame `groupBy().sum()`: é a API estruturada, vetada no estágio; (c) somar `float`.
- **Por que a escolha:** `reduceByKey` faz a combinação parcial em cada partição antes do shuffle: com só 50 usuários, cada partição envia no máximo 50 pares, e não um por compra (~500 mil compras em escala). O `user_id` é convertido para `int` antes do `sortByKey`, garantindo ordem numérica. A soma em `Decimal` é exata para preços com 2 casas e não depende da ordem em que o Spark combina as partições (com `float`, `0.1+0.2` em ordens diferentes pode mudar a última casa).
- **Limitações e riscos:** `json.loads` em Python é mais lento que o leitor JSON da JVM; `Decimal` em Python é mais lento que `float`. `collect` só é seguro porque o resultado tem no máximo 50 linhas.
- **O que mudaria em outro cenário:** com milhões de usuários, gravaria com `saveAsTextFile` e juntaria os `part-*` fora do driver, em vez de `collect`.

## SQL
- **Problema:** receita por categoria juntando `events.parquet` e `products.parquet` por `product_id`.
- **Escolha:** `spark.read.parquet` dos dois arquivos → `createOrReplaceTempView` → uma consulta SQL com `JOIN`, `WHERE event_type = 'purchase'`, `GROUP BY category` e `SUM(CAST(price AS DECIMAL(18,2)))`.
- **Alternativas consideradas:** (a) API de DataFrame (`join().groupBy().agg()`): mesmo plano físico, mas o requisito pede a agregação em SQL; (b) pandas `merge` + `groupby`: não é Spark; (c) ler os JSON em vez dos Parquet.
- **Por que a escolha:** Parquet é colunar: a consulta só lê `product_id`, `event_type` e `price` de eventos e `product_id`/`category` de produtos. O Catalyst empurra o filtro de `purchase` para antes do join e, como a tabela de produtos é pequena, escolhe broadcast join (sem shuffle da tabela grande). `DECIMAL(18,2)` dá soma exata (comporta até 10¹⁶ reais).
- **Limitações e riscos:** inner join descarta compras de produtos que não existem no catálogo (é a regra pedida; na nuvem esses casos vão para a quarentena com motivo); categoria sem nenhuma compra não aparece.
- **O que mudaria em outro cenário:** se o catálogo crescesse além do limite de broadcast (10 MB por padrão), o join viraria sort-merge; nesse caso particionaria os eventos por `product_id`.

## ML
- **Problema:** prever `converteu` com a configuração fixada (features `price`, `price_ratio`, `user_bucket`; árvore de decisão; split 70/30 com seed 42).
- **Escolha:** pandas para ler o Parquet + scikit-learn exatamente como especificado; acurácia com `round(x, 4)`.
- **Alternativas consideradas:** Spark MLlib (`DecisionTreeClassifier` do Spark): o split e a árvore são diferentes dos do sklearn, então o resultado não seria reproduzível contra o especificado.
- **Por que a escolha:** a configuração é exigida para reprodutibilidade; o dataset de features cabe na memória (60 linhas; 5 milhões × 6 colunas ≈ 240 MB em escala).
- **Limitações e riscos:** a análise crítica está em `docs/analise.md`. As features escolhidas praticamente não carregam informação sobre conversão (o tipo de evento é sorteado independentemente do preço e do usuário no gerador), e `event_type_idx` não pode entrar porque é o próprio rótulo codificado.
- **O que mudaria em outro cenário:** com dados reais, features de sessão (nº de views antes, tempo desde o último evento) e métricas para classe desbalanceada (F1, AUC-PR), já que só ~10% dos eventos são compras.

## NLP
- **Problema:** classificar o sentimento de cada review com o léxico dado e contar tokens.
- **Escolha:** Python puro: `text.split()` como tokenizador, léxicos em `frozenset` (consulta O(1)), comparação das contagens positiva × negativa.
- **Alternativas consideradas:** (a) Spark com UDF: 15 reviews na amostra; a JVM levaria mais tempo para subir do que o processamento; (b) NLTK/spaCy: não estão no ambiente e mudariam a tokenização exigida.
- **Por que a escolha:** a regra é fechada (léxico e tokenização definidos); uma passada linear, sem dependências.
- **Limitações e riscos:** o léxico não trata negação ("nao recomendo" conta +1 negativo e +1 positivo e dá empate/neutro), intensidade, sinônimos, acentos ou erros de digitação. Ver `docs/analise.md`.
- **O que mudaria em outro cenário:** com 1,25 milhão de reviews em escala, a mesma função rodaria em `mapPartitions` no Spark; com dados reais, um modelo treinado com o `rating` como rótulo fraco.

## DW
- **Problema:** ranquear as categorias por receita (top 5, desempate por nome).
- **Escolha:** leitura com `csv.DictReader`, receita como `Decimal`, ordenação por `(-receita, categoria)` e `enumerate` a partir de 1.
- **Alternativas consideradas:** `DENSE_RANK()` em Spark SQL: empates teriam o mesmo rank, mas o contrato pede ranks sequenciais com desempate por nome (equivale a `ROW_NUMBER() OVER (ORDER BY revenue DESC, category ASC)`); subir Spark para ordenar 5 linhas.
- **Por que a escolha:** a entrada tem no máximo 5 linhas; comparar `Decimal` lido do texto evita que `"10.10"` e `"10.1"` sejam vistos como diferentes por erro de `float`.
- **Limitações e riscos:** carrega tudo na memória (irrelevante para dezenas de categorias).
- **O que mudaria em outro cenário:** num DW real, a consulta de ranking rodaria sobre a tabela fato (ver `docs/modelo-dimensional.sql`).

## visualização
- **Problema:** calcular a participação percentual de cada categoria do top 5 para o dashboard, e gerar gráficos.
- **Escolha:** `pct_share = revenue / soma × 100` com `float` e `f"{x:.2f}"` (como o contrato especifica); gráficos com matplotlib a partir das saídas dos estágios, com script versionado (`scripts/gerar_graficos.py`).
- **Alternativas consideradas:** calcular o percentual em `Decimal`; ferramentas de BI (Power BI, QuickSight) para os gráficos.
- **Por que a escolha:** o contrato define o arredondamento como `f"{x:.2f}"` sobre o valor; o script de gráficos torna as imagens reproduzíveis a partir dos CSVs, enquanto um BI exigiria passos manuais.
- **Limitações e riscos:** a soma dos percentuais arredondados pode dar 99,99 ou 100,01.
- **O que mudaria em outro cenário:** com consumidores de negócio, um dashboard interativo (QuickSight sobre o Athena) lendo a gold.

## pipeline integrado
- **Problema:** executar os estágios em sequência e consolidar um resumo.
- **Escolha:** o estágio chama as mesmas funções `run()` usadas pelo `run.sh`, gravando cada saída num diretório temporário, e monta o resumo **lendo os arquivos gerados**. Uma única `SparkSession` é reutilizada por stream, rdd e sql.
- **Alternativas consideradas:** (a) chamar `./run.sh` em subprocessos: subiria 3 JVMs; (b) orquestrador (Airflow, Step Functions): excessivo para 9 passos locais e indisponível sem rede; (c) passar objetos em memória entre estágios.
- **Por que a escolha:** reaproveitar as funções evita duplicar regra de negócio; ler os arquivos garante que o resumo reflete exatamente o que cada estágio entrega (o mesmo contrato que a correção verifica).
- **Limitações e riscos:** execução sequencial: se um estágio falha, o pipeline inteiro falha (o que é desejável para um resumo consistente).
- **O que mudaria em outro cenário:** em produção, cada estágio seria uma tarefa de um DAG com retentativa e paralelismo entre ramos independentes (nlp/ml não dependem de sql).

## api
- **Problema:** servir os resultados por HTTP, com requisições concorrentes, sem rede para instalar pacotes e pronto em até 30 s.
- **Escolha:** `http.server.ThreadingHTTPServer` da biblioteca padrão, uma thread por conexão (`daemon_threads`), dados carregados na inicialização em estruturas imutáveis; roteamento explícito com 404/405 em JSON; `SIGTERM` encerra limpo.
- **Alternativas consideradas:** (a) Flask/FastAPI + uvicorn: roteamento e validação prontos, mas não estão no `requirements.txt` e o ambiente de correção não tem rede para instalá-los; adicioná-los mudaria o ambiente exigido; (b) `HTTPServer` simples: atende uma requisição por vez, o que viola o requisito de concorrência; (c) `asyncio` puro: mais código de protocolo HTTP para escrever à mão.
- **Por que a escolha:** zero dependências, inicializa em menos de 1 s (sem Spark); como os dados são lidos uma vez e nunca alterados, as threads não precisam de lock. Testado com 100 requisições de 20 clientes simultâneos.
- **Limitações e riscos:** `http.server` não é recomendado para exposição direta na internet (sem TLS, sem limite de conexões); threads em Python dividem o GIL (aceitável porque o trabalho é I/O e serialização de respostas pequenas).
- **O que mudaria em outro cenário:** em produção, FastAPI atrás de um proxy (Nginx/ALB) ou API Gateway + Lambda lendo a gold no S3.

---

## Nuvem (AWS)

### Alternativa ao recurso bloqueado para criar o bucket
- **Problema:** `aws_s3_bucket` é bloqueado por SCP no Learner Lab, e o bucket precisa ser privado e removido (com o conteúdo) no destroy.
- **Escolha:** `aws_cloudformation_stack` com um recurso `AWS::S3::Bucket` (bloqueio de acesso público, `BucketOwnerEnforced`, SSE-S3) e um `terraform_data` com provisioner `local-exec` de destroy que roda `aws s3 rm --recursive` antes de a stack ser apagada.
- **Alternativas consideradas:** (a) provider `awscc` (`awscc_s3_bucket`, Cloud Control API): outro provider para manter, e também não esvazia o bucket; (b) criar o bucket com AWS CLI fora do Terraform: o bucket sairia do estado e o `destroy` não o removeria; (c) `null_resource` com `aws s3 mb`/`rb --force`: funciona, mas o bucket não fica descrito declarativamente (sem drift detection).
- **Por que a escolha:** o bucket continua declarativo e versionado; o Terraform gerencia a stack (plan mostra as mudanças) e o CloudFormation cria o bucket com as permissões da sessão. O `terraform_data` resolve a única lacuna (CloudFormation não apaga bucket com objetos). A ordem de destroy é garantida pela dependência.
- **Limitações e riscos:** o esvaziamento depende do AWS CLI instalado na máquina que roda o `terraform destroy`; mudanças de propriedades do bucket passam por update de stack (mais lento).
- **O que mudaria em outro cenário:** numa conta sem a SCP, `aws_s3_bucket` com `force_destroy = true`.

### Definição e propósito de cada camada
- **Problema:** separar dado bruto, dado confiável e dado de negócio.
- **Escolha:** `raw/` = cópia byte a byte do dataset gerado (imutável, base para reprocessar e auditar); `silver/` = Parquet tipado e validado, uma tabela por entidade, mais `quarentena/` com motivo; `gold/` = agregados de negócio prontos para consulta e catalogados pelo crawler.
- **Alternativas consideradas:** duas camadas (raw → tabelas finais), sem silver.
- **Por que a escolha:** a silver isola a limpeza; as gold leem dado já validado, e uma nova tabela gold não precisa repetir as regras. Se uma regra mudar, reprocessa-se a partir da raw, que nunca é alterada.
- **Limitações e riscos:** três cópias do dado ocupam mais armazenamento (a silver em Parquet é bem menor que a raw em JSON).
- **O que mudaria em outro cenário:** com atualizações e exclusões (ex.: LGPD), usaria um formato de tabela transacional (Iceberg/Delta) na silver.

### Regras de validação da silver e tratamento dos rejeitados
- **Problema:** garantir tipos, nulos, unicidade e domínio, sem perder rastro dos rejeitados.
- **Escolha:** leitura com tudo como texto, `cast` para o tipo final, todas as regras avaliadas, motivos acumulados numa coluna, deduplicação só entre válidos, quarentena com o registro original. Detalhes em `aws-lab/REGRAS_SILVER.md`.
- **Alternativas consideradas:** (a) ler com o schema tipado: o Spark trocaria valores inválidos por `null` sem avisar; (b) `dropDuplicates` direto: escolhe o registro mantido de forma não determinística; (c) descartar inválidos.
- **Por que a escolha:** separa "nulo" de "tipo inválido", é determinístico (desempate por `ts` e ordem de chegada) e auditável: cada rejeitado pode ser corrigido e reprocessado.
- **Limitações e riscos:** a janela de deduplicação usa um shuffle por `event_id` (custo de ordenar 5 milhões de chaves); o teto de preço (R$ 100 mil) é uma regra de negócio assumida.
- **O que mudaria em outro cenário:** regras declarativas com Glue Data Quality (DQDL) ou Great Expectations, com alerta quando a quarentena passar de um limite.

### Escolha das tabelas gold
- **Problema:** entregar tabelas que respondam perguntas de negócio.
- **Escolha:** `receita_por_categoria` (mesma regra do estágio sql, mais nº de compras e compradores distintos), `funil_por_categoria` (views, carrinhos, compras e taxas de conversão) e `receita_mensal` (série por ano/mês/categoria, particionada por ano).
- **Alternativas consideradas:** receita por usuário (só 50 usuários, pouco valor analítico); tabela única desnormalizada (o analista teria de reagregar 5 milhões de linhas a cada consulta).
- **Por que a escolha:** cobrem as 3 perguntas centrais do marketplace: quanto vendo, onde perco o cliente no funil e como a receita evolui. São pequenas (dezenas a centenas de linhas), então cada consulta no Athena escaneia KB, não GB.
- **Limitações e riscos:** agregados pré-calculados não respondem perguntas não previstas (para isso existe a silver).
- **O que mudaria em outro cenário:** com mais dimensões (região, canal), um modelo estrela na gold (ver `docs/modelo-dimensional.md`).

### Tipo e número de workers do job
- **Problema:** processar 5 milhões de eventos (938 MiB na raw, 624 MiB de JSON de eventos) no menor custo, dentro do limite do Learner Lab.
- **Escolha:** `G.1X` (4 vCPU, 16 GB, 1 DPU) × 4 workers. A conta e as medições estão em `aws-lab/nuvem.md`.
- **Alternativas consideradas:** `G.2X` (dobra memória e custo por worker, desnecessário: nenhum estágio guarda estado grande); 10 workers (padrão do console); Python Shell job (1 DPU, sem Spark, não paraleliza).
- **Por que a escolha:** medido no Lab: 138 s e 553 DPU-segundos (US$ 0,068) para os 5 milhões de eventos, dos quais só 88 s de Spark (o resto é partida). Os ~800 MiB de JSON viram ~7 splits, que 12 núcleos (3 executores) processam numa onda só; mais workers pagariam DPUs ociosos durante a mesma partida. Não há estado grande em memória (join broadcast), então G.1X basta.
- **Limitações e riscos:** o Learner Lab pode limitar o nº de workers concorrentes; um JSON único não comprimido é lido por splits, mas a leitura de JSON é custosa em CPU.
- **O que mudaria em outro cenário:** com 1 TB, auto scaling de workers do Glue 4.0 e entrada já particionada/comprimida.

### Organização física comparada no Athena
- **Problema:** mostrar o efeito do formato e do particionamento no custo e no tempo de consulta.
- **Escolha:** a mesma tabela de eventos em duas organizações: (A) `raw` em JSON Lines, um arquivo, sem partição; (B) `silver` em Parquet (Snappy), particionada por `event_type`. Mesma consulta (receita de compras por produto), comparando bytes escaneados e tempo no Athena.
- **Alternativas consideradas:** particionar por data (5 milhões de minutos ≈ 3.470 dias, o que daria milhares de arquivos pequenos, ruim para o Athena); comparar Parquet com e sem partição apenas.
- **Por que a escolha:** `event_type` tem 3 valores e as consultas de receita filtram `purchase`, então o pruning de partição lê ~10% dos dados; o Parquet lê só as colunas usadas e comprime. Os números estão em `aws-lab/nuvem.md`.
- **Limitações e riscos:** partição por uma coluna de baixa cardinalidade não ajuda consultas que não filtram por ela.
- **O que mudaria em outro cenário:** com consultas por período, particionar por `year/month` do evento.
