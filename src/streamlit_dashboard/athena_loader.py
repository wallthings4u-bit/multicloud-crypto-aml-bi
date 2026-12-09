import pandas as pd
from athena_dev_loader import execute_dev_query
from athena_prod_loader import execute_prod_query, is_aws_available
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
from data_loader import RULE_MASTER


# 環境やデモ指定に応じて dev（DuckDB）と prod（Amazon Athena）を振り分け
def run_athena_query(sql: str, force_demo: bool = False) -> tuple[pd.DataFrame, dict]:
    if force_demo or not is_aws_available():
        return execute_dev_query(sql)
    try:
        return execute_prod_query(sql)
    except (NoCredentialsError, BotoCoreError, ClientError):
        return execute_dev_query(sql)


__all__ = ["RULE_MASTER", "is_aws_available", "run_athena_query"]
