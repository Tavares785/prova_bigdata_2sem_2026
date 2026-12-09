resource "aws_cloudformation_stack" "data_bucket" {
  name         = "${var.project_name}-data-bucket"
  iam_role_arn = var.lab_role_arn

  template_body = jsonencode({
    AWSTemplateFormatVersion = "2010-09-09"
    Description              = "Bucket privado MercadoFacil provisionado pelo CloudFormation."
    Resources = {
      DataBucket = {
        Type = "AWS::S3::Bucket"
        Properties = {
          BucketName = var.bucket_name
          PublicAccessBlockConfiguration = {
            BlockPublicAcls       = true
            BlockPublicPolicy     = true
            IgnorePublicAcls      = true
            RestrictPublicBuckets = true
          }
          BucketEncryption = {
            ServerSideEncryptionConfiguration = [
              {
                ServerSideEncryptionByDefault = {
                  SSEAlgorithm = "AES256"
                }
              }
            ]
          }
        }
      }
    }
    Outputs = {
      BucketName = {
        Value = { Ref = "DataBucket" }
      }
    }
  })

  provisioner "local-exec" {
    when    = destroy
    command = "aws s3 rm s3://${self.outputs.BucketName} --recursive --region us-east-1"
  }
}

resource "aws_s3_object" "glue_script" {
  bucket       = var.bucket_name
  key          = "job/etl.py"
  source       = "${path.module}/../job/etl.py"
  source_hash  = filemd5("${path.module}/../job/etl.py")
  content_type = "text/x-python"

  depends_on = [aws_cloudformation_stack.data_bucket]
}

resource "aws_s3_object" "gold_prefix" {
  bucket       = var.bucket_name
  key          = "gold/"
  content      = ""
  content_type = "application/x-directory"

  depends_on = [aws_cloudformation_stack.data_bucket]
}

resource "aws_glue_catalog_database" "main" {
  name = "${var.project_name}_catalog"
}

resource "aws_glue_job" "etl" {
  name              = "${var.project_name}-etl"
  role_arn          = var.lab_role_arn
  glue_version      = "4.0"
  worker_type       = "G.1X"
  number_of_workers = 2
  timeout           = 60
  max_retries       = 0

  command {
    name            = "glueetl"
    script_location = "s3://${var.bucket_name}/job/etl.py"
    python_version  = "3"
  }

  default_arguments = {
    "--job-language"                     = "python"
    "--INPUT_PATH"                       = "s3://${var.bucket_name}/raw"
    "--OUTPUT_PATH"                      = "s3://${var.bucket_name}"
    "--enable-metrics"                   = "true"
    "--enable-continuous-cloudwatch-log" = "true"
    "--job-bookmark-option"              = "job-bookmark-disable"
  }

  depends_on = [aws_s3_object.glue_script]
}

resource "aws_glue_crawler" "gold" {
  name          = "${var.project_name}-gold-crawler"
  database_name = aws_glue_catalog_database.main.name
  role          = var.lab_role_arn
  table_prefix  = "gold_"

  s3_target {
    path = "s3://${var.bucket_name}/gold/"
  }

  schema_change_policy {
    delete_behavior = "LOG"
    update_behavior = "UPDATE_IN_DATABASE"
  }

  depends_on = [aws_s3_object.gold_prefix]
}
