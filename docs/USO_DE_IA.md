# Resumo do uso de IA

**Ferramenta:** Kiro IDE (modelo "Auto").

## O que a IA me orientou a fazer (eu executei)

* **Sessão do Learner Lab:** configurar as credenciais pelo Bloco de Notas, num arquivo fora do projeto, e rodar `aws sts get-caller-identity`, `terraform plan`, `apply` e `destroy`.
* **Corrigir o `terraform.tfvars`:** trocar o ARN de sessão (`assumed-role/voclabs`) pelo ARN da role (`role/LabRole`).
* **Rodar o job no Glue:** primeiro com 20 000 eventos e depois com os 5 milhões, acompanhando o estado até `SUCCEEDED`.
* **Athena:** criar as duas tabelas (JSON e Parquet particionado) e rodar a mesma consulta nas duas.
* **Prints:** refazer os que estavam sem data, sem comando ou com o número da conta visível.
* **Entrega:** criar o remoto do professor, a branch a partir da `master` dele e a PR só com `entrega/4025109.md`.

## O que a IA implementou

* Os 11 estágios do `run.sh`, o Dockerfile e os testes.
* O job ETL (8 regras de rejeição, silver, quarentena e 3 tabelas gold), o Terraform e os scripts da AWS.
* Os documentos: fundamentos, modelo dimensional, visualização, análise, API, decisões e planejamento. Também fez a conta de custo com os preços da AWS.

## O que aproveitei e o que descartei

* **Aproveitei:** a estrutura dos estágios, o job com regras por motivo e a partição mensal da silver.
* **Descartei:** Kafka no `stream` (o conector não vem no PySpark), o recurso `aws_s3control_bucket` (é S3 on Outposts) e a partição diária (milhares de arquivos pequenos).

## Como validei

* **Testes:** 239 aprovados no container sem rede.
* **Estágios:** os 10 estágios com saída rodaram pelo `run.sh` e bateram com um cálculo independente.
* **Job:** a gold bateu com o estágio `sql` em 20 000 e em 5 milhões de eventos.
* **AWS:** `apply` e `destroy` reais, job `SUCCEEDED` em 147 s, e Athena com os mesmos valores do job local.


