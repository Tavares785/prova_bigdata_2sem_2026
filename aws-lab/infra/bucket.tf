# Bucket S3 criado por um stack do CloudFormation (alternativa ao
# aws_s3_bucket, bloqueado pela SCP do Learner Lab). Justificativa em nuvem.md.
resource "aws_cloudformation_stack" "bucket" {
  name          = "${var.prefixo}-bucket"
  template_body = file("${path.module}/templates/bucket.yaml")

  parameters = {
    NomeBucket = var.nome_bucket
  }

  # Se a criação falhar no meio, o CloudFormation desfaz o que criou.
  on_failure = "DELETE"
}

locals {
  bucket     = aws_cloudformation_stack.bucket.outputs["NomeBucket"]
  bucket_uri = "s3://${local.bucket}"
}

# Esvazia o bucket no destroy. Este recurso depende do stack, então o
# Terraform o destrói ANTES do stack: primeiro roda o "aws s3 rm" e só
# depois o CloudFormation apaga o bucket (já vazio).
# Provisioners de destroy só podem usar "self", por isso o nome vai em input.
resource "terraform_data" "esvaziar_bucket" {
  input = local.bucket

  provisioner "local-exec" {
    when    = destroy
    command = "aws s3 rm s3://${self.input} --recursive --only-show-errors"
  }
}

# Script do job enviado pelo próprio Terraform. O etag muda quando o arquivo
# muda, então um novo "terraform apply" reenvia o script atualizado.
resource "aws_s3_object" "script_job" {
  bucket = local.bucket
  key    = "scripts/etl_mercadofacil.py"
  source = "${path.module}/../job/etl_mercadofacil.py"
  etag   = filemd5("${path.module}/../job/etl_mercadofacil.py")
}
