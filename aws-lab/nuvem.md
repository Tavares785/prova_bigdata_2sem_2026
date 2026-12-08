# Nuvem: ingestão e ETL na AWS (Learner Lab)

**Estado em 2026-12-07.**
* **Base local, verificada:** Terraform `fmt -check` e `validate` passando (EV-TF-01); job testado regra a regra (EV-TST-14); job executado localmente sobre 20 000 e 5 000 000 eventos, com a gold igual ao estágio `sql` (EV-LOC-03).
* **No Learner Lab, sessão de 2026-12-07:** `terraform plan` e `apply` concluídos; dataset em escala no S3; job Glue em `SUCCEEDED` com volume pequeno e com volume completo. Ver "Execução no Learner Lab", abaixo.
* **Encerramento:** `terraform destroy` concluído (evidência 6). O estado local ficou vazio e o bucket foi removido pela AWS CLI (`delete-bucket`).

## Execução no Learner Lab (2026-12-07)

| Hora (-03:00) | Passo | Resultado |
|---|---|---|
| 18:42 | `aws sts get-caller-identity` | `assumed-role/voclabs/...`, `us-east-1` (evidência 1) |
| — | `aws iam get-role --role-name LabRole` | **AccessDenied** pela política `voc-cancel-cred`. O Lab nega a leitura do IAM, então o ARN da LabRole foi montado no formato `arn:aws:iam::<conta>:role/LabRole`. O Glue usa a role sem precisar lê-la |
| — | `aws s3 ls` | o bucket `mercadofacil-fernanda` já existia, criado às 16:16 por um `apply` anterior, pelo provisionador `local-exec` + AWS CLI. **Isso valida no Lab o contorno do `aws_s3_bucket` bloqueado**: o `create-bucket` pela CLI não é negado pela SCP |
| — | `terraform plan -out=tfplan` | `Plan: 2 to add, 2 to change, 0 to destroy`. O bloco `moved` reaproveitou o bucket; job e crawler novos |
| 19:31:41 a 19:31:47 | `terraform apply tfplan` | `Apply complete! Resources: 2 added, 2 changed, 0 destroyed`, com os 6 outputs (evidência 2) |
| ~19:35 | job com 20 000 eventos (1ª execução) | **FAILED, `SystemExit: 0`**, após 99 s. O Glue trata qualquer `sys.exit()` como falha, mesmo com código 0. Corrigido em `etl_job.py`: só sai explicitamente em caso de erro |
| ~19:39 | job com 20 000 eventos (2ª execução) | **SUCCEEDED, 79 s**, 3 workers; as 3 tabelas gravadas em `gold/` |
| 19:43 a 19:44 | `aws s3 sync aws-lab/data/escala/ s3://<bucket>/raw/` | `Total Objects: 7`, `Total Size: 938.7 MiB` (local: 984 256 527 B = 938,66 MiB) (evidência 3) |
| até 20:18 | job com 5 000 000 eventos | **SUCCEEDED, `ExecutionTime` 147 s**, Glue 4.0, 3 × G.1X; `silver/events/` com 115 objetos e 100 699 990 B (evidência 4) |
| depois de 20:18 | crawler da gold e Athena: `SELECT category, revenue FROM receita_por_categoria ORDER BY category` (0,15 KB verificados, 389 ms) | casa 25766547.13, eletronicos 25745953.17, esporte 25076682.32, livros 25315759.77, moda 25674345.26. **Idêntico, centavo a centavo, ao job local e ao estágio `sql` sobre os mesmos dados** (EV-LOC-03) (evidência 5) |
| ~21:05 | Athena: layout A (JSON) e layout B (Parquet por `mes`), mesma consulta de janeiro de 2024 | A: 623,67 MB verificados, 1,779 s. B: 406,45 KB, 0,682 s. Contagens idênticas (44 640 eventos) (evidências 7 e 8; seção 3) |
| ~21:20 | `aws s3 rm --recursive` e `terraform destroy` | job, crawler e banco removidos |
| até 21:41:37 | `terraform destroy` do recurso restante (`terraform_data.bucket`) | `Destroy complete! Resources: 1 destroyed`; o provisionador rodou `aws s3api delete-bucket` sem erro, com o bucket já vazio (evidência 6) |

