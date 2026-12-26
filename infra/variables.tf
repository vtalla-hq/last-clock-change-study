variable "region" {
  description = "AWS region. The default keeps the files in Canada."
  type        = string
  default     = "ca-central-1"
}

variable "bucket_name" {
  description = "Globally unique bucket name."
  type        = string
  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.bucket_name))
    error_message = "Use 3 to 63 lowercase letters, digits or hyphens."
  }
}

variable "budget_alert_email" {
  description = "Who gets the budget emails. No default, so it can't be forgotten."
  type        = string
  validation {
    condition     = can(regex("^[^@ ]+@[^@ ]+$", var.budget_alert_email))
    error_message = "Give one email address."
  }
}

variable "monthly_budget_usd" {
  description = "Emails go out at 80% spent and when the forecast passes 100%."
  type        = number
  default     = 1
  validation {
    condition     = var.monthly_budget_usd > 0 && var.monthly_budget_usd <= 20
    error_message = "Keep it above 0 and at most 20 USD; data/raw was 71 MB when this was written."
  }
}

variable "keep_replaced_days" {
  description = "Days to keep a copy after it has been overwritten."
  type        = number
  default     = 90
  validation {
    condition     = var.keep_replaced_days >= 30
    error_message = "Keep replaced copies for at least 30 days."
  }
}
