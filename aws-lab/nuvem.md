# Pipeline na AWS Academy Learner Lab

## Reproducao

Use somente o Learner Lab, região `us-east-1`, e uma sessão ativa com a
`LabRole`. O perfil local é lido de `.aws/credentials`; os valores não são
passados na linha de comando nem armazenados em Terraform.

```bash
export AWS_SHARED_CREDENTIALS_FILE="$PWD/.aws/credentials"
export AWS_PROFILE=default
aws sts get-caller-identity --region us-east-1

cd aws-lab/infra
cp terraform.tfvars.example terraform.tfvars
# Edite terraform.tfvars com a LabRole e nome de bucket exclusivos.
terraform init
terraform workspace new lab-2026-12-09
terraform fmt -check
terraform validate
terraform plan -var-file=terraform.tfvars
terraform apply -var-file=terraform.tfvars
```

Use um workspace distinto para cada conta/lab. Ao retomar o mesmo lab, rode
`terraform workspace select lab-2026-12-09` em vez de criar outro. Não reutilize
o workspace `default` se o estado dele pertencer a uma conta AWS diferente.

Construa a imagem localmente. Para começar com um volume menor, use
`--volume 10000`, envie e execute o job antes de produzir o volume padrão:

```bash
cd ../..
docker build -t mercadofacil-bigdata:latest .
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/workspace" \
  --entrypoint python mercadofacil-bigdata:latest \
  /workspace/gerar_dados.py --modo escala --seed 42 --volume 10000 \
  --saida /workspace/aws-lab/data/escala-pequena
aws s3 cp aws-lab/data/escala-pequena/ s3://<bucket>/raw/ \
  --recursive --region us-east-1
aws-lab/scripts/prepare_and_upload.sh <bucket>
```

O script `prepare_and_upload.sh` regenera o volume completo padrão depois do
teste menor. Para não manter simultaneamente em memória todos os cinco milhões
de eventos e suas features derivadas, ele gera os seis arquivos-base pelo
gerador oficial e usa `scripts/gerar_features_por_lotes.py` para produzir
`features.parquet` em lotes de 100 mil linhas. O comando `aws s3 ls` no script
informa o total transferido.

Inicie e acompanhe o job e o crawler:

```bash
cd aws-lab/infra
JOB=$(terraform output -raw glue_job_name)
CRAWLER=$(terraform output -raw glue_crawler_name)
DB=$(terraform output -raw glue_database_name)
BUCKET=$(terraform output -raw bucket_name)
cd ../..
aws-lab/scripts/run_job_and_crawler.sh "$JOB" "$CRAWLER"
```

Rode as consultas comparativas e guarde os bytes escaneados e o tempo de
execução devolvidos pelo Athena:

```bash
aws-lab/scripts/run_athena_comparison.sh "$DB" "$BUCKET"
```

Ao fim de **cada sessão**, remova todos os recursos e dados:

```bash
cd aws-lab/infra
terraform destroy -var-file=terraform.tfvars
```

O provisioner de destruição executa `aws s3 rm --recursive` antes da remoção
da stack CloudFormation do bucket. Isso requer AWS CLI e credenciais válidas
na máquina que executa `terraform destroy`. Verifique no console que o bucket,
job, crawler e banco foram removidos.

## Alternativa para criar o bucket

O recurso Terraform `aws_s3_bucket` direto é indicado no enunciado como
bloqueado pela SCP do Learner Lab. `infra/main.tf` usa uma stack
`aws_cloudformation_stack` com o recurso CloudFormation `AWS::S3::Bucket`,
sem criar roles ou políticas IAM. O bucket configura bloqueio de acesso
público e criptografia SSE-S3. A stack declara o bucket para que Terraform o
remova; durante o destroy, o provisioner esvazia objetos e versões não
versionadas antes da exclusão.

Essa alternativa foi aplicada no Learner Lab nesta sessão: a stack
CloudFormation criou o bucket e o provider AWS criou os recursos Glue. Isso
comprova que a alternativa funcionou para esta sessão/região, não que todas as
SCPs do Learner Lab se comportem igual. Se outro laboratório bloquear a stack,
não tente contornar a política: registre a mensagem e solicite ao professor a
alternativa permitida.

## Camadas e tabelas de negócio

- **raw:** cópia imutável dos arquivos do gerador, sob `s3://<bucket>/raw/`,
  para permitir reprocessamento e auditoria da origem.