Arquivos: `infra/` (Terraform), `job/etl_job.py` (PySpark), `scripts/` (bash), `REGRAS_SILVER.md` e `evidencias/` (prints, preenchidos só com execução real).

## 1. Reprodução

Pré-requisitos: Terraform ≥ 1.5, AWS CLI v2, bash, Docker. As credenciais da sessão vêm de **AWS Details → Show** e são exportadas no terminal. Nunca entram em arquivo versionado.

```bash
# 0. credenciais da sessão do Lab (cole no terminal, não em arquivo versionado)
export AWS_ACCESS_KEY_ID=... AWS_SECRET_ACCESS_KEY=... AWS_SESSION_TOKEN=...
export AWS_DEFAULT_REGION=us-east-1
date -Iseconds; aws sts get-caller-identity          # evidência 1 (LabRole/voclabs)

# 1. variáveis do aluno (terraform.tfvars é ignorado pelo git)
cp aws-lab/infra/terraform.tfvars.example aws-lab/infra/terraform.tfvars
#    preencha lab_role_arn = "arn:aws:iam::<conta>:role/LabRole" e bucket_name

# 2. infraestrutura
terraform -chdir=aws-lab/infra init
terraform -chdir=aws-lab/infra fmt -check
terraform -chdir=aws-lab/infra validate
terraform -chdir=aws-lab/infra plan -out=tfplan
date -Iseconds; terraform -chdir=aws-lab/infra apply tfplan; date -Iseconds   # evidência 2

# 3. dados: primeiro volume pequeno, depois o completo
aws-lab/scripts/gerar_dados.sh 20000         # ~2,5 MB de events.jsonl
aws-lab/scripts/upload.sh                    # sync para raw/ + script do job
aws-lab/scripts/executar_job.sh              # espera SUCCEEDED
aws-lab/scripts/gerar_dados.sh               # 5 000 000 eventos (938,66 MiB no total)
aws-lab/scripts/upload.sh                    # evidência 3 (s3 ls --summarize)
aws-lab/scripts/executar_job.sh              # evidência 4 (SUCCEEDED)

# 4. catálogo e consulta
aws-lab/scripts/executar_crawler.sh
aws-lab/scripts/consulta_athena.sh "SELECT category, revenue FROM receita_por_categoria ORDER BY category"   # evidência 5

# 5. fim de CADA sessão: esvaziar (pede o nome do bucket digitado) e destruir
aws-lab/scripts/teardown.sh                  # evidência 6 (Destroy complete!)
```

**Execução local do job, sem AWS** (no container da prova):

```bash
python gerar_dados.py --modo escala --seed 42 --volume 20000 --saida aws-lab/data/pequeno
python aws-lab/scripts/run_local.py --raw aws-lab/data/pequeno --saida /tmp/etl-local
python -m pytest -q tests/test_etl_job.py
```

### Restrições do Learner Lab e como foram contornadas

