# Nuvem: ingestão e pré-processamento na AWS (Learner Lab, us-east-1)

Tudo foi executado no **AWS Academy Learner Lab**, região **us-east-1**, com a
sessão `voclabs` e a **LabRole** (nenhuma role ou policy foi criada).

## 1. Reprodução (do zero ao destroy)

Pré-requisitos na máquina: Terraform ≥ 1.5, AWS CLI v2, Python 3.10+ com
`pandas` e `pyarrow` (ou o container do projeto) e bash (Git Bash no Windows).

```bash
# 0) Credenciais do Lab: AWS Details > Show > copiar para ~/.aws/credentials
#    (NUNCA para o repositório). Região padrão:
aws configure set region us-east-1
aws sts get-caller-identity                     # evidência 1: deve mostrar assumed-role/voclabs

# 1) Dados: primeiro um volume pequeno (teste), depois o completo
python gerar_dados.py --modo escala --seed 42 --volume 50000 --saida aws-lab/data/pequeno
python gerar_dados.py --modo escala --seed 42 --saida aws-lab/data/escala      # 5 milhões (~985 MB)

# 2) Variáveis por aluno (arquivo ignorado pelo git)
cd aws-lab/infra
cp terraform.tfvars.example terraform.tfvars
ACC=$(aws sts get-caller-identity --query Account --output text)
sed -i "s/123456789012/$ACC/; s/<seu-ra>/6325032/" terraform.tfvars

# 3) Infraestrutura
terraform init
terraform fmt -check && terraform validate
terraform plan
terraform apply                                  # evidência 2
cd ../..

# 4) Ingestão para raw/ (sem alteração dos arquivos)
bash aws-lab/scripts/upload_raw.sh aws-lab/data/escala    # evidência 3 (mostra Total Size)

# 5) ETL raw -> silver/quarentena -> gold
bash aws-lab/scripts/run_job.sh                  # evidência 4 (estado SUCCEEDED)

# 6) Catálogo da gold
bash aws-lab/scripts/run_crawler.sh

# 7) Athena: tabelas da comparação + consultas
for f in 01_tabela_raw_events 02_tabela_silver_events 03_reparar_particoes; do
  bash aws-lab/scripts/athena.sh -f aws-lab/scripts/sql/$f.sql
done
bash aws-lab/scripts/athena.sh -f aws-lab/scripts/sql/20_gold_receita_por_categoria.sql   # evidência 5
bash aws-lab/scripts/athena.sh -f aws-lab/scripts/sql/21_gold_funil.sql
bash aws-lab/scripts/athena.sh -f aws-lab/scripts/sql/10_receita_compras_raw.sql
bash aws-lab/scripts/athena.sh -f aws-lab/scripts/sql/11_receita_compras_silver.sql
bash aws-lab/scripts/athena.sh -f aws-lab/scripts/sql/12_receita_silver_sem_filtro_particao.sql

# 8) Fim da sessão (sempre, mesmo em sessões de teste)
cd aws-lab/infra && terraform destroy             # evidência 6
```

Os scripts leem nomes de bucket, job, crawler, banco e workgroup dos **outputs do
Terraform** (`aws-lab/scripts/env.sh`), então nada é digitado à mão.

Para validar a lógica **sem AWS** (container, volume pequeno, com um registro
inválido por regra injetado):

```bash
docker build -t mercadofacil .
docker run --rm --network none -v "$PWD/out:/app/out" mercadofacil aws-lab/scripts/run_local.sh 2000
docker run --rm --network none mercadofacil python3 -m pytest tests/test_etl_job.py -q
```

## 2. O que precisei contornar por causa do Learner Lab