- **silver:** Parquet tipado em `silver/events`, `silver/products`,
  `silver/reviews` e `silver/features`. Tipos inválidos que se convertem em
  nulos, nulos obrigatórios, chaves repetidas, domínio de eventos e preço não
  positivo vão a `quarentena/registros` com conjunto, motivo e registro.
  Todas as linhas de uma chave repetida são rejeitadas, sem escolha arbitrária.
- **gold:** `revenue_by_category` replica a regra de `sql`;
  `category_funnel` agrega eventos, compras e receita; `purchases_unpartitioned`
  e `purchases_by_month` contêm as mesmas compras para comparação física no
  Athena.

O Crawler aponta para `gold/` e usa o banco Glue Catalog. As tabelas gold não
alteram os dados silver; nomes e granularidades de cada conjunto estão nos
schemas gravados pelo Spark.

## Workers e dimensionamento

O job é Glue 4.0, Spark `glueetl`, com dois workers `G.1X` (2 DPUs no total) e
timeout de 60 minutos. No teste de 100 mil eventos (19.967.045 bytes em sete
arquivos), o Glue terminou em 108 s e usou 216 DPU-segundos. Essa medição inclui
a inicialização do serviço. No dataset completo (999.006.653 bytes em sete
arquivos), uma execução terminou em 333 s/666 DPU-segundos e a repetição em
316 s/632 DPU-segundos. O Crawler concluiu com `SUCCEEDED`; os contadores foram
5.000.000 eventos válidos, 250.000 produtos, 1.250.000 reviews, 5.000.000
features e zero rejeitados. Essa execução confirma o volume de cinco milhões,
mas não dimensiona múltiplos terabytes. Glue Spark precisa de pelo menos dois
DPUs.

## Custo estimado para 1 TB de cada base

Estimativa teórica em USD, consultada em **2026-12-08**, região `us-east-1`.
Interpreto cada TB como 1 TiB = 1.024 GiB. Premissas explícitas:

- quatro bases de entrada (eventos, produtos, reviews e features), cada uma
  com 1 TiB; execução mensal única;
- raw retido por um mês: 4.096 GiB;
- silver aproximadamente do mesmo tamanho: 4.096 GiB;
- compras são 10% da base de eventos, conforme pesos 6:3:1 do gerador; as
  duas cópias gold de compras ocupam juntas cerca de 204,8 GiB; tabelas
  agregadas, resultados Athena e rejeitados são arredondados para mais 1 GiB;
- armazenamento total estimado: 8.397,8 GiB durante um mês; S3 Standard;
- job Glue: extrapolação linear da execução completa. Os 0,9304 GiB de raw
  foram processados em 333 s com dois workers, cerca de 10,058 GiB/h. Para
  4.096 GiB, isso estima 407,22 h e 814,44 DPU-hora. É uma extrapolação
  simples, incluindo a inicialização do job; o custo real em terabytes pode
  diferir e exige benchmark intermediário e ajuste de workers;
- crawler: duas DPUs por 10 minutos, uma execução no mês;
- Athena: 100 consultas mensais, cada uma lendo até 50 GiB na organização
  particionada (5.000 GiB no mês). O valor medido será reportado separadamente;
- tráfego permanece em `us-east-1`; não há transferência para fora da região.

| Componente | Preço unitário usado | Conta mensal |
|---|---:|---:|
| S3 Standard armazenamento | US$ 0,023/GiB-mês, até a primeira faixa de 50 TiB | 8.397,8 × 0,023 = **US$ 193,15** |
| S3 requisições | PUT/LIST US$ 0,005/1.000; GET US$ 0,0004/1.000 | Hipótese de 10.000 PUT/LIST + 100.000 GET = **US$ 0,09** |
| Glue ETL | US$ 0,44/DPU-hora | 814,44 × 0,44 = **US$ 358,36** (extrapolação linear) |
| Glue Crawler | US$ 0,44/DPU-hora | 2 × (10/60) × 0,44 = **US$ 0,15** |
| Glue Data Catalog | primeiro milhão de objetos e acessos/mês gratuitos | **US$ 0,00** para poucas tabelas/partições |
| Athena | US$ 5/TB escaneado | 5.000 GiB ÷ 1.024 × 5 = **US$ 24,41** |
| CloudWatch Logs | US$ 0,50/GB ingerido | hipótese de 1 GB = **US$ 0,50** |
| **Total estimado** |  | **US$ 576,66/mês** |

