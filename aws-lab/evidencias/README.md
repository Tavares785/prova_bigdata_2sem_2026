# Evidências da execução na AWS (Learner Lab)

Esta pasta recebe **apenas capturas reais** feitas durante uma sessão do Learner Lab. Até 2026-12-07 nenhuma foi feita: a execução na AWS depende de autorização e de uma sessão ativa. As instruções detalhadas de cada captura estão nas fichas de `.kiro/specs/prova-bigdata/tasks.md` (seção "Fichas de captura").

Regras para toda captura:
* Formato PNG, com largura de pelo menos 800 px.
* **Data e hora visíveis**: `date -Iseconds` antes do comando, ou o relógio do sistema.
* Região `us-east-1` visível no console.
* **Mascarar** o número da conta (12 dígitos, inclusive dentro de ARNs) e qualquer chave ou token.
* A identidade do item 1 deve mostrar `assumed-role/LabRole/...` ou `voclabs`.

| # | Arquivo | Comando ou tela | Deve aparecer | Estado |
|---|---|---|---|---|
| 1 | `01-sts-get-caller-identity.png` | `date -Iseconds; echo $AWS_DEFAULT_REGION; aws sts get-caller-identity` | ARN com `LabRole` ou `voclabs`; `us-east-1` | pendente (AWS) |
| 2 | `02-terraform-apply.png` | `date -Iseconds; terraform -chdir=aws-lab/infra apply tfplan; date -Iseconds` | `Apply complete! Resources: N added` e os 6 outputs | pendente (AWS) |
| 3 | `03-s3-ls-summarize.png` | `aws-lab/scripts/upload.sh` (termina com `aws s3 ls s3://<bucket>/raw/ --recursive --human-readable --summarize`) | `Total Objects: 7` e `Total Size` ≈ 938,7 MiB (o tamanho local medido é 984 256 527 B) | pendente (AWS) |
| 4 | `04-glue-job-succeeded.png` | Console Glue → ETL jobs → `mercadofacil-etl` → Runs | **Succeeded**, duração, G.1X × 3, Glue 4.0, `us-east-1` | pendente (AWS) |
| 5 | `05-athena-gold.png` | Athena: `SELECT category, revenue FROM receita_por_categoria ORDER BY category;` | resultado, *Run time*, *Data scanned*; valores iguais ao estágio `sql` na escala (casa 25766547.13, eletronicos 25745953.17, esporte 25076682.32, livros 25315759.77, moda 25674345.26; EV-LOC-03) | pendente (AWS) |
| 6 | `06-terraform-destroy.png` | `date -Iseconds; aws-lab/scripts/teardown.sh` | `Destroy complete! Resources: N destroyed` | pendente (AWS) |
| 7 | `07-athena-layout-a.png` | consulta da seção 3 de `nuvem.md` no layout A (JSONL) | *Data scanned* e *Run time* | pendente (AWS) |
| 8 | `08-athena-layout-b.png` | mesma consulta no layout B (Parquet por `mes`) | *Data scanned* e *Run time* | pendente (AWS) |

Os logs de texto da mesma sessão (`terraform plan`, saídas dos scripts) vão em `aws-lab/evidencias/logs/`, com cabeçalho de comando e data e hora, depois de uma varredura de segredos. Se um passo falhar (por exemplo, `CreateBucket` negado pela SCP), a falha é registrada em `nuvem.md`. Uma tentativa que falhou não vale como evidência.
