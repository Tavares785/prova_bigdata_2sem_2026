output "bucket_name" {
  description = "Bucket do data lake"
  value       = local.bucket
}

output "bucket_arn" {
  description = "ARN do bucket do data lake"
  value       = local.bucket_arn
}

output "glue_job_name" {
  description = "Nome do Glue Job de ETL"
  value       = aws_glue_job.etl.name
}

output "glue_crawler_name" {
  description = "Nome do crawler da camada gold"
  value       = aws_glue_crawler.gold.name
}

output "glue_database" {
  description = "Banco do catálogo com as tabelas gold"
  value       = aws_glue_catalog_database.gold.name
}

output "athena_workgroup" {
  description = "Workgroup do Athena (resultados em s3://<bucket>/athena-results/)"
  value       = aws_athena_workgroup.lab.name
}

output "s3_paths" {
  description = "Prefixos das camadas"
  value = {
    raw        = "s3://${local.bucket}/raw/"
    silver     = "s3://${local.bucket}/silver/"
    gold       = "s3://${local.bucket}/gold/"
    quarentena = "s3://${local.bucket}/quarentena/"
  }
}
