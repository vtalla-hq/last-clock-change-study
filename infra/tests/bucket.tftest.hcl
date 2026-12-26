# No AWS account is touched: every AWS call is mocked. The IAM documents are computed by
# the provider, which is mocked too, so the checks read their inputs, not the final JSON.
mock_provider "aws" {
  mock_data "aws_iam_policy_document" {
    defaults = { json = "{}" }
  }
  mock_resource "aws_s3_bucket" {
    defaults = { arn = "arn:aws:s3:::lcc-test-bucket" }
  }
}

variables {
  bucket_name        = "lcc-test-bucket"
  budget_alert_email = "owner@example.com"
}

run "bucket_is_private_and_versioned" {
  command = apply # against the mock; needed to see computed values such as the ARN

  assert {
    condition = alltrue([
      aws_s3_bucket_public_access_block.data.block_public_acls,
      aws_s3_bucket_public_access_block.data.block_public_policy,
      aws_s3_bucket_public_access_block.data.ignore_public_acls,
      aws_s3_bucket_public_access_block.data.restrict_public_buckets,
    ])
    error_message = "All four public access blocks must be on."
  }
  assert {
    condition     = aws_s3_bucket_versioning.data.versioning_configuration[0].status == "Enabled"
    error_message = "Versioning must be on."
  }
  assert {
    condition = one([
      for r in aws_s3_bucket_server_side_encryption_configuration.data.rule :
      r.apply_server_side_encryption_by_default[0].sse_algorithm
    ]) == "AES256"
    error_message = "Encryption at rest must be set."
  }
  assert {
    condition     = length(aws_s3_bucket_lifecycle_configuration.data.rule[0].expiration) == 0
    error_message = "Current files must never expire."
  }
  assert {
    condition     = one(data.aws_iam_policy_document.tls_only.statement[0].condition).variable == "aws:SecureTransport"
    error_message = "Plain HTTP must be denied."
  }
}

run "pipeline_can_only_list_read_and_add" {
  command = apply

  assert {
    condition = toset(flatten([
      for s in data.aws_iam_policy_document.pipeline.statement : s.actions
    ])) == toset(["s3:ListBucket", "s3:GetObject", "s3:PutObject"])
    error_message = "No other action, delete above all, belongs in the pipeline policy."
  }
  assert {
    condition = toset(data.aws_iam_policy_document.pipeline.statement[1].resources) == toset([
      "arn:aws:s3:::lcc-test-bucket/raw/*", "arn:aws:s3:::lcc-test-bucket/marts/*",
    ])
    error_message = "Object access must stay inside raw/ and marts/."
  }
}

run "budget_uses_the_variables" {
  command = apply
  variables {
    monthly_budget_usd = 5
  }

  assert {
    condition     = aws_budgets_budget.monthly.limit_amount == "5"
    error_message = "The budget must follow the variable."
  }
  assert {
    condition = length(aws_budgets_budget.monthly.notification) == 2 && alltrue([
      for n in aws_budgets_budget.monthly.notification : contains(n.subscriber_email_addresses, "owner@example.com")
    ])
    error_message = "Both alerts must reach the given address."
  }
}

run "large_budget_is_refused" {
  command = plan
  variables {
    monthly_budget_usd = 500
  }
  expect_failures = [var.monthly_budget_usd]
}
