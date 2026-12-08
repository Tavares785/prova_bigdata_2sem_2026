# Design: Prova Final de Big Data (MercadoFacil)

Rastreia `requirements.md`. Os fatos da seção 1 foram verificados nesta máquina durante a Fase 2; a data de cada evidência é registrada em `PROGRESSO.md`. Itens marcados **[A VALIDAR]** dependem de execução futura.

## 1. Fatos verificados no ambiente

| Fato | Resultado | Impacto |
|---|---|---|
| Git | Repositório inicializado (`git init`), sem commits | RG-03 |
| Disco | C: com 46,7 GB livres | Cabe o dataset em escala |
| Estimativa de tamanho (5 M eventos) | Extrapolada da amostra: `events.jsonl` ≈ 130 B/evento → ~650 MB. Reviews ≈ 1,25 M × ~120 B → ~150 MB. Parquet comprime mais que a amostra sugere. Estimativa total ≈ 1,5 a 2 GB. **É extrapolação, a medição real será feita com `--volume` pequeno** | RG-06 |
| Docker daemon | Ativo: 29.4.3 Docker Desktop, 8 CPUs, **3,96 GB de RAM** para a VM | Spark local com `driver.memory` ≤ 1,5 GB; escala completa não roda no container local |
| Rede no build | Container acessa `pypi.org` (HTTP 200) e `apt` | Build funciona aqui. Em tempo de execução não há rede (RI-04) |
| Imagem `python:3.10-slim` | Hoje é Debian 13 (trixie), `openjdk-17-jre-headless` **não tem candidato** | Usar `python:3.10-slim-bookworm`, onde o candidato é `17.0.21.1+2-1~deb12u1` |
| Python local | 3.11.9, sem pandas | Geração de dados e testes só no container |
| Spark no container | `pyspark==3.5.1` + JDK 17 em bookworm funciona; avisa `ps: command not found` | Instalar `procps` |
| `aws_s3control_bucket` | Existe no provider 5.31.0, mas gerencia **S3 on Outposts** e exige `outpost_id` | **Descartado** como alternativa |
| `aws_s3_directory_bucket` | Existe no 5.31.0 (S3 Express One Zone, nome `x--azid--x-s3`, zona única) | Candidato fraco: não é um bucket de uso geral. Suporte de Glue crawler e Athena **[A VALIDAR]** e não será a primeira escolha |
| Streaming Kafka | `format("kafka")` falha: `Failed to find data source: kafka` (conector não incluído; não há broker offline) | Kafka descartado para o estágio local |
| Streaming por arquivos | Testado: `readStream` JSON com `maxFilesPerTrigger=1`, `groupBy.count`, `outputMode("complete")`, sink `memory`, `trigger(availableNow=True)`: `isStreaming=True`, 6 micro-batches, contagens `add_to_cart=14, purchase=6, view=40`, **iguais ao cálculo independente sobre a amostra**; 16,1 s de tempo total incluindo JVM | Escolha confirmada para `stream` |

## 2. Estrutura do repositório

```
run.sh                      # wrapper bash (LF), resolve o diretório do script
Dockerfile
requirements.txt            # fornecido, não alterar
.gitattributes              # *.sh eol=lf
src/mercadofacil/
  cli.py                    # argparse, despacho, códigos de saída
  io_utils.py               # resolver_entrada, escrita atômica de CSV/JSON, formatação
  spark_utils.py            # criação de SparkSession/SparkContext (local[*], UI off)
  stages/{wordcount,stream,nosql,rdd,sql,ml,nlp,dw,viz,pipeline,api}.py
  nosql/{model,parser,printer,store}.py
tests/                      # pytest + hypothesis
docs/                       # documentos RC, img/, ia/, evidencias/, PROGRESSO.md
aws-lab/{infra,job,scripts,evidencias,data}/ + REGRAS_SILVER.md, nuvem.md
```

## 3. Decisões de arquitetura (D)

