output "bucket_name" {
  description = "Bucket privado que contém raw, silver, quarentena e gold."
  value       = var.bucket_name
}

output "glue_job_name" {
  description = "Nome do job Glue de ETL."
  value       = aws_glue_job.etl.name
}

output "glue_crawler_name" {
  description = "Nome do crawler da camada gold."
  value       = aws_glue_crawler.gold.name
}

output "glue_database_name" {
  description = "Banco Glue Catalog usado pelas tabelas gold."
  value       = aws_glue_catalog_database.main.name
}