Fontes públicas consultadas em 2026-12-08: [Amazon S3
Pricing](https://aws.amazon.com/s3/pricing/), [AWS Glue
Pricing](https://aws.amazon.com/glue/pricing/), [Amazon Athena
Pricing](https://aws.amazon.com/athena/pricing/) e [Amazon CloudWatch
Pricing](https://aws.amazon.com/cloudwatch/pricing/). AWS Glue publica US$ 0,44
por DPU-hora para ETL e informa o primeiro milhão de objetos/acessos do Data
Catalog sem cobrança; Athena cobra por bytes escaneados, com mínimo e
arredondamento por consulta. Os valores podem mudar; confira a calculadora
oficial antes de executar.

S3 domina o custo recorrente por causa das cópias raw e silver retidas; Athena
fica relevante com consultas repetidas sem poda de partições. Para reduzir
custo: expirar raw após a retenção aprovada, compactar Parquet, evitar pequenas
partições, limitar consultas por workgroup e ajustar workers pela duração
medida. Excluir bucket ao fim da sessão elimina armazenamento posterior, mas
não remove cobranças já incorridas.

## Comparação de organização física no Athena

O job grava `purchases_unpartitioned` e `purchases_by_month`, com o mesmo grão
e as mesmas colunas. A segunda forma particiona por `month`. Os SQLs em
`scripts/athena_*.sql` executam a mesma consulta lógica sobre janeiro de 2024.
O script `run_athena_comparison.sh` imprime bytes escaneados e tempo retornado
por `GetQueryExecution`.

| Organização | Bytes escaneados (AWS) | Tempo (AWS) | Resultado da consulta |
|---|---:|---:|---|
| Não particionada | 419.607 bytes | 702 ms | mesmas cinco receitas por categoria |
| Particionada por mês | 23.959 bytes | 792 ms | mesmas cinco receitas por categoria |

O teste foi feito no Learner Lab com os cinco milhões de eventos (999.006.653
bytes em sete objetos), filtrando janeiro de 2024. A forma particionada leu
395.648 bytes a menos (94,29%) e demorou 90 ms a mais nesta execução. Outra
execução do mesmo teste levou 623/697 ms; o tempo varia, enquanto os bytes
escaneados permaneceram iguais. Os resultados por categoria foram iguais após
arredondamento monetário a duas casas. O benchmark representa o dataset da
prova, não 1 TiB.

## IAM de menor privilégio

Em produção, uma role equivalente à LabRole precisaria somente:

- `s3:ListBucket` no bucket e prefixos necessários; `s3:GetObject` em `raw/`;
- `s3:PutObject` em `silver/`, `quarentena/` e `gold/`; exclusão apenas nos
  prefixos de saída durante reprocessamento/destruição;
- permissões de leitura/escrita estritamente necessárias para script e
  resultados do Glue, e acesso ao prefixo Athena de resultados;
- ações Glue para executar/consultar o job, iniciar/consultar o crawler e
  ler/gravar as tabelas/banco Glue Catalog;
- `logs:CreateLogGroup`, `logs:CreateLogStream` e `logs:PutLogEvents` no grupo
  de logs do job;
- `iam:PassRole` somente para a role de execução preexistente e somente para
  os serviços Glue/CloudFormation, caso exigido pela configuração.

Não é necessário criar role/policy no Learner Lab. A configuração de
criptografia SSE-S3 não requer uma chave KMS gerenciada pelo cliente. Uma
política de produção deve ainda limitar região, ações, recursos e condições
de transporte TLS.

## Evidências

As evidências obrigatórias devem ser adicionadas a `aws-lab/evidencias/` após
execução real, com timestamp visível e chaves/tokens mascarados. Identidade,
apply no novo workspace, upload do volume completo, Glue `SUCCEEDED`, Crawler
`READY` e as consultas Athena foram executados no workspace
`fresh-lab-20261209`, que está ativo temporariamente para as capturas. O
`terraform destroy` deve ser executado após os prints. O workspace `default`
guarda estado de uma conta anterior, sem credenciais acessíveis nesta sessão;
não se afirma que seus recursos foram destruídos. Não registre credenciais nos
prints.