| Restrição | Contorno |
|---|---|
| `aws_s3_bucket` bloqueado por SCP | `terraform_data` com `local-exec` chamando a AWS CLI: `create-bucket` e `put-public-access-block` (4 bloqueios) na criação; `delete-bucket` na destruição. O Terraform não lê o bucket como recurso S3, então nenhuma chamada de leitura do recurso nativo (como `GetBucketAccelerateConfiguration`) é feita. Alternativas descartadas: `aws_s3control_bucket` (é S3 on Outposts, exige `outpost_id`), `aws_s3_directory_bucket` (S3 Express One Zone, zona única, sem garantia de Glue/Athena) e CloudFormation (não esvazia o bucket e não foi confirmado no Lab). **Validado no Lab em 2026-12-07:** o bucket foi criado pela CLI e o `apply` concluiu (ver a tabela da execução). |
| Bucket esvaziado e removido no `destroy` | Variável `esvaziar_bucket_no_destroy` (padrão `false`). Com `false`, o `delete-bucket` falha se houver objetos, e nada é apagado sem decisão explícita. O esvaziamento é feito por `scripts/esvaziar_bucket.sh`, que exige digitar o nome do bucket, ou pelo `teardown.sh`. Com `true`, o próprio `destroy` roda `aws s3 rm --recursive` e depois `delete-bucket`, como o README pede. |
| Não pode criar roles nem políticas IAM | O job e o crawler usam a `LabRole` por ARN (`var.lab_role_arn`). A variável **rejeita** ARNs de sessão (`arn:aws:sts::...:assumed-role/...`) e aceita só `arn:aws:iam::<conta>:role/LabRole`. |
| `awsglue` não existe localmente | O job usa `argparse.parse_known_args` em vez de `getResolvedOptions` e ignora os argumentos que o Glue acrescenta (`--JOB_NAME`, etc.). É o mesmo arquivo no Glue e no container. |
| Sessão de ~4 h e credenciais temporárias | Volume pequeno primeiro, `timeout = 60` min no job, `max_retries = 0` e `teardown.sh` ao fim de cada sessão. Credenciais ficam em `~/.aws/credentials`, fora do repositório. |
| `iam:GetRole` negado (`voc-cancel-cred`) | O ARN da LabRole é informado no formato fixo `arn:aws:iam::<conta>:role/LabRole`, sem ler o IAM. |
| Glue trata `sys.exit(0)` como falha | O script não chama `sys.exit()` em caso de sucesso. |

**Estado local do Terraform.** O `apply` anterior (bucket e banco) continuava válido no Lab. O bloco `moved` em `main.tf` renomeou `terraform_data.s3_bucket` para `terraform_data.bucket` sem recriar o bucket. Note que os recursos do Learner Lab **não** somem quando a sessão expira: é preciso o `destroy`.

## 2. Custo e dimensionamento

### Medições usadas como base

| Medida | Valor | Fonte |
|---|---:|---|
| **Glue 4.0, 3 × G.1X, 5 000 000 eventos (`events.jsonl` de 653 947 457 B)** | **147 s** de `ExecutionTime`, `SUCCEEDED` | execução no Learner Lab, 2026-12-07, de 20:15 a 20:18 (evidência 4) |
| DPU-hora consumidas nessa execução | 3 × 147 / 3 600 = **0,1225 DPU-h** → US$ 0,054 | — |
| Vazão no Glue | 653 947 457 B / 0,1225 DPU-h = **5,34 GB por DPU-hora** | inclui o worker do driver e a partida, então é conservadora |
| Glue, volume pequeno (20 000 eventos) | 79 s | mesma sessão (o tempo é quase todo de partida) |
| Job local sobre os mesmos 5 M eventos (8 vCPU, 2 GB de heap) | 1 119,06 s | EV-LOC-03 |
| Silver / raw no Glue | 100 699 990 / 653 947 457 B = 0,154, em 115 objetos (1 por mês) | `aws s3 ls --summarize` |

O Glue foi **7,6 vezes mais rápido** que o container local. Cada executor G.1X tem 16 GB, enquanto a VM local tem 3,96 GB para tudo e grava em disco o que não cabe na memória. Por isso a estimativa anterior, que extrapolava a medição local, foi substituída pelo número real.

### Workers do job

No Glue, um dos workers é o driver. Com `G.1X` (1 DPU = 4 vCPU e 16 GB cada):

| Configuração | Executores | Tempo (5 M eventos) | Custo por execução (US$ 0,44/DPU-h) |
|---|---:|---:|---:|
| **3 × G.1X (escolhido)** | 2 (8 vCPU) | **147 s, medido** | 3 × 147 / 3 600 × 0,44 = **0,054** |
| 2 × G.1X (mínimo) | 1 (4 vCPU) | ~294 s, estimado (metade dos executores) | 2 × 294 / 3 600 × 0,44 = 0,072 |
| 2 × G.2X | 1 (8 vCPU) | ~147 s, estimado | 4 × 147 / 3 600 × 0,44 = 0,072 |

