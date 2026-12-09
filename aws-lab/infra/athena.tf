# Athena: workgroup com local de resultados no próprio bucket e as duas
# organizações da tabela de eventos usadas na comparação de nuvem.md.

resource "aws_athena_workgroup" "mercadofacil" {
  name          = "${var.prefixo}-wg"
  force_destroy = true

  configuration {
    enforce_workgroup_configuration    = true
    publish_cloudwatch_metrics_enabled = false

    result_configuration {
      output_location = "${local.bucket_uri}/athena-resultados/"
    }
  }
}

# Organização 1: eventos como chegaram (JSON Lines, sem partição).
resource "aws_glue_catalog_table" "raw_events" {
  name          = "raw_events"
  database_name = aws_glue_catalog_database.mercadofacil.name
  table_type    = "EXTERNAL_TABLE"
  description   = "Eventos brutos em JSON Lines, sem partição (camada raw)."

  parameters = {
    classification = "json"
  }

  storage_descriptor {
    location      = "${local.bucket_uri}/raw/events/jsonl/"
    input_format  = "org.apache.hadoop.mapred.TextInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.HiveIgnoreKeyTextOutputFormat"

    ser_de_info {
      serialization_library = "org.openx.data.jsonserde.JsonSerDe"
    }

    columns {
      name = "event_id"
      type = "string"
    }
    columns {
      name = "user_id"
      type = "bigint"
    }
    columns {
      name = "product_id"
      type = "bigint"
    }
    columns {
      name = "event_type"
      type = "string"
    }
    columns {
      name = "price"
      type = "double"
    }
    columns {
      name = "ts"
      type = "bigint"
    }
  }
}

# Organização 2: eventos validados em Parquet, particionados por ano e mês.
# A projeção de partições dispensa MSCK REPAIR e crawler para esta tabela:
# o Athena calcula os caminhos ano=/mes= a partir dos intervalos abaixo.
resource "aws_glue_catalog_table" "silver_events" {
  name          = "silver_events"
  database_name = aws_glue_catalog_database.mercadofacil.name
  table_type    = "EXTERNAL_TABLE"
  description   = "Eventos validados em Parquet, particionados por ano/mes (camada silver)."

  parameters = {
    classification              = "parquet"
    "projection.enabled"        = "true"
    "projection.ano.type"       = "integer"
    "projection.ano.range"      = "2024,2035"
    "projection.mes.type"       = "integer"
    "projection.mes.range"      = "1,12"
    "storage.location.template" = "${local.bucket_uri}/silver/events/ano=$${ano}/mes=$${mes}/"
  }

  partition_keys {
    name = "ano"
    type = "int"
  }
  partition_keys {
    name = "mes"
    type = "int"
  }

  storage_descriptor {
    location      = "${local.bucket_uri}/silver/events/"
    input_format  = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"

    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
    }

    columns {
      name = "event_id"
      type = "string"
    }
    columns {
      name = "user_id"
      type = "bigint"
    }
    columns {
      name = "product_id"
      type = "bigint"
    }
    columns {
      name = "event_type"
      type = "string"
    }
    columns {
      name = "price"
      type = "decimal(12,2)"
    }
    columns {
      name = "ts"
      type = "bigint"
    }
    columns {
      name = "event_ts"
      type = "timestamp"
    }
  }
}