| Restrição | Contorno | Justificativa |
|---|---|---|
| `aws_s3_bucket` bloqueado por SCP | Bucket declarado num template **CloudFormation** gerenciado pelo Terraform (`aws_cloudformation_stack`) | O bucket continua declarativo e versionado, e o Terraform controla o ciclo de vida da stack. O CloudFormation cria o bucket com as permissões da sessão. Testado: `apply` e `destroy` funcionaram no Lab |
| CloudFormation não apaga bucket com objetos | `terraform_data` com provisioner `local-exec` **de destroy** (`aws s3 rm --recursive`), dependente da stack, portanto destruído antes dela | Atende ao "esvaziar e remover no destroy". No teste, o destroy apagou raw, silver, gold e quarentena e depois removeu o bucket (`NoSuchBucket` confirmado) |
| Não é permitido criar roles/policies IAM | Job e crawler usam a **LabRole por ARN** (variável `lab_role_arn`) | A LabRole já tem acesso a S3, Glue, Athena e CloudWatch Logs no Lab |
| Credenciais temporárias (~4 h) | Credenciais só em `~/.aws/credentials`; `terraform.tfvars`, estado e `.terraform/` no `.gitignore`; `destroy` ao fim de cada sessão | Nada de segredo versionado. Um novo `apply` recria tudo em ~30 s |
| Sessão curta e partida lenta do Glue | Teste com 50 mil eventos antes do volume completo; `timeout` de 30 min e `max_retries = 0` no job | Um erro aparece em ~2 min, não em 20; o timeout evita consumo descontrolado do orçamento do Lab |
| Athena exige pasta por tabela | Upload de cada arquivo para `raw/<arquivo>/` (ex.: `raw/events_jsonl/events.jsonl`), sem alterar o conteúdo | Uma tabela sobre `raw/` leria todos os arquivos misturados |

Problemas encontrados e corrigidos durante os testes no Lab:
1. **1ª execução do job: `FAILED`** (`Unable to infer schema for Parquet`). Com
   dados limpos a quarentena fica vazia e o Spark grava só o `_SUCCESS`, e o job
   relia esse diretório para contar motivos. Corrigido contando no DataFrame antes
   de gravar. Adicionei um teste de regressão
   (`test_job_com_dados_limpos_quarentena_vazia`).
2. As tabelas do Athena precisavam de uma pasta por arquivo (linha acima).

## 3. Custo e dimensionamento

### 3.1 Medições no Learner Lab (05/12/2026)

| Execução | Entrada (raw) | Workers | Tempo do job | Tempo Spark (métrica do job) | DPU-segundos | Custo teórico |
|---|---|---|---|---|---|---|
| Teste | 50 mil eventos · 9,7 MiB | 4 × G.1X | 99 s | — | 397 | US$ 0,049 |
| **Escala** | **5 milhões de eventos · 938,4 MiB** | **4 × G.1X** | **138 s** | **88,1 s** | **553** | **US$ 0,068** |

Saída da execução em escala: silver com 5.000.000 eventos, 250.000 produtos e
1.250.000 reviews; quarentena 0 (dados do gerador são limpos); silver de eventos com
126,4 MiB em Parquet (contra 623,7 MiB de JSON, **4,9× menor**).

### 3.2 Por que G.1X × 4 workers

- **Tipo G.1X** (4 vCPU, 16 GB, 1 DPU): o job é de **CPU** (parse de JSON, casts,
  regras) e não de memória. Nenhuma etapa guarda estado grande: o maior shuffle é a
  deduplicação por `event_id`, e o join com produtos é broadcast (250 mil linhas). O
  G.2X dobraria o preço por worker para sobrar memória sem uso.
- **4 workers** = 1 driver + 3 executores = 12 núcleos de processamento. Os
  ~800 MiB de JSON lidos pelo job viram ~7 splits de 128 MB, então 12 núcleos já
  processam todos os splits numa única "onda". Mais workers ficariam ociosos.
- **O custo é dominado pela partida:** 138 s de execução, dos quais só 88 s são
  Spark. Com 2 workers (mínimo do G.1X) a parte Spark dobraria, sem reduzir o custo
  total de forma relevante; com 10 workers (padrão do console) pagaríamos 2,5× mais
  DPUs pelo mesmo tempo de partida.

Throughput medido: 800,8 MiB lidos (events + products + reviews) em 88,1 s com
4 DPUs = **2,27 MiB por DPU-segundo**.

### 3.3 Cenário: 1 TB por base (eventos, produtos, reviews e features)

**Premissas declaradas:**
1. Cada base tem 1 TB na raw (4 TB). O job processa eventos, produtos e reviews
   (3 TB). Features só é armazenada (e lida pelo treino do modelo, fora do Glue).