**Escolha: 3 × G.1X.** Com 2 workers só um executa tarefas, e a execução fica mais lenta e mais cara. O G.2X custa mais pelo mesmo número de vCPU. O job não precisou de mais memória: terminou em 147 s sem erro. O `timeout = 60` min sobra com folga, e a execução cabe muitas vezes numa sessão de 4 h.

### Custo de ponta a ponta: 1 TB por base

**Premissas.**
* Quatro bases de 1 TB cada (eventos, produtos, reviews, features) chegam em `raw/` (4 TB). O pipeline desta solução processa eventos e produtos; reviews e features só são armazenados em `raw/`, porque o job não os lê.
* **Uma execução completa por mês**, que reprocessa 1 TB de eventos e faz o join com o catálogo (1 TB).
* Tempo extrapolado linearmente da vazão **medida no Glue**: 10¹² B / 5,34 × 10⁹ B por DPU-h = **187,3 DPU-h**. Acrescento **20%** para o join com o catálogo de 1 TB, que não foi medido nessa escala (no Lab o catálogo tinha 2,4 MB): **224,8 DPU-h por execução**. Na prática seriam dezenas de workers, e o tempo total depende de quantos.
* Silver = 15,4% de 1 TB de eventos = 154 GB; gold < 1 GB.
* Retenção: todo o conteúdo fica em S3 Standard o mês inteiro.
* Athena, por mês: 1 000 consultas na gold (mínimo de 10 MB cada); 100 consultas na silver filtradas por um mês e 3 de 8 colunas (cerca de 0,5 GB cada); 10 varreduras completas da silver (156 GB cada, arredondado para cima).
* Upload com partes multipart de 8 MB (padrão da AWS CLI).

**Preços.** Price List API da AWS, região `us-east-1`, consultada em **2026-12-07** (arquivos `https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/<serviço>/current/us-east-1/index.json`, publicações de 2026-11-29 para S3 e 2026-12-01 para Glue e Athena). Conferidos com as páginas públicas https://aws.amazon.com/glue/pricing/ (mesma data), https://aws.amazon.com/s3/pricing/ e https://aws.amazon.com/athena/pricing/.

| Componente | Preço unitário | Conta | US$/mês |
|---|---|---|---:|
| S3 Standard: raw 4 000 GB + silver 156 GB + gold ~1 GB | US$ 0,023/GB-mês (primeiros 50 TB) | 4 157 × 0,023 | 95,61 |
| S3 PUT do upload | US$ 0,005 por 1 000 | 4 × 10¹² / 8 388 608 = 476 837 PUT → × 0,005 / 1 000 | 2,38 |
| S3 GET do job e do Athena | US$ 0,0004 por 1 000 (0,004 por 10 000) | ~10 000 GET (splits de 128 MB) | < 0,01 |
| **Glue ETL (`glueetl`, Glue 4.0)** | US$ 0,44/DPU-h | 224,8 DPU-h × 0,44 | **98,91** |
| Glue crawler (3 tabelas gold) | US$ 0,44/DPU-h | premissa: 2 DPU × 0,5 h (exemplo da página de preços; a gold tem 3 arquivos) | 0,44 |
| Glue Data Catalog | 1º milhão de objetos e de requisições grátis | 1 banco, ~5 tabelas | 0,00 |
| Athena | US$ 5,00/TB escaneado | gold: 1 000 × 10 MB = 0,01 TB; silver: 100 × 0,51 GB = 0,051 TB; varreduras: 10 × 0,156 TB = 1,56 TB → 1,621 TB × 5 | 8,11 |
| **Total por mês** | | | **≈ 205,45** |

Ficaram fora do total: CloudWatch Logs do job (não consultei o preço; o volume de log de uma execução por mês é pequeno) e transferência de dados, que é gratuita dentro da região, entre S3, Glue e Athena.

**O que domina o custo.** O Glue representa **48%** (98,91 de 205,45), e o armazenamento S3, **47%** (95,61). O Athena pesa pouco porque a gold é pré-agregada e a silver é colunar e particionada. Se a execução completa fosse **diária**, o Glue iria para 30 × 98,91 = **US$ 2 967,30/mês** e passaria a dominar com folga.

