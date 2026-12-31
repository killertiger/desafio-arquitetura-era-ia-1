"""Cria ou atualiza as chaves virtuais do gateway a cada subida, sem passo manual."""

import json
import os
import sys
import time
import urllib.error
import urllib.request

GATEWAY = "http://127.0.0.1:4000"

KEYS = [
    {
        "key": os.environ["GATEWAY_API_KEY"],
        "key_alias": "helpdesk-app",
        "models": ["ticket-classification", "reply-suggestion", "topics-report", "order-extraction"],
    },
]


def call(method: str, path: str, body: dict | None = None) -> int:
    request = urllib.request.Request(
        GATEWAY + path, method=method, data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {os.environ['LITELLM_MASTER_KEY']}",
                 "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


def wait_until_ready(seconds: int = 180) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            if call("GET", "/health/readiness") == 200:
                return
        except OSError:
            pass
        time.sleep(1)
    sys.exit("create_keys: o gateway não ficou pronto a tempo")


wait_until_ready()
for key in KEYS:
    exists = call("GET", f"/key/info?key={key['key']}") == 200
    action = "update" if exists else "generate"
    status = call("POST", f"/key/{action}", key)
    print(f"create_keys: {key['key_alias']} {action} -> {status}", flush=True)
    if status != 200:
        sys.exit(1)