2. **Frequência:** reprocessamento **completo diário** (30 execuções/mês), o
   cenário pessimista, sem processamento incremental.
3. **Tempo de processamento extrapolado linearmente** da medição em escala
   (2,27 MiB/DPU-s), com **+30% de margem** para o shuffle da deduplicação, que
   cresce mais que linearmente com o volume.
4. Silver com a mesma compressão medida (4,9×): 3 TB → 0,61 TB. Gold desprezível
   (KB). Retenção: raw e silver mantidas por 12 meses (custo mensal em regime).
5. Consultas: 1.000/mês na gold (dashboards) e 200/mês ad hoc na silver. O volume
   escaneado por consulta na silver é extrapolado da medição: 2.121.647 B para
   653.966.625 B de eventos = 0,32% do tamanho da raw.
6. Crawler: 10 min com 2 DPUs por execução (a gold tem poucas tabelas pequenas).
7. Logs do Glue: 1 GB/mês ingerido no CloudWatch.

**Preços unitários (us-east-1, consultados em 05/12/2026):**

| Item | Preço | Fonte |
|---|---|---|
| Glue ETL (Glue 4.0) | US$ 0,44 por DPU-hora, cobrança por segundo, mínimo 1 min | https://aws.amazon.com/glue/pricing/ |
| Glue Crawler | US$ 0,44 por DPU-hora | https://aws.amazon.com/glue/pricing/ |
| Glue Data Catalog | 1º milhão de objetos e 1º milhão de requisições/mês grátis | https://aws.amazon.com/glue/pricing/ |
| S3 Standard | US$ 0,023 por GB-mês (primeiros 50 TB) | https://aws.amazon.com/s3/pricing/ |
| S3 PUT/COPY/POST/LIST | US$ 0,005 por 1.000 | https://aws.amazon.com/s3/pricing/ |
| S3 GET | US$ 0,0004 por 1.000 | https://aws.amazon.com/s3/pricing/ |
| Athena (SQL) | US$ 5 por TB escaneado, mínimo 10 MB por consulta; DDL e falhas grátis | https://aws.amazon.com/athena/pricing/ |
| CloudWatch Logs | US$ 0,50 por GB ingerido | https://aws.amazon.com/cloudwatch/pricing/ |

**Conta:**

```
Glue Job (por execução)
  entrada = 3 TB = 3 × 1.048.576 MiB = 3.145.728 MiB
  DPU-s   = 3.145.728 / 2,27            = 1.382.738 DPU-s = 384,1 DPU-h
  + 30%   = 499,3 DPU-h ≈ 500 DPU-h
  custo   = 500 × 0,44                  = US$ 220,00 por execução
  mês     = 30 × 220,00                 = US$ 6.600,00
  (com 100 workers G.1X: ~5 h por execução; com auto scaling, até 100)

S3 armazenamento (regime)
  raw 4 TB = 4.096 GB; silver 3 TB / 4,9 = 627 GB; gold ≈ 0
  4.723 GB × 0,023                      = US$ 108,63 / mês

S3 requisições
  ingestão (única): 4 TB em partes de 8 MiB = 524.288 PUT × 0,005/1000 = US$ 2,62
  por execução: GET de 3 TB em splits de 128 MiB = 24.576 × 0,0004/1000 = US$ 0,01
                PUT da silver (627 GB / 128 MiB) = 5.016 × 0,005/1000     = US$ 0,03
  mês: 30 × 0,04                        = US$ 1,20

Glue Crawler
  10 min × 2 DPU = 0,333 DPU-h × 0,44 = US$ 0,147 por execução × 30 = US$ 4,40 / mês

Glue Data Catalog
  ~10 tabelas + partições (< 1 milhão de objetos), < 1 milhão de requisições = US$ 0,00

Athena
  gold:   1.000 consultas × 10 MB (mínimo)    = 10 GB    = 0,0098 TB × 5 = US$ 0,05
  silver: 200 consultas × (1 TB × 0,32%)      = 200 × 3,3 GB = 0,65 TB × 5 = US$ 3,24
  mês                                          = US$ 3,29

CloudWatch Logs
  1 GB × 0,50                                  = US$ 0,50 / mês
```

