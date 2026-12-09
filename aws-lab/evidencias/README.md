# Evidências da execução no Learner Lab

Um print por item, nomeado `01_identidade.png` ... `06_destroy.png`.

**Em todos os prints**

- Data e hora visíveis. No terminal, rode `date` antes do comando ou use o
  `[AAAA-MM-DD HH:MM:SS]` que os scripts já imprimem. No console, deixe o
  relógio do sistema aparecendo.
- Número da conta mascarado (`1234****9012`) em ARN, nomes e URLs.
  Chaves e tokens nunca devem aparecer.
- Quando for console, região **N. Virginia (us-east-1)** visível no canto
  superior direito.

| # | Arquivo | O que rodar | O que precisa aparecer no print |
|---|---|---|---|
| 1 | `01_identidade.png` | `date; aws sts get-caller-identity` | `Arn` com `assumed-role/voclabs/...` (sessão da LabRole/voclabs), conta mascarada |
| 2 | `02_apply.png` | `terraform -chdir=aws-lab/infra apply tfplan` | a linha final `Apply complete! Resources: N added` e os `Outputs` (bucket, job, crawler) |
| 3 | `03_s3_raw.png` | `bash aws-lab/scripts/upload_raw.sh` | a listagem de `raw/` e as linhas finais `Total Objects` / `Total Size` do dataset em escala (5 milhões) |
| 4 | `04_glue_succeeded.png` | `bash aws-lab/scripts/rodar_job.sh` **e** console Glue → ETL jobs → `mercadofacil-etl` → Runs | estado `SUCCEEDED`, início/fim, tempo de execução, 2 × G.1X, Glue 4.0 |
| 5 | `05_athena_gold.png` | console Athena (workgroup `mercadofacil-wg`, banco `mercadofacil_db`) rodando `01_gold_receita_por_categoria.sql` | a consulta, as 5 categorias com receita, "Data scanned" e "Run time" |
| 6 | `06_destroy.png` | `terraform -chdir=aws-lab/infra destroy` | `Destroy complete! Resources: N destroyed` (e, se couber, o `aws s3 rm` do esvaziamento logo acima) |

Extras úteis (não obrigatórios): print das 6 consultas de comparação com
"Data scanned" (seção 3 do `nuvem.md`) e do relatório de qualidade
impresso pelo `rodar_job.sh`.
