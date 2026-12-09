# Parte B: nuvem (AWS Academy Learner Lab, us-east-1)

Pipeline: **raw** (S3, arquivos do gerador sem alteração) → **Glue Job**
(PySpark) → **silver** (Parquet tipado e validado) + **quarentena** →
**gold** (2 tabelas de negócio) → **crawler** (catálogo) → **Athena**.
Infra em `aws-lab/infra/` (Terraform, provider aws 5.31.0), job em
`aws-lab/job/`, scripts em `aws-lab/scripts/`.

## Propósito de cada camada

| Camada | Prefixo | O que tem | Por que existe |
|---|---|---|---|
| raw | `raw/<base>/<formato>/` | os arquivos do `gerar_dados.py`, byte a byte | cópia fiel da origem: permite reprocessar quando uma regra muda, sem pedir os dados de novo. Uma pasta por formato para o Athena não misturar JSON com Parquet na mesma tabela |
| silver | `silver/{events,products,reviews}/` | Parquet tipado, deduplicado e validado; eventos particionados por `ano`/`mes` | fonte confiável e barata de consultar: tipos corretos, dinheiro em `DECIMAL(12,2)`, colunar e particionada |
| quarentena | `quarentena/<base>/` | rejeitados com valor original e `motivo` | nada é descartado em silêncio: o volume de cada problema fica mensurável e o registro pode ser corrigido e reprocessado |
| gold | `gold/{receita_por_categoria,funil_por_categoria}/` | agregados de negócio, poucos KB | o que o painel e a área de negócio consultam; minúscula, então cada consulta no Athena custa o mínimo |

Tabelas gold:

- `receita_por_categoria` (obrigatória): soma de `events.price` dos
  `purchase`, join com `products` por `product_id`, agrupada por `category`.
  É a mesma regra do estágio `sql` da Parte A, e o teste
  `test_gold_igual_ao_estagio_sql_na_amostra` confere valor a valor.
- `funil_por_categoria`: views, add_to_cart, purchases, taxa de carrinho,
  taxa de conversão e ticket médio por categoria. A receita diz **quanto**
  cada categoria vende; o funil diz **onde** ela perde o cliente (muita view
  e pouca compra pede ação de preço ou de página, não de tráfego). Com 5
  categorias e 3 tipos de evento ela continua pequena, mas responde a uma
  pergunta que a receita sozinha não responde.

---

## 1. Reprodução (do zero ao destroy)

Pré-requisitos no WSL: Terraform >= 1.5, AWS CLI v2, Python 3.10 com o
`requirements.txt` (ou o container da Parte A para a execução local).

### 1.1 Credenciais do Lab (nunca no repositório)

No Learner Lab: **Start Lab** → **AWS Details** → **AWS CLI: Show**. Copie o
bloco para `~/.aws/credentials` **no WSL** (fora do repositório):

```bash
mkdir -p ~/.aws && nano ~/.aws/credentials     # cole o bloco [default] inteiro
export AWS_REGION=us-east-1 AWS_DEFAULT_REGION=us-east-1
aws sts get-caller-identity                    # deve mostrar assumed-role/voclabs/...
```

As credenciais expiram com a sessão (cerca de 4 h). Ao abrir outra sessão,
cole o bloco novo no mesmo arquivo. Como alternativa, exporte
`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` e `AWS_SESSION_TOKEN` só no
terminal. Os arquivos `.aws/`, `credentials`, `.env`, `*.tfvars` e
`*.tfstate` estão no `.gitignore`.

### 1.2 Execução local (sem AWS)

```bash
python -m pytest aws-lab/tests -q                     # regras + gold vs. estágio sql
bash aws-lab/scripts/rodar_local.sh sujos             # dados sujos de propósito
bash aws-lab/scripts/rodar_local.sh 100000            # 100 mil eventos + comparação com ./run.sh sql
# no container da Parte A:
docker build -t mercadofacil .
docker run --rm -v "$PWD":/app mercadofacil bash aws-lab/scripts/rodar_local.sh 100000
```

### 1.3 Na AWS

