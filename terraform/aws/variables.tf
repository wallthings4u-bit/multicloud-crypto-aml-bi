#スイッチの定義と初期設定
variable "alert_email" {
  description = "Email address for HIGH severity AML alerts"
  type        = string
}

variable "enable_sns_email_alert" {
  description = "Enable or disable SNS email notifications for HIGH severity alerts"
  type        = bool
  #特に指定がなければデフォルトでOFF
  default     = false
}