**D-01 Invocação.** `run.sh` (bash, LF) calcula `SCRIPT_DIR` com `BASH_SOURCE`, exporta `PYTHONPATH=$SCRIPT_DIR/src` e faz `exec python -m mercadofacil.cli "$@"`. Não muda o diretório de trabalho: caminhos relativos do chamador são resolvidos em `cli.py` com `Path.resolve()`. Cobre RI-01, RI-04, RT-08.

**D-02 Códigos de saída.** `0` sucesso; `2` uso incorreto (estágio desconhecido, argumento ausente); `3` entrada inexistente; `1` falha de execução. Exceção não tratada vira `1`. Cobre RI-03.

**D-03 Entrada flexível.** `resolver_entrada(path, nome)`: se `path` é arquivo, usa-o; se é diretório, procura `nome` dentro dele; senão erro `3`. Resolve a ambiguidade do README (§3: "o `--input` é a saída do estágio anterior gravada num diretório temporário"). Para `sql`, a entrada é o diretório com os dois Parquet. Para `pipeline`, o diretório bruto.

**D-04 Escrita de saída.** Todo estágio coleta o resultado (pequeno: agregados) no driver e grava com Python (`csv`/`json`) em arquivo temporário no mesmo diretório e `os.replace`. Isso garante um único arquivo (RI-09) sem depender de `part-*`. O Spark continua fazendo a computação distribuída; só o resultado final, de poucas linhas, passa pelo driver. Limitação: não serve para resultados de bilhões de linhas, o que não ocorre aqui (agregados por categoria/usuário/tipo).

**D-05 Precisão numérica.** Preços lidos como texto/`Decimal` ou `DECIMAL(18,2)`; somas exatas em centavos. Formatação final `f"{x:.2f}"` sobre `Decimal` quantizado. Para `pct_share`, usar a fórmula literal do README em float (`revenue / total * 100`, formatada com `f"{:.2f}"`), porque o gabarito é produzido assim. Total zero → `0.00`. `ml`: `round(accuracy, 4)` e o JSON grava o float.

**D-06 `wordcount` (Hadoop/MapReduce, RE-01).** Implementação em Python puro com as fases explícitas e nomeadas: `input_splits` (divide o arquivo em blocos de linhas, análogo a blocos HDFS) → `map_task` (emite `(palavra, 1)`) → `combiner` (soma local por split) → `partitioner` (`zlib.crc32(palavra) % R`, determinístico, ao contrário de `hash()`) → `shuffle_sort` (agrupa e ordena por chave por partição) → `reduce_task` → `merge` de saída com ordenação final (count desc, word asc). Map e reduce rodam em `multiprocessing.Pool`. Alternativas: Hadoop Streaming (precisa instalar Hadoop, grande e fora de `requirements.txt`); `flatMap/reduceByKey` do Spark (é Spark, não o paradigma Hadoop explícito). Limitação: single-node. Justificativa de dados: `titles.txt` tem 10 linhas na amostra, e o modelo escala por splits.

**D-07 `stream` (RE-02).** Spark Structured Streaming com fonte de arquivos (validado na seção 1). Um produtor divide `events.jsonl` em N arquivos de lote num diretório temporário (substituto local de um tópico Kafka) e o `readStream` consome com `maxFilesPerTrigger=1`, agregação `groupBy("event_type").count()`, `outputMode("complete")`, sink `memory`, `trigger(availableNow=True)`. Saída: leitura da tabela em memória, ordenada por `event_type`. Alternativas: Kafka + Spark (descartado: sem conector nem broker offline, comprovado), Python puro com generator (não é streaming gerenciado, perde a competência), `foreachBatch` com acumulador manual (mais código, sem ganho). Limitação: as 60 linhas da amostra viram poucos arquivos pequenos, a latência é dominada pela JVM.

