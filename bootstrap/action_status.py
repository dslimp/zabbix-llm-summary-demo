from __future__ import annotations

import os
import sys
import time

from zabbix_utils import ZabbixAPI


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in {"enable", "disable", "status"}:
        print("usage: action_status.py <enable|disable|status>", file=sys.stderr)
        return 1
    action_name = os.environ.get("ZABBIX_ACTION_NAME", "Demo AI Summary")
    api = wait_for_login(
        normalize_url(os.environ["ZABBIX_URL"]),
        os.environ.get("ZABBIX_USER", "Admin"),
        os.environ.get("ZABBIX_PASSWORD", "zabbix"),
    )
    try:
        action = get_action(api, action_name)
        if argv[0] == "status":
            print("enabled" if int(action["status"]) == 0 else "disabled")
            return 0
        status = 0 if argv[0] == "enable" else 1
        api.action.update(actionid=str(action["actionid"]), status=status)
        print("enabled" if status == 0 else "disabled")
        return 0
    finally:
        try:
            api.logout()
        except Exception:
            pass


def normalize_url(url: str) -> str:
    return url.removesuffix("/api_jsonrpc.php")


def wait_for_login(url: str, user: str, password: str, timeout_seconds: int = 300) -> ZabbixAPI:
    deadline = time.time() + timeout_seconds
    last_error = "unknown error"
    while time.time() < deadline:
        try:
            api = ZabbixAPI(url=url)
            api.login(user=user, password=password)
            return api
        except Exception as exc:
            last_error = str(exc)
            time.sleep(5)
    raise RuntimeError(f"Timed out waiting for Zabbix API login: {last_error}")


def get_action(api: ZabbixAPI, action_name: str) -> dict[str, object]:
    result = api.action.get(filter={"name": [action_name]}, output=["actionid", "name", "status"])
    if not result:
        raise RuntimeError(f"Action not found: {action_name}")
    return result[0]


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
