output "nome_bucket" {
  description = "Bucket do pipeline (raw/, silver/, quarentena/, gold/)."
  value       = local.bucket
}

output "glue_job" {
  description = "Nome do Glue Job ETL."
  value       = aws_glue_job.etl.name
}

output "glue_crawler" {
  description = "Nome do crawler da camada gold."
  value       = aws_glue_crawler.gold.name
}

output "banco_catalogo" {
  description = "Banco do Glue Data Catalog consultado no Athena."
  value       = aws_glue_catalog_database.mercadofacil.name
}

output "athena_workgroup" {
  description = "Workgroup do Athena com resultados no bucket."
  value       = aws_athena_workgroup.mercadofacil.name
}

output "caminhos_camadas" {
  description = "Prefixos S3 de cada camada."
  value       = {
    raw        = "${local.bucket_uri}/raw/"
    silver     = "${local.bucket_uri}/silver/"
    quarentena = "${local.bucket_uri}/quarentena/"
    gold       = "${local.bucket_uri}/gold/"
  }
}