**D-08 `nosql` (RE-03).** Modelo de **documentos** (cada produto é um documento autocontido e heterogêneo em evolução), armazenado em uma coleção em memória com um motor de agregação mínimo no estilo MongoDB (`$group` com `$sum`, `$sort`). Parser: texto JSON → lista de documentos normalizados (`product_id`→`int`, `price`→`float`, ordem de campos fixa). Printer: documentos → JSON canônico. Teste de round-trip com exemplos e `hypothesis` (já está em `requirements.txt`). Alternativas: chave-valor (consulta por categoria exigiria varredura), colunar (ótimo para agregação, mas o catálogo é lido por produto), grafo (sem relações). Bibliotecas como `mongomock`/`tinydb` não estão em `requirements.txt` e o build offline não pode adicionar dependências sem risco. Limitação: não é um SGBD, apenas demonstra o modelo e a agregação.

**D-09 `rdd` (RE-04).** `SparkContext` direto, sem `SparkSession`/DataFrame: `textFile → map(json.loads) → filter(purchase) → map((user_id, Decimal(str(price)))) → reduceByKey(add) → sortByKey() → collect()`. `user_id` convertido para `int` antes do `sortByKey`, garantindo ordem numérica. Alternativa: DataFrame (proibido pelo contrato).

**D-10 `sql` (RE-05).** `SparkSession`, `read.parquet` das duas tabelas, `createOrReplaceTempView`, `spark.sql("SELECT p.category, SUM(CAST(e.price AS DECIMAL(18,2))) ... JOIN ... WHERE e.event_type='purchase' GROUP BY p.category ORDER BY p.category")`. Alternativa: API de colunas do DataFrame (não exigiria SQL). Risco: ordenação binária do Spark vs. `sorted` do Python; o teste compara os dois com as categorias reais.

**D-11 `ml` (RE-06).** `pandas.read_parquet` + sklearn com a configuração do README. Alternativa: Spark MLlib (resultado diferente do gabarito). Documentar em `analise.md` que `event_type_idx` vaza o rótulo (`converteu = 1` se `purchase`) e comparar com a linha de base "classe majoritária" (`DummyClassifier(strategy="most_frequent")`), a justificar com os números reais.

**D-12 `nlp` (RE-07).** Python puro. Sentimento por **ocorrências** de tokens (multiconjunto): tokens repetidos contam cada vez. Suposição registrada: a frase "conte os tokens positivos e negativos" é lida como contagem de ocorrências. O léxico é constante no código, copiado do README.

**D-13 `dw`/`viz` (RE-08, RE-09).** Python puro com `Decimal` na leitura de `revenue`. Ordenação `(-revenue, category)`. Sem competência tecnológica extra exigida. O modelo dimensional vive na documentação (RC-02).

**D-14 `pipeline` (RE-10).** Chama as funções dos estágios em processo, com um diretório temporário para os intermediários, compartilhando uma SparkSession. Valida que as 7 chaves existem e que `sentiment_counts` tem as 3 chaves. Gera `categorias_ranqueadas` e `top_category` a partir de `dw`. O teste RT-05 compara com as saídas dos estágios isolados.

**D-15 `api` (RE-11).** `http.server.ThreadingHTTPServer` da biblioteca padrão, em processo próprio, `HTTP/1.1`, uma thread por requisição, dados imutáveis carregados na inicialização. Alternativas: FastAPI/uvicorn e Flask não estão em `requirements.txt` e o build offline na correção não pode instalar pacotes; `asyncio` manual é mais código sem ganho para 5 rotas somente leitura. Métodos diferentes de GET (incluindo HEAD, POST, PUT, DELETE, PATCH) retornam 405; rota desconhecida 404; `{categoria}` decodificado de percent-encoding em UTF-8. JSON com `sort_keys=True`, `ensure_ascii=False`. Falta de arquivo na inicialização encerra com código ≠ 0. Limitação: sem TLS e sem autenticação (escopo local).

