# Catálogo, job ETL e crawler. Todos usam a LabRole por ARN: o Learner Lab
# não permite criar roles nem policies IAM.

resource "aws_glue_catalog_database" "mercadofacil" {
  name        = "${var.prefixo}_db"
  description = "Tabelas do pipeline MercadoFacil (raw, silver e gold)."
}

resource "aws_glue_job" "etl" {
  name              = "${var.prefixo}-etl"
  description       = "raw -> silver (validação e quarentena) -> gold (tabelas de negócio)."
  role_arn          = var.lab_role_arn
  glue_version      = "4.0"
  worker_type       = var.glue_tipo_worker
  number_of_workers = var.glue_numero_workers
  timeout           = var.glue_timeout_minutos
  max_retries       = 0

  command {
    name            = "glueetl"
    script_location = "s3://${aws_s3_object.script_job.bucket}/${aws_s3_object.script_job.key}"
    python_version  = "3"
  }

  # Os mesmos parâmetros que o script recebe na execução local.
  default_arguments = {
    "--entrada"                          = "${local.bucket_uri}/raw"
    "--saida"                            = local.bucket_uri
    "--job-language"                     = "python"
    "--TempDir"                          = "${local.bucket_uri}/tmp/"
    "--enable-metrics"                   = "true"
    "--enable-continuous-cloudwatch-log" = "true"
    "--job-bookmark-option"              = "job-bookmark-disable"
  }

  execution_property {
    max_concurrent_runs = 1
  }
}

# O crawler descobre o schema das tabelas gold e as registra no catálogo
# com o prefixo "gold_" (gold_receita_por_categoria, gold_funil_por_categoria).
resource "aws_glue_crawler" "gold" {
  name          = "${var.prefixo}-crawler-gold"
  database_name = aws_glue_catalog_database.mercadofacil.name
  role          = var.lab_role_arn
  table_prefix  = "gold_"

  s3_target {
    path = "${local.bucket_uri}/gold/receita_por_categoria/"
  }

  s3_target {
    path = "${local.bucket_uri}/gold/funil_por_categoria/"
  }

  schema_change_policy {
    update_behavior = "UPDATE_IN_DATABASE"
    delete_behavior = "DELETE_FROM_DATABASE"
  }

  # Recria a lista de arquivos a cada execução (o job sobrescreve a gold).
  recrawl_policy {
    recrawl_behavior = "CRAWL_EVERYTHING"
  }
}
