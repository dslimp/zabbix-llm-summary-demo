from __future__ import annotations

import os
import sys
import time

from zabbix_utils import ZabbixAPI


SCRIPT_PARAMETERS = [
    {"sortorder": "0", "value": "{ALERT.SENDTO}"},
    {"sortorder": "1", "value": "{ALERT.SUBJECT}"},
    {"sortorder": "2", "value": "{ALERT.MESSAGE}"},
]
ACTION_MESSAGE_TEMPLATE = "\n".join(
    [
        "host={HOST.HOST}",
        "event={EVENT.NAME}",
        "severity={EVENT.SEVERITY}",
        "time={EVENT.DATE} {EVENT.TIME}",
    ]
)


def main() -> int:
    url = normalize_url(os.environ["ZABBIX_URL"])
    user = os.environ.get("ZABBIX_USER", "Admin")
    password = os.environ.get("ZABBIX_PASSWORD", "zabbix")
    group_name = os.environ.get("ZABBIX_HOST_GROUP", "Demo LLM Summary")

    api = wait_for_login(url, user, password)
    try:
        group_id = ensure_host_group(api, group_name)

        cpu_host_id, cpu_interface_id = ensure_host(api, group_id, "demo-host-cpu")
        agent_host_id, agent_interface_id = ensure_host(api, group_id, "demo-host-agent")
        nginx_host_id, nginx_interface_id = ensure_host(api, group_id, "demo-host-nginx")
        mem_host_id, mem_interface_id = ensure_host(api, group_id, "demo-host-mem")
        disk_host_id, disk_interface_id = ensure_host(api, group_id, "demo-host-disk")

        ensure_item(api, cpu_host_id, cpu_interface_id, "Linux agent ping", "agent.ping", 3, "30s")
        ensure_item(
            api,
            cpu_host_id,
            cpu_interface_id,
            "Load average 1m",
            "system.cpu.load[all,avg1]",
            0,
            "30s",
        )
        ensure_item(api, agent_host_id, agent_interface_id, "Linux agent ping", "agent.ping", 3, "30s")
        ensure_item(api, nginx_host_id, nginx_interface_id, "Linux agent ping", "agent.ping", 3, "30s")
        ensure_item(
            api,
            nginx_host_id,
            nginx_interface_id,
            "nginx process count",
            "proc.num[nginx]",
            3,
            "30s",
        )
        ensure_item(api, mem_host_id, mem_interface_id, "Linux agent ping", "agent.ping", 3, "30s")
        ensure_item(
            api,
            mem_host_id,
            mem_interface_id,
            "Memory hog RSS",
            "demo.memory.rss",
            3,
            "30s",
        )
        ensure_item(api, disk_host_id, disk_interface_id, "Linux agent ping", "agent.ping", 3, "30s")
        ensure_item(
            api,
            disk_host_id,
            disk_interface_id,
            "Demo fill free %",
            "vfs.fs.size[/demo-fill,pfree]",
            0,
            "30s",
        )

        ensure_trigger(
            api,
            description="Demo CPU load is high",
            expression="avg(/demo-host-cpu/system.cpu.load[all,avg1],2m)>1.5",
            priority=4,
            tags=[{"tag": "demo", "value": "llm-summary"}],
        )
        ensure_trigger(
            api,
            description="Demo agent data stopped",
            expression="nodata(/demo-host-agent/agent.ping,90s)=1",
            priority=3,
            tags=[{"tag": "demo", "value": "llm-summary"}],
        )
        ensure_trigger(
            api,
            description="Demo nginx process is down",
            expression="last(/demo-host-nginx/proc.num[nginx])=0",
            priority=4,
            tags=[{"tag": "demo", "value": "llm-summary"}],
        )
        ensure_trigger(
            api,
            description="Demo memory hog RSS is high",
            expression="last(/demo-host-mem/demo.memory.rss)>200",
            priority=3,
            tags=[{"tag": "demo", "value": "llm-summary"}],
        )
        ensure_trigger(
            api,
            description="Demo disk free space is low",
            expression="last(/demo-host-disk/vfs.fs.size[/demo-fill,pfree])<15",
            priority=3,
            tags=[{"tag": "demo", "value": "llm-summary"}],
        )

        mediatype_id = ensure_script_mediatype(api, "Demo AI Summary Script")
        admin_user_id = ensure_admin_media(api, mediatype_id)
        ensure_action(api, os.environ.get("ZABBIX_ACTION_NAME", "Demo AI Summary"), admin_user_id, mediatype_id)

        print("Bootstrap finished: hosts, triggers, media type, and action are ready.")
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
            print(f"Waiting for Zabbix API: {last_error}", flush=True)
            time.sleep(5)
    raise RuntimeError(f"Timed out waiting for Zabbix API login: {last_error}")


def ensure_host_group(api: ZabbixAPI, name: str) -> str:
    result = api.hostgroup.get(filter={"name": [name]})
    if result:
        return str(result[0]["groupid"])
    created = api.hostgroup.create(name=name)
    return str(created["groupids"][0])