**D-16 Ambiente Docker (RI-10).** `FROM python:3.10-slim-bookworm`; `apt-get install openjdk-17-jdk-headless procps` (sem recomendados); `pip install -r requirements.txt` com versões exatas; `JAVA_HOME` apontando para o JDK; `PYTHONUNBUFFERED=1`; `SPARK_LOCAL_IP=127.0.0.1`; `WORKDIR /app`; código copiado; `run.sh` com permissão de execução (`chmod +x` no Dockerfile, já que o bit pode se perder no Windows). **Decisão (validada na Fase 2):** usar `openjdk-17-jdk-headless`. O PySpark 3.5.1 rodou só com o JRE, então o Spark não precisa de `javac`. Mas o JRE não traz `javac` (`which javac` vazio) e o README pede "JDK 17". Com o JDK, `javac 17.0.21.1` está presente. A conferência final (`java -version` e `javac -version` no container construído) é feita na tarefa 3.1. A decisão está registrada em `DECISOES.md`.

## 4. Arquitetura de dados (planejamento, RC-04)

Origem (gerador determinístico) → ingestão → processamento → armazenamento em camadas → DW/visualização/API.

| Camada | Local | Nuvem (Learner Lab) |
|---|---|---|
| Raw | `data/amostra/` | `s3://<bucket>/raw/` (cópia fiel) |
| Silver | `tmp/` locais do job | `s3://<bucket>/silver/` (Parquet tipado) + `quarentena/` |
| Gold | CSVs dos estágios | `s3://<bucket>/gold/` + Glue Catalog + Athena |
| Consumo | `viz` (CSV/PNG), `api` HTTP local | Athena |

O desenho (`docs/img/arquitetura.png`) será gerado por script Python versionado (`docs/img/gerar_arquitetura.py`) e acompanhado de um `.excalidraw` JSON, se viável. Deve mostrar a API.

## 5. Nuvem (AWS)

