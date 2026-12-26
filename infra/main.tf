# Optional copy of the raw files and marts in S3. Written and tested, never applied.

terraform {
  required_version = ">= 1.9, < 2.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }
}

provider "aws" {
  region = var.region
}

resource "aws_s3_bucket" "data" {
  bucket = var.bucket_name
}

resource "aws_s3_bucket_versioning" "data" {
  bucket = aws_s3_bucket.data.id
  versioning_configuration {
    status = "Enabled"
  }
}

# Amazon-managed keys: a customer KMS key has a monthly charge and this is public data.
resource "aws_s3_bucket_server_side_encryption_configuration" "data" {
  bucket = aws_s3_bucket.data.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "data" {
  bucket                  = aws_s3_bucket.data.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Current files are never expired: several sources can't be downloaded again.
# Only replaced copies and abandoned uploads are cleaned up.
resource "aws_s3_bucket_lifecycle_configuration" "data" {
  bucket     = aws_s3_bucket.data.id
  depends_on = [aws_s3_bucket_versioning.data]

  rule {
    id     = "drop-replaced-copies"
    status = "Enabled"
    filter {}
    noncurrent_version_expiration {
      noncurrent_days = var.keep_replaced_days
    }
    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }
}

data "aws_iam_policy_document" "tls_only" {
  statement {
    sid       = "DenyPlainHttp"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [aws_s3_bucket.data.arn, "${aws_s3_bucket.data.arn}/*"]
    principals {
      type        = "*"
      identifiers = ["*"]
    }
    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
}

resource "aws_s3_bucket_policy" "data" {
  bucket     = aws_s3_bucket.data.id
  policy     = data.aws_iam_policy_document.tls_only.json
  depends_on = [aws_s3_bucket_public_access_block.data]
}

# What the pipeline may do: list, read and add files in its two folders.
# No delete, so a leaked key can't erase history (versioning keeps overwritten copies).
data "aws_iam_policy_document" "pipeline" {
  statement {
    sid       = "ListOwnFolders"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.data.arn]
    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = [for f in local.folders : "${f}/*"]
    }
  }
  statement {
    sid       = "ReadAndAdd"
    actions   = ["s3:GetObject", "s3:PutObject"]
    resources = [for f in local.folders : "${aws_s3_bucket.data.arn}/${f}/*"]
  }
}

locals {
  folders = ["raw", "marts"]
}

resource "aws_iam_policy" "pipeline" {
  name        = "${var.bucket_name}-pipeline"
  description = "List, read and add files under raw/ and marts/. No delete."
  policy      = data.aws_iam_policy_document.pipeline.json
}

# An alert, not a cap: AWS keeps charging after the email is sent.
resource "aws_budgets_budget" "monthly" {
  name         = "${var.bucket_name}-monthly"
  budget_type  = "COST"
  time_unit    = "MONTHLY"
  limit_unit   = "USD"
  limit_amount = tostring(var.monthly_budget_usd)

  dynamic "notification" {
    for_each = { ACTUAL = 80, FORECASTED = 100 }
    content {
      comparison_operator        = "GREATER_THAN"
      threshold                  = notification.value
      threshold_type             = "PERCENTAGE"
      notification_type          = notification.key
      subscriber_email_addresses = [var.budget_alert_email]
    }
  }
}