| Componente | US$/mês | % |
|---|---|---|
| **Glue Job** | **6.600,00** | **98,2%** |
| S3 armazenamento | 108,63 | 1,6% |
| Glue Crawler | 4,40 | 0,1% |
| Athena | 3,29 | < 0,1% |
| S3 requisições | 1,20 | < 0,1% |
| CloudWatch Logs | 0,50 | < 0,1% |
| Glue Data Catalog | 0,00 | 0% |
| **Total** | **≈ 6.718** | |

Custo único de carga inicial: ingestão US$ 2,62 + primeira execução US$ 220.

**O que domina e o que eu mudaria:**
1. **Processamento incremental (maior ganho).** Reprocessar 3 TB todo dia é o que
   custa 98% do total. Com a raw particionada por data de chegada e o job lendo só a
   partição nova (job bookmarks do Glue ou filtro por partição), cada execução diária
   processaria ~1/30 do volume: Glue ≈ US$ 220/mês e **total ≈ US$ 340/mês
   (−95%)**.
2. **Parar de parsear JSON.** O gargalo medido é CPU de parsing. Gravar a raw já
   comprimida (gzip) ou converter para Parquet na ingestão reduz bytes lidos e CPU.
3. **Ciclo de vida no S3:** mover a raw com mais de 30 dias para S3 Glacier
   Instant Retrieval (bem mais barato por GB que o Standard). A silver continua
   reprocessável a partir dela.
4. **Auto scaling do Glue 4.0** em vez de workers fixos, e Flex execution para jobs
   não urgentes (preço menor por DPU-hora).
5. **Athena** já está barato por causa do Parquet particionado. Sem ele, as mesmas
   200 consultas ad hoc sobre o JSON custariam **200 × 1 TB × US$ 5 = US$ 1.000/mês**
   (ver a seção 4).

## 4. Organização física dos dados (comparação no Athena)

Mesma tabela de eventos (5 milhões de linhas) em duas organizações físicas:
- **A, `raw_events`:** JSON Lines, um arquivo de 623,7 MiB, sem partição, sem compressão;
- **B, `silver_events`:** Parquet com compressão Snappy, particionada por
  `event_type` (3 pastas: view 75,0 MiB, add_to_cart 38,1 MiB, purchase 13,3 MiB).

Consulta (mesma resposta nas duas: **500.338 compras**):

```sql
SELECT count(*) AS compras, sum(price) AS receita
FROM <tabela>
WHERE event_type = 'purchase'
```

| Organização | Bytes escaneados | Tempo (Athena) | Custo por consulta |
|---|---|---|---|
| A: JSON, sem partição | **653.966.625 B (623,7 MiB)** | 1.342 ms / 1.853 ms | US$ 0,0030 |
| B: Parquet particionado | **2.121.647 B (2,0 MiB)** | 632 ms / 871 ms | US$ 0,00005 (mínimo de 10 MB) |
| Controle: B sem filtro de partição (`SELECT count(*), sum(price) FROM silver_events`) | 21.201.242 B (20,2 MiB) | 1.301 ms | US$ 0,0001 |

(duas execuções de cada consulta, nos horários registrados pelo script `athena.sh`)

**B escaneou 308× menos bytes que A e foi ~2× mais rápida.** A diferença tem duas
causas, separadas pela consulta de controle:

1. **Formato colunar (A → controle: 31× menos bytes).** No JSON, cada linha guarda
   os 6 campos como texto, com os nomes das chaves repetidos em todas as linhas. Para
   ler `price` e `event_type`, o Athena precisa ler e parsear o arquivo inteiro. No
   Parquet, cada coluna fica num bloco separado e comprimido, e o motor lê só a coluna
   `price` (a contagem usa os metadados do arquivo). Os demais campos
   (`event_id`, `user_id`, `ts`...) nem são lidos.
2. **Poda de partições (controle → B: mais 10× menos bytes).** O filtro
   `event_type = 'purchase'` é resolvido **pelo catálogo, antes de ler dados**: o
   Athena só abre a pasta `event_type=purchase/` (~10% dos eventos) e ignora
   view e add_to_cart.

O tempo cai menos que os bytes porque, abaixo de alguns MB, o tempo é dominado pelo
custo fixo de planejar a consulta e abrir arquivos no S3, e não pela leitura.

