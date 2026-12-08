terraform {
  required_version = ">= 1.5.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "5.31.0"
    }
  }
}

provider "aws" {
  region = var.region
}

locals {
  tags = {
    Projeto  = "MercadoFacil"
    Ambiente = "learner-lab"
  }
  raw_uri        = "s3://${var.bucket_name}/raw"
  silver_uri     = "s3://${var.bucket_name}/silver"
  quarentena_uri = "s3://${var.bucket_name}/quarentena"
  gold_uri       = "s3://${var.bucket_name}/gold"
  script_uri     = "s3://${var.bucket_name}/scripts/etl_job.py"
}

# ---------------------------------------------------------------------------
# Bucket S3 privado, sem o recurso nativo aws_s3_bucket (bloqueado por SCP no
# Learner Lab). O terraform_data executa a AWS CLI na criação e na destruição.
# Ver aws-lab/nuvem.md, seção "Restrições do Learner Lab".
# O bloco destroy só pode ler self.*, por isso os parâmetros ficam em input.
# ---------------------------------------------------------------------------
resource "terraform_data" "bucket" {
  # Mesmo valor do estado criado antes da refatoração: evita substituição do bucket.
  triggers_replace = [var.bucket_name]

  input = {
    bucket   = var.bucket_name
    region   = var.region
    esvaziar = var.esvaziar_bucket_no_destroy
  }

  # Comandos simples, unidos por &&, funcionam tanto no cmd do Windows quanto no sh.
  provisioner "local-exec" {
    when    = create
    command = "aws s3api create-bucket --bucket ${self.input.bucket} --region ${self.input.region} && aws s3api put-public-access-block --bucket ${self.input.bucket} --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"
  }

  # Padrão (esvaziar = false): delete-bucket falha se houver objetos e nada é apagado.
  provisioner "local-exec" {
    when    = destroy
    command = self.input.esvaziar ? "aws s3 rm s3://${self.input.bucket} --recursive && aws s3api delete-bucket --bucket ${self.input.bucket} --region ${self.input.region}" : "aws s3api delete-bucket --bucket ${self.input.bucket} --region ${self.input.region}"
  }
}

# O recurso se chamava terraform_data.s3_bucket na primeira versão (estado local existente).
moved {
  from = terraform_data.s3_bucket
  to   = terraform_data.bucket
}

resource "aws_glue_catalog_database" "mercadofacil" {
  name        = var.glue_database_name
  description = "Camada gold da MercadoFacil (tabelas criadas pelo crawler)"
  depends_on  = [terraform_data.bucket]
}

resource "aws_glue_job" "etl" {
  name              = var.glue_job_name
  role_arn          = var.lab_role_arn
  glue_version      = "4.0"
  worker_type       = var.glue_worker_type
  number_of_workers = var.glue_number_of_workers
  timeout           = var.glue_timeout_minutes
  max_retries       = 0

  command {
    name            = "glueetl"
    script_location = local.script_uri
    python_version  = "3"
  }

  default_arguments = {
    "--raw"                              = local.raw_uri
    "--silver"                           = local.silver_uri
    "--quarentena"                       = local.quarentena_uri
    "--gold"                             = local.gold_uri
    "--job-language"                     = "python"
    "--enable-metrics"                   = "true"
    "--enable-continuous-cloudwatch-log" = "true"
    "--TempDir"                          = "s3://${var.bucket_name}/tmp/"
  }

  tags       = local.tags
  depends_on = [terraform_data.bucket]
}

resource "aws_glue_crawler" "gold" {
  name          = var.glue_crawler_name
  role          = var.lab_role_arn
  database_name = aws_glue_catalog_database.mercadofacil.name

  s3_target {
    path = "${local.gold_uri}/receita_por_categoria/"
  }
  s3_target {
    path = "${local.gold_uri}/receita_diaria/"
  }
  s3_target {
    path = "${local.gold_uri}/funil_por_tipo/"
  }

  schema_change_policy {
    delete_behavior = "LOG"
    update_behavior = "UPDATE_IN_DATABASE"
  }

  tags = local.tags
}