**O que eu mudaria para reduzir.**
1. **Processamento incremental por mês:** processar só a partição nova de `raw/`, em vez de reprocessar 1 TB. Com ingestão mensal, o volume por execução cai para o volume do mês.
2. **Ler `events.parquet` em vez de `events.jsonl`:** na escala, o Parquet tem 13,6% dos bytes do JSONL (EV-LOC-04), e interpretar JSON é a etapa que mais consome CPU. O ganho real precisa ser medido.
3. **Glue Flex** para execuções sem prazo: US$ 0,29/DPU-h na mesma lista de preços, ou seja, 224,8 × 0,29 = US$ 65,19 (−34%).
4. **Armazenamento:** o `raw/` em JSON é 47% do custo. Ciclo de vida para uma classe mais barata depois do processamento, ou guardar o raw já comprimido (gzip). O preço dessas classes não foi consultado.

## 3. Organização física dos dados (Athena)

**Mesma tabela, duas organizações.** É a tabela de eventos em escala (5 000 000 eventos):
* **Layout A:** `events_layout_a`, o `events.jsonl` original em JSON, sem partição (`s3://<bucket>/athena/layout_a/`, cópia de `raw/events.jsonl`, 653 947 457 B).
* **Layout B:** `events_layout_b`, a silver gerada pelo job: Parquet Snappy particionado por `mes` (`s3://<bucket>/silver/events/`, 115 objetos, 100 699 990 B).

**DDL usado** (Athena v3, banco `mercadofacil_gold`):

```sql
CREATE EXTERNAL TABLE mercadofacil_gold.events_layout_a (event_id string, user_id bigint, product_id bigint, event_type string, price double, ts bigint)
ROW FORMAT SERDE 'org.openx.data.jsonserde.JsonSerDe' LOCATION 's3://<bucket>/athena/layout_a/';

CREATE EXTERNAL TABLE mercadofacil_gold.events_layout_b (event_id string, user_id bigint, product_id bigint, event_type string, price decimal(18,2), ts bigint, dt date)
PARTITIONED BY (mes string) STORED AS PARQUET LOCATION 's3://<bucket>/silver/events/';
MSCK REPAIR TABLE mercadofacil_gold.events_layout_b;
```

**Mesma consulta** (eventos e receita de janeiro de 2024). No layout B entra também o filtro da partição, que é o jeito de consultar esse layout:

```sql
SELECT event_type, COUNT(*) AS eventos, SUM(price) AS receita
FROM <tabela>
WHERE ts BETWEEN 1704067200 AND 1706745599      -- janeiro de 2024 em UTC
  [AND mes = '2024-01']                         -- só no layout B
GROUP BY event_type ORDER BY event_type;
```

**Resultado no Athena** (Learner Lab, 2026-12-07; evidências 7 e 8):

| | Layout A (JSON, sem partição) | Layout B (Parquet, por `mes`) | B / A |
|---|---:|---:|---:|
| **Dados verificados** | **623,67 MB** | **406,45 KB** | 0,064% (~1 570 vezes menos; o console usa unidades binárias: 623,67 MB ≈ os 653 947 457 B do arquivo) |
| Tempo de execução | 1,779 s | 0,682 s | 38% (2,6 vezes mais rápido) |
| Tempo na fila | 102 ms | 92 ms | — |
| Custo da consulta (US$ 5/TB) | US$ 0,0031 | US$ 0,00005 (é cobrado o mínimo de 10 MB) | — |
| `add_to_cart` | 13 364 / 3384744.460000017 | 13 364 / 3384744.46 | igual |
| `purchase` | 4 439 / 1129799.9299999988 | 4 439 / 1129799.93 | igual |
| `view` | 26 837 / 6856805.169999994 | 26 837 / 6856805.17 | igual |

As contagens são idênticas e somam 44 640 eventos, exatamente 31 dias × 1 440 eventos por dia, porque o gerador emite um evento por minuto. A receita só difere no arredondamento: no A, `price` é `double` (erro de ponto flutuante, 3384744.460000017); no B é `decimal(18,2)`, convertido pela silver.

A consulta da gold (`receita_por_categoria`, evidência 5) verificou **0,15 KB** em 389 ms: a tabela pré-agregada tem 5 linhas.