```bash
# dados (pequeno primeiro; depois sem argumento = 5 milhões)
bash aws-lab/scripts/gerar_escala.sh 200000

# infraestrutura
cp aws-lab/infra/terraform.tfvars.example aws-lab/infra/terraform.tfvars   # edite ARN da LabRole e bucket
terraform -chdir=aws-lab/infra init
terraform -chdir=aws-lab/infra fmt -check
terraform -chdir=aws-lab/infra validate
terraform -chdir=aws-lab/infra plan -out=tfplan
terraform -chdir=aws-lab/infra apply tfplan
terraform -chdir=aws-lab/infra output

# pipeline
bash aws-lab/scripts/upload_raw.sh                    # raw + volume (evidência 3)
bash aws-lab/scripts/rodar_job.sh                     # até SUCCEEDED (evidência 4)
bash aws-lab/scripts/rodar_crawler.sh                 # tabelas gold no catálogo
bash aws-lab/scripts/consultar_athena.sh aws-lab/scripts/consultas/01_gold_receita_por_categoria.sql   # evidência 5
bash aws-lab/scripts/consultar_athena.sh aws-lab/scripts/consultas/02_gold_funil_por_categoria.sql

# sempre no fim da sessão
terraform -chdir=aws-lab/infra destroy                # esvazia o bucket e remove tudo (evidência 6)
```

O ARN da LabRole é `arn:aws:iam::<conta>:role/LabRole`. A conta sai de
`aws sts get-caller-identity --query Account --output text`.

---

## 2. Custo e dimensionamento

### 2.1 Workers do Glue Job

**Escolha: `G.1X` × 2** (2 DPU; cada G.1X = 1 DPU = 4 vCPU e 16 GB).

- O dataset padrão (5 milhões de eventos) tem cerca de 650 MB de
  `events.jsonl`, 35 MB de `products.json` e 150 MB de `reviews.jsonl`
  (medido: 100 mil eventos geram 12,9 MB, 0,70 MB e 2,97 MB). São menos de
  1 GB de entrada. Com 2 G.1X são 8 vCPU e 32 GB, bem acima do que um volume
  desses ocupa (a silver de eventos fica em cerca de 125 MB).
- 2 é o **mínimo** do Glue 4.0. Com essa entrada, mais workers só somariam a
  partida de cada executor ao tempo cobrado: o custo do Glue é
  `DPU × tempo`, e o tempo fixo (alocação e início do Spark) não diminui com
  mais workers.
- `G.2X` (2 DPU por worker) só valeria se houvesse estouro de memória, por
  exemplo com shuffle grande na deduplicação. Não é o caso com 50 usuários e
  5 milhões de linhas.
- No cenário de 1 TB a escolha muda (seção 2.3): o número de DPU-hora quase
  não depende do número de workers, mas o **tempo de relógio** sim. Por isso
  lá a recomendação é de 40 a 60 G.1X.

**Medições** (preencher após cada execução):

| Execução | Entrada | Workers | `ExecutionTime` (s) | DPU-hora = 2 × s / 3600 |
|---|---|---|---|---|
| Local, container/WSL, 4 núcleos | 100 mil eventos (16,6 MB) | – | 26 (com a partida do Spark) | – |
| Glue, volume pequeno | 200 mil eventos | 2 × G.1X | _preencher_ | _preencher_ |
| Glue, volume padrão | 5 milhões de eventos (≈ 0,83 GB) | 2 × G.1X | _preencher_ | _preencher_ |

### 2.2 Preços unitários (us-east-1, consultados em 09/12/2026)

| Item | Preço | Fonte |
|---|---|---|
| Glue ETL (Spark) | US$ 0,44 por DPU-hora, cobrança por segundo, mínimo de 1 min (Glue 2.0+) | https://aws.amazon.com/glue/pricing/ |
| Glue crawler | US$ 0,44 por DPU-hora | https://aws.amazon.com/glue/pricing/ |
| Data Catalog | 1 milhão de objetos e 1 milhão de requisições grátis por mês; acima: US$ 1,00 por 100 mil objetos | https://aws.amazon.com/glue/pricing/ |
| S3 Standard, armazenamento | US$ 0,023 por GB-mês (primeiros 50 TB) | https://aws.amazon.com/s3/pricing/ |
| S3 PUT/COPY/POST/LIST | US$ 0,005 por 1.000 | https://aws.amazon.com/s3/pricing/ |
| S3 GET | US$ 0,0004 por 1.000 | https://aws.amazon.com/s3/pricing/ |
| Transferência para o S3 (entrada) | grátis | https://aws.amazon.com/s3/pricing/ |
| Athena (SQL) | US$ 5 por TB escaneado, arredondado ao MB, mínimo de 10 MB por consulta; DDL e consultas com falha não são cobradas | https://aws.amazon.com/athena/pricing/ |

