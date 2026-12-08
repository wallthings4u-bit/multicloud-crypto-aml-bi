# ==============================================================================
# 1. Lambda 関数（データ収集・AML判定）用の IAM 設定
# ==============================================================================

# [ロール本体] AWS Lambda サービスがこのロールを引き受け（AssumeRole）られるようにする
resource "aws_iam_role" "lambda_role" {
  name = "crypto-aml-collector-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = format("%s.%s", "lambda", "amazonaws.com") }
    }]
  })
}

# [基本権限] Lambda が実行ログを CloudWatch Logs に書き込むためのAWS公式ポリシーを付与
resource "aws_iam_role_policy_attachment" "lambda_basic" {
  role       = aws_iam_role.lambda_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# [カスタム最小権限] 特定のS3バケットへの保存と、特定のSNSトピックへの通知だけを許可
resource "aws_iam_role_policy" "lambda_custom" {
  name = "crypto-aml-s3-sns-policy"
  role = aws_iam_role.lambda_role.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:PutObject", "s3:ListBucket"]
        Resource = [aws_s3_bucket.aml_datalake.arn, "${aws_s3_bucket.aml_datalake.arn}/*"]
      },
      {
        Effect   = "Allow"
        Action   = ["sns:Publish"]
        Resource = [aws_sns_topic.aml_alerts.arn]
      }
    ]
  })
}

# ==============================================================================
# 2. EventBridge Scheduler（5分おきの定期起動）用の IAM 設定
# ==============================================================================

# [ロール本体] EventBridge Scheduler サービスがこのロールを引き受けられるようにする
resource "aws_iam_role" "scheduler_role" {
  name = "crypto-aml-scheduler-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = format("%s.%s", "scheduler", "amazonaws.com") }
    }]
  })
}

# [起動権限] 今回の Lambda 関数（crypto-aml-collector）だけを実行（InvokeFunction）できるように許可
resource "aws_iam_role_policy" "scheduler_invoke" {
  name = "crypto-aml-invoke-lambda"
  role = aws_iam_role.scheduler_role.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["lambda:InvokeFunction"]
      Resource = [aws_lambda_function.aml_collector.arn]
    }]
  })
}
