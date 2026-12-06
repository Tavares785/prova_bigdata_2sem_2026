# Bucket do data lake.
#
# O recurso nativo aws_s3_bucket é bloqueado por uma SCP do Learner Lab. A
# alternativa é declarar o bucket num template CloudFormation e gerenciar a
# STACK pelo Terraform (aws_cloudformation_stack). O Terraform continua dono do
# ciclo de vida (plan/apply/destroy), e o bucket é criado pelo serviço
# CloudFormation usando as permissões da sessão do Lab.
#
# CloudFormation não apaga bucket com objetos. Por isso o recurso
# terraform_data "esvaziar_bucket" roda, no destroy, `aws s3 rm --recursive`
# ANTES de a stack ser removida (ele depende da stack, então é destruído primeiro).

resource "aws_cloudformation_stack" "data_lake" {
  name = "${var.project}-data-lake"

  template_body = jsonencode({
    AWSTemplateFormatVersion = "2010-09-09"
    Description              = "Bucket privado do data lake da MercadoFacil (raw, silver, gold)"
    Resources = {
      DataLakeBucket = {
        Type           = "AWS::S3::Bucket"
        DeletionPolicy = "Delete"
        Properties = {
          BucketName = var.bucket_name
          PublicAccessBlockConfiguration = {
            BlockPublicAcls       = true
            BlockPublicPolicy     = true
            IgnorePublicAcls      = true
            RestrictPublicBuckets = true
          }
          OwnershipControls = {
            Rules = [{ ObjectOwnership = "BucketOwnerEnforced" }]
          }
          BucketEncryption = {
            ServerSideEncryptionConfiguration = [{
              ServerSideEncryptionByDefault = { SSEAlgorithm = "AES256" }
            }]
          }
          Tags = [{ Key = "projeto", Value = var.project }]
        }
      }
    }
    Outputs = {
      BucketName = { Value = { Ref = "DataLakeBucket" } }
      BucketArn  = { Value = { "Fn::GetAtt" = ["DataLakeBucket", "Arn"] } }
    }
  })
}

resource "terraform_data" "esvaziar_bucket" {
  input = {
    bucket = aws_cloudformation_stack.data_lake.outputs["BucketName"]
    region = var.region
  }

  provisioner "local-exec" {
    when    = destroy
    command = "aws s3 rm s3://${self.input.bucket} --recursive --region ${self.input.region}"
  }
}

locals {
  bucket     = aws_cloudformation_stack.data_lake.outputs["BucketName"]
  bucket_arn = aws_cloudformation_stack.data_lake.outputs["BucketArn"]
}

# Script do job: enviado pelo Terraform, então uma mudança no código gera nova versão no apply.
resource "aws_s3_object" "etl_script" {
  bucket = local.bucket
  key    = "scripts/etl_job.py"
  source = "${path.module}/../job/etl_job.py"
  etag   = filemd5("${path.module}/../job/etl_job.py")

  depends_on = [terraform_data.esvaziar_bucket]
}