> No Learner Lab o custo real é abstraído (crédito do curso); a conta abaixo
> é teórica, com preços públicos de us-east-1. Confira os valores na página
> antes de entregar: as tabelas de preço mudam.

### 2.3 Cenário: 1 TB em cada base

**Premissas**

1. Cada base (eventos, produtos, reviews, features) tem 1 TB **no formato
   em que chega na raw** (JSON Lines/JSON; features em Parquet). Raw = 4 TB.
2. A razão raw → silver medida localmente (100 mil eventos) se mantém:
   eventos 0,197 (12,9 MB → 2,54 MB), produtos 0,083, reviews 0,087. A silver
   tem ≈ 0,367 TB. `features` não passa pela silver.
3. Retenção: raw e silver o mês inteiro em S3 Standard. Gold e quarentena
   são desprezíveis (KB; dados limpos).
4. **Vazão do Glue: 15 MB/s de entrada por DPU.** Esta é a premissa mais
   frágil, porque leitura de JSON, deduplicação com janela, join e escrita
   em Parquet custam caro. **Troque pelo valor medido**:
   `vazão = MB de entrada / (ExecutionTime × DPU)` da execução de 5 milhões.
5. Frequência: reprocessamento **diário completo** (30 execuções/mês) como
   pior caso, e uma alternativa incremental.
6. Crawler: 1 execução por job, só sobre a gold (KB), 10 min a 1 DPU.
   A página atual não informa mínimo; a premissa é conservadora.
7. Athena: 1.000 consultas/mês na gold (cada uma paga o mínimo de 10 MB) e
   500 consultas ad hoc/mês na silver de eventos, cada uma filtrando 1 mês.
   Com a mesma distribuição do gerador (≈ 115 meses), são ≈ 1,75 GB por mês.

**Conta**

| Etapa | Conta | US$/mês |
|---|---|---|
| S3 raw | 4 TB × 1.024 GB × 0,023 | 94,21 |
| S3 silver | 0,367 TB × 1.024 × 0,023 | 8,64 |
| S3 PUT na carga (partes de 8 MB) | 4 TB / 8 MB = 524.288 PUT × 0,005/1.000 | 2,62 (uma vez) |
| S3 GET/PUT do job | ordem de 10⁵ a 10⁶ requisições/mês | < 1 |
| Glue Job, 1 execução | 3 TB processados = 3.145.728 MB / 15 MB/s = 209.715 DPU-s = **58,25 DPU-h** × 0,44 | **25,63 por execução** |
| Glue Job, diário completo | 25,63 × 30 | **768,96** |
| Crawler | 1 DPU × 1/6 h × 0,44 × 30 | 2,20 |
| Data Catalog | 1 banco + 4 tabelas (silver com projeção de partições, sem objetos de partição) ≪ 1 milhão | 0,00 |
| Athena gold | 1.000 × 10 MB = 9,8 GB ≈ 0,0095 TB × 5 | 0,05 |
| Athena silver | 500 × 1,75 GB = 875 GB = 0,854 TB × 5 | 4,28 |
| **Total (diário completo)** | | **≈ 879** |
| **Total (incremental: 1/30 do volume por dia)** | Glue 25,63 + resto igual | **≈ 136** |

**Tempo de relógio por execução** (58,25 DPU-h): 29 h com 2 workers,
5,8 h com 10, 1,5 h com 40, ≈ 1 h com 60. O custo é praticamente o mesmo
(mesmos DPU-hora). Por isso, a 1 TB, usaria **40 a 60 G.1X** para caber numa
janela diária, ou **auto scaling** do Glue com teto nesse valor.

**O que domina o custo**

1. **Glue**, se o reprocessamento for completo todo dia (≈ 87% do total).
   Reprocessar 1 TB de histórico para somar um dia novo desperdiça 29/30 do
   processamento.
2. **S3 da raw** (4 TB), num modelo incremental (≈ 70% do total). Isso
   porque a raw guarda JSON sem compressão.
3. Athena é barato **porque** a silver é Parquet particionado. As mesmas
   500 consultas sobre o JSON da raw leriam 1 TB cada:
   500 × 1 TB × 5 = **US$ 2.500/mês**.

**Como reduzir**

- Processamento **incremental**: particionar a raw por data de chegada e
  usar job bookmarks, ou filtrar pela partição do dia (de ≈ US$ 769 para
  ≈ US$ 26 por mês no Glue).