**Por que a diferença ocorre.** Há três mecanismos, e todos atuam no layout B:
1. **Poda de partição:** o filtro `mes = '2024-01'` faz o Athena ler 1 dos 115 diretórios. Os outros 114 nem são abertos.
2. **Formato colunar:** dentro da partição, o Parquet permite ler só as colunas usadas (`event_type`, `price`, `ts`: 3 de 8). O JSON obriga a ler e interpretar a linha inteira de todos os 5 milhões de eventos, mesmo os que o `WHERE` descarta.
3. **Compressão:** a partição de janeiro tem ~0,9 MB comprimidos. O JSON não é comprimido, e o arquivo de 623,67 MB é lido do início ao fim.

O tempo diminuiu menos que o volume (2,6 vezes contra ~1 570 vezes) porque, com dados tão pequenos, o tempo do Athena é dominado pelo custo fixo de planejar a consulta e iniciar os trabalhadores. A diferença de custo e de tempo cresceria com o volume: com 1 TB de eventos em JSON, cada consulta custaria US$ 5,00. No layout B, a mesma consulta de um mês leria 1 das 115 partições, e só 3 das 8 colunas.

## 4. IAM de menor privilégio

Descrição para produção. **Nada disso é criado no Lab**, que só permite a `LabRole`. Uma role equivalente para o job (`mercadofacil-etl-role`, confiança em `glue.amazonaws.com`) teria apenas:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {"Sid": "LerRawEScript", "Effect": "Allow", "Action": ["s3:GetObject"],
     "Resource": ["arn:aws:s3:::<bucket>/raw/*", "arn:aws:s3:::<bucket>/scripts/etl_job.py"]},
    {"Sid": "ListarSoPrefixosUsados", "Effect": "Allow", "Action": ["s3:ListBucket"],
     "Resource": "arn:aws:s3:::<bucket>",
     "Condition": {"StringLike": {"s3:prefix": ["raw/*", "silver/*", "quarentena/*", "gold/*", "tmp/*"]}}},
    {"Sid": "EscreverSilverGoldQuarentena", "Effect": "Allow",
     "Action": ["s3:PutObject", "s3:DeleteObject"],
     "Resource": ["arn:aws:s3:::<bucket>/silver/*", "arn:aws:s3:::<bucket>/quarentena/*",
                  "arn:aws:s3:::<bucket>/gold/*", "arn:aws:s3:::<bucket>/tmp/*"]},
    {"Sid": "LogsDoJob", "Effect": "Allow",
     "Action": ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"],
     "Resource": "arn:aws:logs:us-east-1:<conta>:log-group:/aws-glue/*"},
    {"Sid": "MetricasDoJob", "Effect": "Allow", "Action": ["cloudwatch:PutMetricData"], "Resource": "*",
     "Condition": {"StringEquals": {"cloudwatch:namespace": "Glue"}}}
  ]
}
```

* **Sem** `s3:PutObject` em `raw/`: o job não altera o dado original. **Sem** `s3:DeleteBucket` nem acesso a outros buckets.
* O `DeleteObject` em `silver/`, `gold/` e `quarentena/` existe porque o `mode("overwrite")` do Spark apaga a saída anterior.
* O **crawler** teria uma role separada: `s3:GetObject` e `s3:ListBucket` só em `gold/*`, mais `glue:GetDatabase`, `glue:GetTable`, `glue:CreateTable`, `glue:UpdateTable`, `glue:BatchCreatePartition` e `glue:BatchGetPartition` restritos a `arn:aws:glue:us-east-1:<conta>:catalog`, `database/mercadofacil_gold` e `table/mercadofacil_gold/*`, e os mesmos logs.
* **Analistas** (Athena): `s3:GetObject` em `gold/*`, escrita só em `athena-resultados/`, `athena:StartQueryExecution`/`GetQueryResults` num *workgroup* com limite de bytes escaneados por consulta, e leitura do catálogo só de `mercadofacil_gold`.
* O **upload** (pessoa ou CI) só tem `s3:PutObject` em `raw/*` e `scripts/*`.
