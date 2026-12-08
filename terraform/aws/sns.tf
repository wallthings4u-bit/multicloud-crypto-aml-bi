resource "aws_sns_topic" "aml_alerts" {
  name = "crypto-aml-high-alerts"
}

resource "aws_sns_topic_subscription" "email_alert" {
  topic_arn = aws_sns_topic.aml_alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}