- Comprimir a raw na chegada (gzip em JSON Lines reduz algo como 5 a 10
  vezes) e aplicar **lifecycle**: raw para S3 Standard-IA após 30 dias e
  Glacier após 90.
- Medir e ajustar a vazão: `G.2X` se houver spill para disco; auto scaling
  para não pagar workers ociosos.
- Versões mais novas do Glue (6.0 tem preço menor por DPU-hora); o
  enunciado fixa o 4.0.
- Athena: manter os filtros em `ano`/`mes`, selecionar só as colunas
  necessárias e definir limite de bytes escaneados por consulta no workgroup.

---

## 3. Organização física: mesma tabela, duas organizações

| | `raw_events` | `silver_events` |
|---|---|---|
| Formato | JSON Lines (texto, sem compressão) | Parquet colunar + Snappy |
| Partição | nenhuma | `ano`, `mes` (projeção de partições) |
| Tamanho (5 M eventos) | ≈ 650 MB | ≈ 125 MB (≈ 1,1 MB por mês) |

Consultas preparadas em `aws-lab/scripts/consultas/`:

| Par | raw | silver | O que testa |
|---|---|---|---|
| A | `03_raw_receita_janeiro_2025.sql` (filtro em `ts`) | `04_silver_receita_janeiro_2025.sql` (filtro em `ano`/`mes`) | partição + formato |
| B | `05_raw_soma_total.sql` | `06_silver_soma_total.sql` | só o formato colunar (sem filtro) |

Rodar cada uma com `bash aws-lab/scripts/consultar_athena.sh <arquivo>`. O
script mostra `BytesEscaneados` e `TempoMotorMs`. Rode cada consulta 2 vezes
e anote a segunda (a primeira pode incluir aquecimento).

**Resultados** (preencher com os números do Athena, dataset de 5 milhões):

| Consulta | Bytes escaneados | Tempo do motor (ms) | Custo (US$ 5/TB, mín. 10 MB) |
|---|---|---|---|
| A raw | _preencher_ | _preencher_ | |
| A silver | _preencher_ | _preencher_ | |
| B raw | _preencher_ | _preencher_ | |
| B silver | _preencher_ | _preencher_ | |

**O que se espera, e por quê**

- **A raw** escaneia o arquivo inteiro (≈ 650 MB). Num JSON sem partição o
  `WHERE ts BETWEEN ...` só é avaliado **depois** de ler e decodificar cada
  linha: o Athena não tem como saber onde estão os eventos de janeiro/2025.
- **A silver** lê só `silver/events/ano=2025/mes=1/` (≈ 1,1 MB). A
  projeção de partições transforma o filtro em uma lista de prefixos S3
  antes de abrir qualquer arquivo (*partition pruning*). Dentro do arquivo o
  Parquet ainda lê só as colunas `event_type` e `price`. Diferença esperada:
  centenas de vezes menos bytes. Pelo mínimo de 10 MB, o custo da consulta
  na silver fica no piso.
- **B** isola o efeito do formato. As duas leem a tabela toda, mas em
  Parquet o Athena lê só a coluna `price`, comprimida, e usa estatísticas por
  bloco. No JSON precisa ler todas as colunas de todas as linhas como texto.
- O tempo cai menos que os bytes: há custo fixo de planejamento e de fila
  (centenas de ms), que domina consultas pequenas.
- Limitação: com 5 milhões de eventos espalhados por ≈ 115 meses, cada
  partição tem ≈ 1,1 MB, um arquivo pequeno para o S3/Athena (o ideal fica
  na faixa de 128 MB a 1 GB). Para esse volume, particionar só por `ano`
  daria arquivos de ≈ 12 MB. A partição por `mes` se justifica no cenário de
  1 TB (≈ 1,75 GB por mês) e nas consultas por mês do negócio.

---

## 4. IAM de menor privilégio (documentação, nada é criado no Lab)

A LabRole é ampla (serve a qualquer laboratório). Em produção, o job e o
crawler usariam uma role com trust policy para `glue.amazonaws.com` e apenas
as permissões abaixo (`<conta>` e `<bucket>` substituídos):

- leitura de `raw/` e `scripts/`, sem permissão de escrita na raw (que é
  imutável), com uma negação explícita como garantia;
- leitura e escrita (inclusive `DeleteObject`, que o Spark usa no
  `overwrite`) em `silver/`, `gold/`, `quarentena/`, `relatorios/` e `tmp/`;
