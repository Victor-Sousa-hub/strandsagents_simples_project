"""
Configura no LocalStack:
  - IAM role para a Lambda
  - Lambda function que chama POST /analyze/trigger
  - EventBridge rule com cron diário às 18h UTC
  - Permission para EventBridge invocar a Lambda

Variáveis de ambiente:
  LOCALSTACK_URL  — padrão http://localstack:4566
  BACKEND_URL     — padrão http://backend:8000
"""

import io
import json
import os
import time
import zipfile

import boto3
from botocore.exceptions import ClientError

LOCALSTACK_URL = os.environ.get("LOCALSTACK_URL", "http://localstack:4566")
BACKEND_URL = os.environ.get("BACKEND_URL", "http://backend:8000")
REGION = "us-east-1"
ACCOUNT_ID = "000000000000"  # LocalStack usa este ID fictício

LAMBDA_NAME = "analyze-trigger"
RULE_NAME = "daily-analyze-18h"
ROLE_NAME = "github-monitor-lambda-role"

# ---------------------------------------------------------------------------
# Clientes boto3 apontando para o LocalStack
# ---------------------------------------------------------------------------

session = boto3.Session(
    aws_access_key_id="test",
    aws_secret_access_key="test",
    region_name=REGION,
)

_kw = {"endpoint_url": LOCALSTACK_URL}
iam = session.client("iam", **_kw)
lmb = session.client("lambda", **_kw)
events = session.client("events", **_kw)


# ---------------------------------------------------------------------------
# 1. IAM Role (LocalStack não valida, mas a API exige)
# ---------------------------------------------------------------------------

def ensure_role() -> str:
    trust = json.dumps({
        "Version": "2012-10-17",
        "Statement": [{
            "Effect": "Allow",
            "Principal": {"Service": "lambda.amazonaws.com"},
            "Action": "sts:AssumeRole",
        }],
    })
    try:
        resp = iam.create_role(RoleName=ROLE_NAME, AssumeRolePolicyDocument=trust)
        arn = resp["Role"]["Arn"]
        print(f"[IAM] Role criada: {arn}")
    except ClientError as e:
        if e.response["Error"]["Code"] == "EntityAlreadyExists":
            arn = f"arn:aws:iam::{ACCOUNT_ID}:role/{ROLE_NAME}"
            print(f"[IAM] Role já existe: {arn}")
        else:
            raise
    return arn


# ---------------------------------------------------------------------------
# 2. Zip da Lambda
# ---------------------------------------------------------------------------

def build_zip() -> bytes:
    buf = io.BytesIO()
    lambda_src = os.path.join(os.path.dirname(__file__), "lambda_trigger.py")
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(lambda_src, "lambda_trigger.py")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# 3. Lambda function
# ---------------------------------------------------------------------------

def ensure_lambda(role_arn: str) -> str:
    zip_bytes = build_zip()
    env = {"Variables": {"BACKEND_URL": BACKEND_URL}}

    try:
        resp = lmb.create_function(
            FunctionName=LAMBDA_NAME,
            Runtime="python3.12",
            Role=role_arn,
            Handler="lambda_trigger.handler",
            Code={"ZipFile": zip_bytes},
            Environment=env,
            Timeout=360,
            Description="Dispara POST /analyze/trigger diariamente às 18h",
        )
        arn = resp["FunctionArn"]
        print(f"[Lambda] Criada: {arn}")
    except ClientError as e:
        if e.response["Error"]["Code"] == "ResourceConflictException":
            lmb.update_function_code(FunctionName=LAMBDA_NAME, ZipFile=zip_bytes)
            lmb.update_function_configuration(FunctionName=LAMBDA_NAME, Environment=env)
            arn = lmb.get_function(FunctionName=LAMBDA_NAME)["Configuration"]["FunctionArn"]
            print(f"[Lambda] Atualizada: {arn}")
        else:
            raise

    # Aguarda a Lambda ficar Active (até 60s)
    for _ in range(30):
        state = lmb.get_function(FunctionName=LAMBDA_NAME)["Configuration"]["State"]
        if state == "Active":
            break
        print(f"[Lambda] Estado: {state} — aguardando...")
        time.sleep(2)
    else:
        raise RuntimeError(f"Lambda {LAMBDA_NAME} não ficou Active após 60s (estado atual: {state})")

    return arn


# ---------------------------------------------------------------------------
# 4. EventBridge rule — cron todos os dias às 18:00 UTC
# ---------------------------------------------------------------------------

def ensure_rule() -> str:
    resp = events.put_rule(
        Name=RULE_NAME,
        ScheduleExpression="cron(0 18 * * ? *)",
        State="ENABLED",
        Description="Análise diária de releases GitHub às 18h UTC",
    )
    arn = resp["RuleArn"]
    print(f"[EventBridge] Rule criada/atualizada: {arn}")
    return arn


# ---------------------------------------------------------------------------
# 5. Conecta Lambda → Rule
# ---------------------------------------------------------------------------

def add_target(lambda_arn: str) -> None:
    events.put_targets(
        Rule=RULE_NAME,
        Targets=[{"Id": "analyze-trigger-target", "Arn": lambda_arn}],
    )
    print(f"[EventBridge] Target adicionado → {lambda_arn}")


def add_permission(lambda_arn: str, rule_arn: str) -> None:
    try:
        lmb.add_permission(
            FunctionName=LAMBDA_NAME,
            StatementId="eventbridge-daily-invoke",
            Action="lambda:InvokeFunction",
            Principal="events.amazonaws.com",
            SourceArn=rule_arn,
        )
        print("[Lambda] Permission adicionada para EventBridge")
    except ClientError as e:
        if e.response["Error"]["Code"] == "ResourceConflictException":
            print("[Lambda] Permission já existe")
        else:
            raise


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("=" * 60)
    print("Configurando EventBridge Scheduler no LocalStack")
    print(f"  LocalStack : {LOCALSTACK_URL}")
    print(f"  Backend    : {BACKEND_URL}")
    print("=" * 60)

    role_arn = ensure_role()
    lambda_arn = ensure_lambda(role_arn)
    rule_arn = ensure_rule()
    add_target(lambda_arn)
    add_permission(lambda_arn, rule_arn)

    print("=" * 60)
    print("Configuração concluída!")
    print(f"  Lambda ARN : {lambda_arn}")
    print(f"  Rule ARN   : {rule_arn}")
    print(f"  Schedule   : cron(0 18 * * ? *)  →  todo dia às 18h UTC")
    print("=" * 60)