def ensure_host(api: ZabbixAPI, group_id: str, hostname: str) -> tuple[str, str]:
    existing = api.host.get(
        filter={"host": [hostname]},
        selectInterfaces=["interfaceid", "ip", "dns", "useip", "port", "type", "main"],
    )
    if existing:
        host_id = str(existing[0]["hostid"])
        api.host.update(hostid=host_id, groups=[{"groupid": group_id}])
        interfaces = existing[0].get("interfaces") or []
        if interfaces:
            interface_id = str(interfaces[0]["interfaceid"])
            api.hostinterface.update(
                interfaceid=interface_id,
                ip="",
                dns=hostname,
                useip=0,
                port="10050",
                type=1,
                main=1,
            )
            return host_id, interface_id
    created = api.host.create(
        host=hostname,
        name=hostname,
        groups=[{"groupid": group_id}],
        interfaces=[
            {
                "type": 1,
                "main": 1,
                "useip": 0,
                "ip": "",
                "dns": hostname,
                "port": "10050",
            }
        ],
    )
    host_id = str(created["hostids"][0])
    interfaces = api.hostinterface.get(
        hostids=[host_id],
        filter={"main": "1", "type": "1"},
        output=["interfaceid"],
    )
    if not interfaces:
        raise RuntimeError(f"Main agent interface not found for host {hostname}")
    return host_id, str(interfaces[0]["interfaceid"])


def ensure_item(
    api: ZabbixAPI,
    host_id: str,
    interface_id: str,
    name: str,
    key: str,
    value_type: int,
    delay: str,
) -> str:
    create_payload = {
        "hostid": host_id,
        "interfaceid": interface_id,
        "name": name,
        "key_": key,
        "type": 0,
        "value_type": value_type,
        "delay": delay,
    }
    update_payload = {
        "interfaceid": interface_id,
        "name": name,
        "key_": key,
        "type": 0,
        "value_type": value_type,
        "delay": delay,
    }
    result = api.item.get(
        hostids=[host_id],
        filter={"key_": [key]},
        output=["itemid", "key_"],
    )
    if result:
        item_id = str(result[0]["itemid"])
        api.item.update(itemid=item_id, **update_payload)
        return item_id
    created = api.item.create(**create_payload)
    return str(created["itemids"][0])


def ensure_trigger(
    api: ZabbixAPI,
    description: str,
    expression: str,
    priority: int,
    tags: list[dict[str, str]],
) -> str:
    payload = {
        "description": description,
        "expression": expression,
        "priority": priority,
        "manual_close": 1,
        "tags": tags,
    }
    result = api.trigger.get(filter={"description": [description]}, output=["triggerid", "description"])
    if result:
        trigger_id = str(result[0]["triggerid"])
        api.trigger.update(triggerid=trigger_id, **payload)
        return trigger_id
    created = api.trigger.create(**payload)
    return str(created["triggerids"][0])


def ensure_script_mediatype(api: ZabbixAPI, name: str) -> str:
    payload = {
        "type": "1",
        "name": name,
        "exec_path": "ai_summary.sh",
        "status": "0",
        "maxattempts": "1",
        "attempt_interval": "10s",
        "parameters": SCRIPT_PARAMETERS,
    }
    result = api.mediatype.get(filter={"name": [name]}, output=["mediatypeid", "name"])
    if result:
        mediatype_id = str(result[0]["mediatypeid"])
        api.mediatype.update(mediatypeid=mediatype_id, **payload)
        return mediatype_id
    created = api.mediatype.create(**payload)
    return str(created["mediatypeids"][0])


def ensure_admin_media(api: ZabbixAPI, mediatype_id: str) -> str:
    users = api.user.get(
        filter={"username": ["Admin"]},
        output=["userid", "username"],
        selectMedias=["mediatypeid", "sendto", "active", "severity", "period"],
    )
    if not users:
        raise RuntimeError("Admin user not found")
    user = users[0]
    medias = list(user.get("medias") or [])
    for media in medias:
        if str(media.get("mediatypeid")) == mediatype_id:
            return str(user["userid"])
    medias.append(
        {
            "mediatypeid": mediatype_id,
            "sendto": ["demo"],
            "active": 0,
            "severity": 63,
            "period": "1-7,00:00-24:00",
        }
    )
    api.user.update(userid=str(user["userid"]), medias=medias)
    return str(user["userid"])


def ensure_action(api: ZabbixAPI, name: str, admin_user_id: str, mediatype_id: str) -> str:
    payload = {
        "name": name,
        "eventsource": 0,
        "esc_period": "1m",
        "status": 0,
        "filter": {
            "evaltype": 0,
            "conditions": [],
        },
        "operations": [
            {
                "operationtype": 0,
                "esc_step_from": 1,
                "esc_step_to": 1,
                "opmessage_usr": [{"userid": admin_user_id}],
                "opmessage": {
                    "default_msg": 0,
                    "mediatypeid": mediatype_id,
                    "subject": "{EVENT.ID}|{HOST.HOST}|{EVENT.NAME}",
                    "message": ACTION_MESSAGE_TEMPLATE,
                },
            }
        ],
    }
    result = api.action.get(filter={"name": [name]}, output=["actionid", "name"])
    if result:
        action_id = str(result[0]["actionid"])
        api.action.update(actionid=action_id, **payload)
        return action_id
    created = api.action.create(**payload)
    return str(created["actionids"][0])


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