- `ListBucket` restrito aos prefixos usados;
- logs do Glue no CloudWatch e métricas no namespace `Glue`;
- catálogo restrito ao banco `mercadofacil_db` e às suas tabelas.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListarSoPrefixosDoPipeline",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::<bucket>",
      "Condition": {
        "StringLike": {
          "s3:prefix": ["raw/*", "scripts/*", "silver/*", "gold/*", "quarentena/*", "relatorios/*", "tmp/*"]
        }
      }
    },
    {
      "Sid": "LerRawEScript",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": ["arn:aws:s3:::<bucket>/raw/*", "arn:aws:s3:::<bucket>/scripts/*"]
    },
    {
      "Sid": "EscreverCamadasDerivadas",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "Resource": [
        "arn:aws:s3:::<bucket>/silver/*",
        "arn:aws:s3:::<bucket>/gold/*",
        "arn:aws:s3:::<bucket>/quarentena/*",
        "arn:aws:s3:::<bucket>/relatorios/*",
        "arn:aws:s3:::<bucket>/tmp/*"
      ]
    },
    {
      "Sid": "RawImutavel",
      "Effect": "Deny",
      "Action": ["s3:PutObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::<bucket>/raw/*"
    },
    {
      "Sid": "LogsDoGlue",
      "Effect": "Allow",
      "Action": ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"],
      "Resource": "arn:aws:logs:us-east-1:<conta>:log-group:/aws-glue/*"
    },
    {
      "Sid": "MetricasDoGlue",
      "Effect": "Allow",
      "Action": "cloudwatch:PutMetricData",
      "Resource": "*",
      "Condition": { "StringEquals": { "cloudwatch:namespace": "Glue" } }
    },
    {
      "Sid": "CatalogoDoProjeto",
      "Effect": "Allow",
      "Action": [
        "glue:GetDatabase", "glue:GetTable", "glue:GetTables",
        "glue:CreateTable", "glue:UpdateTable", "glue:DeleteTable",
        "glue:GetPartition", "glue:GetPartitions", "glue:BatchCreatePartition",
        "glue:BatchGetPartition", "glue:UpdatePartition"
      ],
      "Resource": [
        "arn:aws:glue:us-east-1:<conta>:catalog",
        "arn:aws:glue:us-east-1:<conta>:database/mercadofacil_db",
        "arn:aws:glue:us-east-1:<conta>:table/mercadofacil_db/*"
      ]
    }
  ]
}
```

Em produção também separaria **duas roles**: a do job (escreve silver/gold)
e a do crawler (só lê `gold/` e escreve no catálogo). Quem consulta no Athena
recebe uma terceira, só de leitura em `gold/`, `silver/`, `athena-resultados/`
e catálogo.

---

## 5. Restrições do Learner Lab e como contornei

| Restrição | Efeito | Contorno |
|---|---|---|
| SCP nega `s3:GetAccelerateConfiguration` (e outras leituras de configuração) | `aws_s3_bucket` do provider cria o bucket e falha ao ler a configuração | bucket criado por `aws_cloudformation_stack` (`AWS::S3::Bucket`), sem essas leituras. Comparação abaixo |
| Sem `force_destroy` (não há `aws_s3_bucket`) | o CloudFormation não apaga bucket com objetos | `terraform_data.esvaziar_bucket`, com provisioner de destroy `aws s3 rm --recursive`, roda antes de o stack ser apagado |
| Proibido criar roles/policies IAM | o Glue precisa de uma role | job e crawler usam a **LabRole por ARN** (`var.lab_role_arn`); o IAM mínimo fica só documentado (seção 4) |
| Credenciais temporárias (~4 h) | `apply`/`destroy` podem falhar no meio | credenciais só em `~/.aws/credentials`; scripts checam com `exigir_credenciais`; roteiro de recuperação abaixo |
| Só us-east-1 | | `var.regiao` com padrão us-east-1; scripts exportam `AWS_REGION` |
| Partida do Glue leva minutos e o orçamento é limitado | iterações caras | job validado localmente antes (testes + `rodar_local.sh`); `timeout` de 30 min e `max_retries = 0` no job |

**Alternativas avaliadas para o bucket**

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| A. `aws_cloudformation_stack` + `terraform_data` para esvaziar | só o provider aws 5.31.0; declarativo; outputs do bucket no Terraform | esvaziamento depende do AWS CLI na máquina do `destroy` | **escolhida** |
| A2. A + Lambda (custom resource) que esvazia | não depende do CLI | mais código, Lambda e logs extras para explicar | descartada: complexidade sem ganho no Lab |
| B. `awscc_s3_bucket` (Cloud Control) | um recurso só | segundo provider; também sem `force_destroy`; Cloud Control pode estar restrito no Lab | descartada |
| C. `aws s3api create-bucket` em `local-exec` | mínimo | o Terraform não conhece o bucket (sem drift, sem atributos): não é IaC de verdade | **plano B**, se o CloudFormation também for bloqueado |

### Roteiro de uma sessão do Lab (≈ 4 h)

| Tempo | Passo | Comando / ação |
|---|---|---|
| 0:00 | Start Lab, copiar credenciais, conferir identidade | `aws sts get-caller-identity` (**evidência 1**) |
| 0:05 | `init`, `fmt`, `validate`, `plan`, `apply` | (**evidência 2**). Se o CloudFormation falhar, ver o evento do stack no console |
| 0:15 | Volume pequeno: gerar 200 mil, enviar | `gerar_escala.sh 200000` e `upload_raw.sh` |
| 0:20 | Job pequeno | `rodar_job.sh` (partida + execução: 3 a 6 min) |
| 0:30 | Crawler + Athena na gold | `rodar_crawler.sh` (2 a 4 min), `consultar_athena.sh 01_...` |
| 0:40 | Corrigir se algo falhou | logs em CloudWatch → `/aws-glue/jobs/error` e `/output` |
| 0:50 | Volume padrão: gerar 5 milhões (≈ 5 a 10 min no WSL) e enviar (≈ 830 MB) | `gerar_escala.sh` e `upload_raw.sh` (**evidência 3**) |
| 1:10 | Job completo | `rodar_job.sh` (**evidência 4**); anotar `ExecutionTime` na seção 2.1 |
| 1:30 | Crawler + Athena gold + comparação | `consultar_athena.sh` 01 a 06 (**evidência 5**); preencher a seção 3 |
| 2:00 | Folga para erros | |
| ≤ 3:30 | **Destroy** | `terraform destroy` (**evidência 6**) |

**Se a sessão expirar no meio**

- Os recursos **continuam** na conta (o fim da sessão não os apaga), e o
  estado do Terraform está em `aws-lab/infra/terraform.tfstate`, local e não
  versionado. Abra nova sessão, cole as novas credenciais e rode
  `terraform -chdir=aws-lab/infra plan`: deve mostrar "No changes".
  Continue de onde parou ou rode `destroy`.
- **`destroy` falhou no esvaziamento** (credencial expirou durante o
  `aws s3 rm`): renove as credenciais e rode `destroy` de novo; o passo é
  idempotente.
- **Crawler ou job ainda rodando** impede a remoção: espere ou pare com
  `aws glue stop-crawler --name mercadofacil-crawler-gold` e
  `aws glue batch-stop-job-run ...`.
- **Estado perdido** (apagou a pasta, trocou de máquina): os recursos ficam
  órfãos. Remova na mão, nesta ordem:

```bash
B=<nome_do_bucket>
aws s3 rm s3://$B --recursive
aws cloudformation delete-stack --stack-name mercadofacil-bucket
aws glue delete-crawler --name mercadofacil-crawler-gold
aws glue delete-job --job-name mercadofacil-etl
aws glue delete-database --name mercadofacil_db        # apaga as tabelas junto
aws athena delete-work-group --work-group mercadofacil-wg --recursive-delete-option
```

- Os log groups `/aws-glue/*` do CloudWatch não são criados pelo Terraform
  e ficam após o destroy; são pequenos.

**Lembrete:** `terraform destroy` ao fim de **toda** sessão, não só no fim do
trabalho. Recriar leva menos de 5 minutos com os comandos da seção 1.

---

## 6. Bônus (proposta, não implementado)

Se o *AWS Details* mostrar o Glue Workflows liberado: um `aws_glue_workflow`
com dois `aws_glue_trigger` (início sob demanda → job; job `SUCCEEDED` →
crawler). Ganho: o crawler só roda sobre uma gold completa e nunca sobre
dados de uma execução que falhou, o que hoje depende de quem roda os
scripts na ordem. Usa a LabRole e não exige IAM novo. Evidência: print do
workflow com as duas execuções em `Completed`.
