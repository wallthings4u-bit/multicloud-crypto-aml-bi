#定期実行トリガー
# ==============================================================================
# EventBridge Scheduler（3分おきの定期実行トリガー）
# ==============================================================================

resource "aws_scheduler_schedule" "every_5_mins" {
  name       = "crypto-aml-5min-schedule"
  group_name = "default"

  flexible_time_window {
    mode = "OFF"
  }

  # 3分ごとに実行
  schedule_expression = "rate(3 minutes)"

  target {
    arn      = aws_lambda_function.aml_collector.arn
    role_arn = aws_iam_role.scheduler_role.arn
  }
}

