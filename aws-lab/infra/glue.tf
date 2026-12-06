resource "aws_glue_catalog_database" "gold" {
  name        = "${var.project}_gold"
  description = "Tabelas de negócio (camada gold) da MercadoFacil"
}

resource "aws_glue_job" "etl" {
  name              = "${var.project}-etl"
  role_arn          = var.lab_role_arn
  glue_version      = "4.0"
  worker_type       = var.glue_worker_type
  number_of_workers = var.glue_number_of_workers
  timeout           = var.glue_timeout_minutes
  max_retries       = 0

  command {
    name            = "glueetl"
    python_version  = "3"
    script_location = "s3://${local.bucket}/${aws_s3_object.etl_script.key}"
  }

  default_arguments = {
    "--raw_path"                         = "s3://${local.bucket}/raw/"
    "--events_path"                      = "s3://${local.bucket}/raw/events_jsonl/"
    "--products_path"                    = "s3://${local.bucket}/raw/products_json/"
    "--reviews_path"                     = "s3://${local.bucket}/raw/reviews_jsonl/"
    "--output_path"                      = "s3://${local.bucket}/"
    "--job-language"                     = "python"
    "--enable-metrics"                   = "true"
    "--enable-continuous-cloudwatch-log" = "true"
    "--TempDir"                          = "s3://${local.bucket}/tmp/"
  }

  execution_property {
    max_concurrent_runs = 1
  }
}

resource "aws_glue_crawler" "gold" {
  name          = "${var.project}-gold-crawler"
  role          = var.lab_role_arn
  database_name = aws_glue_catalog_database.gold.name
  description   = "Cataloga as tabelas Parquet da camada gold"

  s3_target {
    path = "s3://${local.bucket}/gold/"
  }

  # Cada subpasta de gold/ vira uma tabela; partições (year=...) são detectadas.
  configuration = jsonencode({
    Version = 1.0
    Grouping = {
      TableLevelConfiguration = 3
    }
    CrawlerOutput = {
      Partitions = { AddOrUpdateBehavior = "InheritFromTable" }
    }
  })

  schema_change_policy {
    update_behavior = "UPDATE_IN_DATABASE"
    delete_behavior = "DEPRECATE_IN_DATABASE"
  }
}

resource "aws_athena_workgroup" "lab" {
  name          = "${var.project}-wg"
  force_destroy = true

  configuration {
    enforce_workgroup_configuration    = true
    publish_cloudwatch_metrics_enabled = true

    result_configuration {
      output_location = "s3://${local.bucket}/athena-results/"
    }
  }
}
