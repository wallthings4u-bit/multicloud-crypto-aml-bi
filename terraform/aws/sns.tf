resource "aws_sns_topic" "aml_alerts" {
  name = "crypto-aml-high-alerts"
}

resource "aws_sns_topic_subscription" "email_alert" {
  #スイッチが true ならメール送信設定を 1個作る、false なら 0個にする（＝作らない／既存があれば消す）
  count     = var.enable_sns_email_alert ? 1 : 0
  topic_arn = aws_sns_topic.aml_alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}
