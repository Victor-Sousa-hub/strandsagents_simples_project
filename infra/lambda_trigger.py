import json
import os
import urllib.request
import urllib.error

BACKEND_URL = os.environ.get("BACKEND_URL", "http://backend:8000")


def handler(event, context):
    url = f"{BACKEND_URL}/analyze/trigger"
    req = urllib.request.Request(
        url,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            body = json.loads(resp.read())
            print(f"[analyze-trigger] OK — {body}")
            return {"statusCode": 200, "body": json.dumps(body)}
    except urllib.error.HTTPError as e:
        msg = e.read().decode()
        print(f"[analyze-trigger] HTTP {e.code} — {msg}")
        raise
    except Exception as e:
        print(f"[analyze-trigger] ERRO — {e}")
        raise
