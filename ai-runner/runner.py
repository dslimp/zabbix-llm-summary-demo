from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import Request
from urllib.request import urlopen


ZABBIX_URL = os.environ.get("DEMO_ZABBIX_API_URL", "http://zabbix-web:8080/api_jsonrpc.php")
ZABBIX_USER = os.environ.get("DEMO_ZABBIX_API_USER", "Admin")
ZABBIX_PASSWORD = os.environ.get("DEMO_ZABBIX_API_PASSWORD", "zabbix")
SSH_USER = os.environ.get("DEMO_SSH_USER", "demo")
SSH_PASSWORD = os.environ.get("DEMO_SSH_PASSWORD", "demo")
CODEX_MODEL = os.environ.get("CODEX_MODEL", "").strip()
CODEX_REASONING_EFFORT = os.environ.get("CODEX_REASONING_EFFORT", "xhigh").strip() or "xhigh"
SKILL_PATH = os.environ.get("DEMO_SKILL_PATH", "/app/SKILL.md").strip()
TOKEN: str | None = None


def main(argv: list[str]) -> int:
    if len(argv) < 5:
        print("expected arguments: event_id host event_name alert_message sendto", file=sys.stderr)
        return 1
    event_id, host, event_name, alert_message, _sendto = argv[:5]
    summary = summarize(event_id, host)
    add_comment(event_id, summary)
    print(summary)
    return 0


def summarize(event_id: str, host: str) -> str:
    prompt = build_codex_prompt(event_id, host)
    with tempfile.TemporaryDirectory(prefix="codex-demo-") as temp_dir:
        prompt_path = Path(temp_dir) / "prompt.txt"
        output_path = Path(temp_dir) / "last-message.txt"
        prompt_path.write_text(prompt, encoding="utf-8")
        command = [
            "sh",
            "-lc",
            "cat "
            + shlex.quote(str(prompt_path))
            + " | codex exec"
            + (" -m " + shlex.quote(CODEX_MODEL) if CODEX_MODEL else "")
            + " -C "
            + shlex.quote(temp_dir)
            + " --skip-git-repo-check --ephemeral --color never"
            + " --dangerously-bypass-approvals-and-sandbox"
            + " -c "
            + shlex.quote(f'model_reasoning_effort="{CODEX_REASONING_EFFORT}"')
            + " -o "
            + shlex.quote(str(output_path))
            + " -",
        ]
        try:
            env = os.environ.copy()
            env["HOME"] = "/root"
            env["CODEX_HOME"] = "/root/.codex"
            env.pop("DEMO_CODEX_HOME", None)
            completed = subprocess.run(
                command,
                text=True,
                capture_output=True,
                check=False,
                env=env,
            )
        except FileNotFoundError as exc:
            raise RuntimeError(f"Codex CLI is unavailable: {exc}") from exc
        if output_path.exists():
            text = output_path.read_text(encoding="utf-8").strip()
            if text:
                return text
        if completed.returncode != 0:
            message = compact_codex_error(completed.stderr, completed.stdout)
            raise RuntimeError(message)
        text = completed.stdout.strip()
        if text:
            return text
    raise RuntimeError("No summary returned by Codex")


def build_codex_prompt(event_id: str, host: str) -> str:
    instructions = load_skill_instructions()
    payload = json.dumps(
        {
            "event_id": event_id,
            "host": host,
            "access": {
                "zabbix_api_url": ZABBIX_URL,
                "zabbix_api_user": ZABBIX_USER,
                "zabbix_api_password": ZABBIX_PASSWORD,
                "ssh_user": SSH_USER,
                "ssh_password": SSH_PASSWORD,
            },
        },
        ensure_ascii=False,
        indent=2,
    )
    return f"{instructions}\n\nJSON payload:\n{payload}\n"


def load_skill_instructions() -> str:
    fallback = (
        "Return exactly one short English sentence for a Zabbix problem update. "
        "Use only read-only evidence. "
        "State the most useful finding only."
    )
    if not SKILL_PATH:
        return fallback
    try:
        text = Path(SKILL_PATH).read_text(encoding="utf-8").strip()
    except OSError:
        return fallback
    if text.startswith("---\n"):
        parts = text.split("\n---\n", 1)
        if len(parts) == 2:
            text = parts[1].strip()
    if not text:
        return fallback
    return text


def clip_text(value: object, limit: int) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    if len(text) <= limit:
        return text
    return f"{text[: limit - 3].rstrip()}..."


def compact_codex_error(stderr_text: str, stdout_text: str) -> str:
    lines = [line.strip() for line in f"{stderr_text}\n{stdout_text}".splitlines() if line.strip()]
    for line in reversed(lines):
        if line.startswith("ERROR:"):
            return line
    if lines:
        return f"Codex summary failed: {clip_text(lines[-1], 220)}"
    return "Codex summary failed."


def add_comment(event_id: str, summary: str) -> None:
    token = login()
    api_call(
        "event.acknowledge",
        {
            "eventids": [int(event_id)],
            "action": 4,
            "message": f"AI summary: {summary}",
        },
        token,
    )


def login() -> str:
    global TOKEN
    if TOKEN:
        return TOKEN
    for params in ({"username": ZABBIX_USER, "password": ZABBIX_PASSWORD}, {"user": ZABBIX_USER, "password": ZABBIX_PASSWORD}):
        result = api_call("user.login", params, None)
        if isinstance(result, str) and result:
            TOKEN = result
            return result
    raise RuntimeError("Zabbix API login failed")


def api_call(method: str, params: dict[str, object], auth: str | None) -> object:
    payload: dict[str, object] = {
        "jsonrpc": "2.0",
        "method": method,
        "params": params,
        "id": int(time.time() * 1000),
    }
    if auth is not None:
        payload["auth"] = auth
    request = Request(
        ZABBIX_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json-rpc"},
        method="POST",
    )
    with urlopen(request, timeout=30) as response:
        raw = response.read().decode("utf-8")
    parsed = json.loads(raw)
    if "error" in parsed:
        detail = parsed["error"]
        if isinstance(detail, dict):
            message = detail.get("message") or "Zabbix API error"
            data = detail.get("data")
            raise RuntimeError(f"{message}: {data}" if data else str(message))
        raise RuntimeError(str(detail))
    return parsed.get("result")


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
