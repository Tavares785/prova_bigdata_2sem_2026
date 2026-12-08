# Resumo do uso de IA

Resumo de `docs/USO_DE_IA.md`. O relatório completo, com data, pergunta literal, o que foi aproveitado e descartado e a validação de cada uso, continua em `docs/USO_DE_IA.md`. Os históricos das conversas estão em `docs/ia/` (`ia-01` a `ia-06`).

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

## Erros da IA e como foram pegos

* Scripts com funções `Rd` e `Cls` apagaram arquivos (nomes de alias do PowerShell). Recuperei por cópias de snapshot.
* O job falhou na AWS com `SystemExit: 0`, e o log do Glue mostrou o erro.
* O primeiro job em escala estourou a memória local, e a correção foi sem `cache()`.
* O ARN de sessão no `tfvars` foi recusado pela validação do Terraform.

## Reflexão

A IA ajudou mais onde o resultado podia ser testado: testes de cálculo independente, medição em escala e conta de custo. Em duas conclusões, os números contrariaram a expectativa:

* o modelo de ML ficou abaixo da linha de base em escala (0,8112 contra 0,9000);
* o sentimento concordou 100% com a nota só porque o gerador usa 9 textos fixos.

## Pendência declarada

O `USO_DE_IA.md` registra o uso de outra ferramenta ("Copilot SDK") cujo histórico não está em `docs/ia/`. Esse histórico precisa ser exportado para `docs/ia/`, ou a menção deve ser corrigida.
