# Optional S3 copy (never applied)

This Terraform has **never been planned or applied against AWS**. No bucket exists. It passes
`fmt`, `validate` and a `terraform test` in which every AWS call is mocked, so AWS itself could
still refuse something, for example a bucket name that's already taken.

It describes one bucket (versioned, encrypted, no public access, HTTPS only), clean-up of replaced
copies after 90 days, a policy that can list, read and add files but not delete them, and a
monthly budget email. The email is a warning, not a cap: AWS keeps charging after it.

Check it without an AWS account:

    terraform -chdir=infra fmt -check -recursive
    terraform -chdir=infra init -backend=false
    terraform -chdir=infra validate
    terraform -chdir=infra test
