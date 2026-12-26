output "bucket" {
  value = aws_s3_bucket.data.id
}

output "pipeline_policy_arn" {
  description = "Attach this to whichever user or role uploads the files."
  value       = aws_iam_policy.pipeline.arn
}