**D-20 Bucket sem `aws_s3_bucket` (RB-03).** Hipótese de causa: a SCP nega chamadas de leitura que o recurso nativo faz no refresh (há relato de bloqueio de `s3:GetAccelerateConfiguration` em outro laboratório: [KodeKloud](https://kodekloud.com/community/t/terraform-error-accessdenied-scp-on-s3-getaccelerateconfiguration-in-lab/492667)). **Não confirmado para o Learner Lab.**
- **Escolha provisória:** `terraform_data` (provider embutido, Terraform ≥ 1.4) com `local-exec` chamando a AWS CLI: `aws s3api create-bucket` (em `us-east-1` sem `LocationConstraint`), `put-public-access-block` com os 4 bloqueios, e provisionador `when = destroy`. **Restrição do usuário: o destroy não apaga dados automaticamente.** Com a variável `esvaziar_bucket_no_destroy = false` (padrão, guardada no `input` do `terraform_data` para ficar disponível em `self`), o destroy só executa `aws s3api delete-bucket` (falha se houver objetos). O esvaziamento é explícito: script com confirmação digitada do nome do bucket, ou a variável em `true`. O bucket não é um recurso S3 nativo do Terraform e a compatibilidade com o Learner Lab é **[A VALIDAR]**. Upload de dados por `aws s3 sync` em script, não por `aws_s3_object`, que também faz leituras do bucket.
- **Alternativas avaliadas:** `aws_s3control_bucket` (Outposts, `outpost_id` obrigatório: **descartada**, confirmado no código-fonte 5.31.0); `aws_s3_directory_bucket` (S3 Express One Zone, zona única, nome com sufixo especial; adequação a Glue/Athena não verificada); `aws_cloudformation_stack` com `AWS::S3::Bucket` (a CFN não esvazia o bucket no delete, exigiria etapa extra e o uso do serviço no Lab não foi confirmado).
- **Limitações:** exige AWS CLI e credenciais no host que roda o Terraform; o estado não detecta drift do bucket; o `destroy` depende do CLI. Validação de que `CreateBucket` é permitido só é possível na AWS (etapa autorizada).

**D-21 Glue (RB-04).** `aws_glue_catalog_database`, `aws_glue_job` (`glue_version = "4.0"`, `command.name = "glueetl"`, `role_arn = var.lab_role_arn`, `--additional-python-modules` nenhum), `aws_glue_crawler` com alvo `s3://<bucket>/gold/`. Sem criação IAM. `outputs`: nome do bucket, nome do job, nome do database, nome do crawler. Lock file e `.terraform/` ignorados pelo `.gitignore` existente.

**D-22 Job (RB-05..07).** Arquivo único `aws-lab/job/etl_job.py`: funções puras `build_silver_events/products`, `build_gold_*` sobre DataFrames, mais `main()` com `argparse`; usa `awsglue.utils.getResolvedOptions` só se o módulo existir. Um arquivo evita `--extra-py-files`. Compatível com Spark 3.3 (Glue 4.0) e 3.5.1 (local). Regras de rejeição na silver, cada registro com um `motivo` único (primeira regra violada, ordem fixa): campo nulo/ausente, tipo inválido, `event_type` fora de `view|add_to_cart|purchase`, preço inválido (nulo, NaN, ≤ 0 onde exigido), `event_id` duplicado (mantém a primeira por `ts`, `event_id`; rejeita as demais). Gold: `receita_por_categoria` (mesma regra do RE-05), `receita_diaria` (soma de purchase por data UTC de `ts`) e `funil_por_tipo` (contagem por `event_type`). **Achado:** o gerador produz dados limpos, então a quarentena ficará vazia na execução local; a validação das regras usa dados sintéticos de teste (RT-07), sem alterar a amostra.

**D-23 Custo e Athena (RB-08).** Preços unitários coletados das páginas oficiais da AWS com data de consulta no momento da redação. Tempos de job extrapolados somente de medições reais locais, indicando a extrapolação. Comparação de layouts no Athena (não particionado × particionado por data) só com números do console; sem AWS, a seção fica marcada como pendente.

**D-24 Evidências (RB-10).** Pasta e `README.md` com checklist e comandos; os arquivos são criados pelo usuário (ou por mim com autorização) a partir de execução real.

## 6. Estratégia de testes

Pirâmide: unidade (funções puras) → estágio (CLI via subprocess sobre a amostra, contra cálculo independente) → integração (`pipeline`, `api`) → job local. Todo teste roda no container: `docker run --rm <img> pytest -q`. Resultados e saídas reais são copiados para `PROGRESSO.md` (comando, data, resumo).

## 7. Riscos e mitigações

| Risco | Mitigação |
|---|---|
| Final de linha CRLF quebra `run.sh` | `.gitattributes` com `eol=lf`; teste executa `bash -n` e roda no container |
| Memória de 3,96 GB na VM Docker | Spark local com limites; escala completa só no Glue |
| Gabarito divergente por arredondamento | Soma exata em centavos; testes com cálculo independente |
| Ordenação de strings Spark × Python | Ordenar no Python por code point antes de gravar quando o contrato pede `category`/`word` asc |
| SCP bloqueia ação além do bucket | Registrar em `nuvem.md` e adaptar; só se descobre na AWS |
| Preços AWS mudam | Registrar fonte e data |
| `plan` exige credenciais | Adiado até autorização |
| `docs/DECISOES.md` aparece com acentos corrompidos no console | Verificado: o arquivo é UTF-8 sem BOM; a corrupção é só da exibição no console PowerShell. Gravar sempre em UTF-8 sem BOM |

## 8. Controle de evidências (RV)

### 8.1 Estrutura de pastas

```
docs/evidencias/
  README.md            índice e matriz viva: ID, arquivo, requisito, tarefa, estado, SHA-256 (preenchido ao validar)
  local/               hashes, regeneração da amostra, saídas da amostra, métricas, git-log, varredura de segurança
    saidas-amostra/    cópia dos 10 arquivos de saída de uma execução real de ./run.sh
  docker/              build, versões, execução sem rede
  testes/              pytest por estágio, rodada completa, exemplos da API, terraform fmt/validate
  aws/                 README.md que aponta para aws-lab/evidencias/ e guarda terraform-plan.txt (texto)
aws-lab/evidencias/    prints AWS exigidos pelo README (caminho do README prevalece): 01..08 (+09 condicional)
docs/ia/               históricos de conversa com IA (caminho do README prevalece): ia-01..ia-06
docs/img/              gráficos PNG e arquitetura.png (saídas de scripts, não prints)
```

Versões sem máscara de prints ficam fora do repositório. O padrão `_sem-mascara/` está no `.gitignore` como proteção; o usuário deve apagá-las depois de mascarar.

### 8.2 Convenções

- Prints: formato PNG, captura da tela inteira ou da janela com o relógio visível; nomes em minúsculas, prefixo numérico, sem espaços, exatamente como na matriz.
- Logs de texto: UTF-8 sem BOM; cabeçalho com `# comando:`, `# data/hora:` (ISO com fuso), `# diretório:` e `# resultado: código de saída N`. Gerados por script de execução real, nunca digitados. Se a saída for grande, guardar o início, as linhas de resultado e o fim, com a indicação `[...]` e a contagem de linhas omitidas.
- Estados: `pendente` → `aguardando minha captura` (só para PRINT) → `concluída e validada`. `bloqueada (autorização)` para qualquer coisa que dependa de AWS ou de commit. Estado transitório, usado apenas nas EV-IA: `validada pelo agente; aguardando conferência do usuário`.

### 8.3 Protocolo de ponto de parada (PP)

Quando uma tarefa chega a um PP, o agente (1) executa tudo o que antecede o print e confere o resultado real; (2) para; (3) envia a mensagem abaixo; (4) marca a evidência como `aguardando minha captura`; (5) não executa mais nenhuma etapa dependente, nem avança para outra tarefa.

```
PONTO DE PARADA <PP-xx>: preciso da sua captura
Evidência: <EV-xx>   Requisito que comprova: <texto>
Quando: <momento exato>   Execute antes: <comando>
Tela/janela a capturar: <qual>   Deve estar visível: <lista>
Ocultar (tarja preta sólida): <o que>   Não ocultar: <o que>
Salvar como: <caminho e nome exatos>
Responda "capturado" quando o arquivo estiver salvo.
```

Depois do "capturado", o agente valida (8.4). Se falhar, informa o motivo e pede nova captura. Só depois da validação a tarefa pode ir a `concluída`. Para as EV-IA (exceção 8.8), o ponto de parada pede a conferência do usuário contra o chat, não uma captura.

### 8.4 Validação de uma imagem salva

1. **Arquivo existe e é PNG de verdade**, com dimensões razoáveis, e o hash é registrado:
```powershell
$f='<caminho>'; $b=[IO.File]::ReadAllBytes($f)
'PNG válido: ' + (($b[0..7] -join ',') -eq '137,80,78,71,13,10,26,10')
Add-Type -AssemblyName System.Drawing; $i=[Drawing.Image]::FromFile((Resolve-Path $f)); "Dimensões: $($i.Width)x$($i.Height)"; $i.Dispose()
"Bytes: $((Get-Item $f).Length)"; (Get-FileHash $f -Algorithm SHA256).Hash
```
Critério mínimo: PNG válido, largura ≥ 800 px, tamanho > 10 KB.
2. **O agente abre a imagem** (`read_file` em PNG) e confere item a item a lista "deve estar visível" da ficha: comando, resultado, região, horário, status.
3. **Conferência de sigilo:** nenhum número de conta de 12 dígitos, `AKIA`/`ASIA`, token de sessão ou chave legíveis. O agente informa se algo sensível aparece e **não aceita** a imagem nesse caso (o usuário refaz a captura ou a máscara).
4. **Associação:** a linha da matriz em `docs/evidencias/README.md` recebe o requisito, a data da captura (a visível na imagem) e o SHA-256.
5. **Coerência com os dados:** quando a imagem mostra números (receita, volume), eles são comparados com a fonte local (por exemplo, a gold do Athena com a saída do estágio `sql` sobre os mesmos dados).

### 8.5 Validação de um log de texto

Cabeçalho presente (8.2); código de saída registrado; varredura sem achados:
```powershell
Select-String -Path <arquivo> -Pattern 'AKIA|ASIA|aws_secret_access_key|aws_session_token|SessionToken|(?<!\d)\d{12}(?!\d)' 
```
O padrão de 12 dígitos pode gerar falso positivo (por exemplo, `ts` de 10 dígitos não casa; ids sim). Cada achado é analisado antes de aceitar.

### 8.6 Como ocultar sem esconder a prova

Windows: `Win+Shift+S` captura; abrir a pré-visualização, "Editar" ou Paint; usar retângulo **preenchido preto** apenas sobre os 12 dígitos da conta, o `UserId` e qualquer segredo. Manter visíveis: nome do papel (`LabRole`/`voclabs`), região `us-east-1`, nomes de recurso sem a conta, horário, status e resultados. Se o nome do bucket contiver o número da conta, cobrir só esses dígitos. Salvar a versão mascarada no caminho final e apagar a original.

### 8.7 Ordem das capturas AWS (cada passo exige autorização prévia, RG-04)

`sts` (01) → plan (log EV-AWS-10) → apply (02) → geração do dataset em escala (autorização própria, RG-06) e upload → `s3 ls --summarize` (03) → job Glue com volume pequeno e depois completo (04, do run completo) → crawler → Athena na gold (05) → Athena layouts A e B (07, 08) → preencher `nuvem.md` com números lidos das imagens e dos logs → esvaziar bucket (confirmação explícita) → `terraform destroy` (06). O `destroy` também se repete no fim de cada sessão de trabalho (README), mas só a execução final alimenta a evidência 06.

### 8.8 Exceção autorizada: histórico em Markdown para EV-IA-01 a EV-IA-06 (e somente elas)

Esta seção detalha a regra **RV-10** de `requirements.md`.

**Critério anterior:** exportação da conversa ou capturas de tela feitas pelo usuário, com data e hora visíveis (RV-02, RV-06).
**Novo critério, exclusivo das evidências de histórico de conversas com IA (EV-IA-01 a EV-IA-06):** o histórico em Markdown em `docs/ia/` (`ia-01-fases-1-2.md`, `ia-02-fase-3-registro.md`, `ia-03-fase-4.md`, `ia-04-fase-5.md`, `ia-05-fase-6.md`, `ia-06-fase-7-e-aws.md`) é a evidência; capturas de tela da conversa são dispensadas.
**Justificativa:** o usuário informou que o professor autorizou expressamente que a atividade seja entregue somente com o documento do histórico da conversa do Kiro. O comprovante dessa autorização não foi apresentado ao agente e fica sob guarda do usuário (por exemplo, a mensagem ou o e-mail do professor).

**Limite da exceção (explícito):** ela **não se aplica** a nenhuma outra evidência. Continuam com os critérios originais do README e da Spec: execuções locais, Docker, testes, Terraform, AWS (EV-AWS-01 a 10, Glue, Athena), gráficos e arquitetura, logs e demais comprovações. Os prints AWS seguem exigindo capturas reais do usuário, com data e hora e dados sensíveis mascarados (itens 8.2 a 8.7 e fichas EV-AWS).

Validação do histórico em Markdown (feita pelo agente, sem depender de capturas):
1. UTF-8 válido, sem marca de ordem de bytes e sem caracteres corrompidos.
2. Estrutura íntegra: cada troca com rótulos `Usuário` e `Kiro`, blocos delimitados por `~~~~~~` em pares, mensagens em ordem cronológica numerada sem repetição nem salto.
3. Integridade: o conteúdo foi lido por inteiro; sem marcadores temporários nem texto de preenchimento; qualquer acréscimo do transcritor está marcado como "Anotação do transcritor".
4. Varredura de segredos (chaves AWS, tokens, números de conta de 12 dígitos) sem achados.
5. Lacunas declaradas: o arquivo informa o que não contém (chamadas de ferramenta, configuração do IDE, mensagens fora do limite de cobertura) e não afirma estar completo além disso. Sem reconstrução de mensagens ausentes.
6. Registro do SHA-256 do arquivo no índice de evidências.
7. Conferência final do usuário contra o chat antes de a evidência passar para `concluída e validada`. Até lá, o estado é `validada pelo agente; aguardando conferência do usuário` (estado transitório usado apenas nas EV-IA).
