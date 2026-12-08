output "bucket_name" {
  description = "Bucket do pipeline."
  value       = var.bucket_name
}

output "raw_uri" {
  description = "Destino do upload do dataset (aws s3 sync)."
  value       = local.raw_uri
}

output "gold_uri" {
  description = "Camada gold lida pelo crawler."
  value       = local.gold_uri
}

output "glue_job_name" {
  description = "Nome do job para aws glue start-job-run."
  value       = aws_glue_job.etl.name
}

output "glue_crawler_name" {
  description = "Nome do crawler para aws glue start-crawler."
  value       = aws_glue_crawler.gold.name
}

output "glue_database" {
  description = "Banco do catálogo consultado no Athena."
  value       = aws_glue_catalog_database.mercadofacil.name
}