**Efeito colateral medido (precisão):** a soma em `double` sobre o JSON retornou
`127579287.65000004` numa execução e `127579287.65000002` na outra (a ordem de soma
paralela muda o arredondamento). Na silver, com `DECIMAL(12,2)`, o resultado foi
`127579287.65` nas duas. A organização B é mais barata e também mais correta.

**Limitação:** a partição por `event_type` só ajuda consultas que filtram por essa
coluna. Para consultas por período, particionaria por `year/month` da data do evento.


## 5. IAM de menor privilégio (descrição, nada criado no Lab)

A LabRole é ampla (acesso a muitos serviços). Em produção, o job teria uma role
própria, assumível só pelo Glue, com **apenas** isto:

**Política de confiança** (quem pode assumir a role):

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": { "Service": "glue.amazonaws.com" },
    "Action": "sts:AssumeRole",
    "Condition": { "StringEquals": { "aws:SourceAccount": "<conta>" } }
  }]
}
```

**Política de permissões** (`<bucket>` = bucket do data lake):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "LerRaw",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::<bucket>/raw/*"
    },
    {
      "Sid": "LerScriptDoJob",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::<bucket>/scripts/etl_job.py"
    },
    {
      "Sid": "ListarSoOsPrefixosUsados",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::<bucket>",
      "Condition": { "StringLike": { "s3:prefix": [
        "raw/*", "silver/*", "gold/*", "quarentena/*", "metricas/*", "tmp/*"
      ] } }
    },
    {
      "Sid": "EscreverCamadasTratadas",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "Resource": [
        "arn:aws:s3:::<bucket>/silver/*",
        "arn:aws:s3:::<bucket>/gold/*",
        "arn:aws:s3:::<bucket>/quarentena/*",
        "arn:aws:s3:::<bucket>/metricas/*",
        "arn:aws:s3:::<bucket>/tmp/*"
      ]
    },
    {
      "Sid": "LogsDoJob",
      "Effect": "Allow",
      "Action": ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"],
      "Resource": "arn:aws:logs:us-east-1:<conta>:log-group:/aws-glue/*"
    },
    {
      "Sid": "MetricasDoJob",
      "Effect": "Allow",
      "Action": "cloudwatch:PutMetricData",
      "Resource": "*",
      "Condition": { "StringEquals": { "cloudwatch:namespace": "Glue" } }
    }
  ]
}
```

Por que cada item:
- **raw só leitura:** a raw é a fonte imutável. Sem `PutObject`/`DeleteObject`
  nela, nem um bug do job consegue corromper a origem.
- **`DeleteObject` em silver/gold/quarentena:** necessário porque o job grava com
  `mode("overwrite")`, que apaga os arquivos anteriores do prefixo.
- **`tmp/` e `metricas/`:** `--TempDir` do Glue e o arquivo de métricas da execução.
- **`ListBucket` com condição de prefixo:** o Spark lista diretórios para ler e
  sobrescrever, mas o job não enxerga outros prefixos do bucket.
- **Logs só em `/aws-glue/*`:** os grupos que o Glue usa (`/aws-glue/jobs/...`).
- **Sem permissões de Glue Data Catalog:** o job lê e grava caminhos S3 diretamente.
  Quem escreve no catálogo é o crawler, com uma role separada que precisa de
  `s3:GetObject`/`ListBucket` em `gold/*` e `glue:GetDatabase`, `glue:GetTable`,
  `glue:CreateTable`, `glue:UpdateTable`, `glue:BatchCreatePartition` e
  `glue:BatchGetPartition` restritos ao banco `mercadofacil_gold`
  (`arn:aws:glue:us-east-1:<conta>:catalog`, `.../database/mercadofacil_gold`,
  `.../table/mercadofacil_gold/*`).
- **Analistas (Athena):** outra role, com leitura só de `gold/*`, escrita só em
  `athena-results/*` e uso do workgroup `mercadofacil-wg`. Nunca raw ou silver
  (minimização, LGPD).
- **Criptografia:** com SSE-S3 (usado aqui) nada muda. Com SSE-KMS, acrescentar
  `kms:Decrypt`/`kms:GenerateDataKey` na chave do bucket.
