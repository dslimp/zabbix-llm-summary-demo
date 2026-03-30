# zabbix-llm-summary-demo

Minimal standalone demo for the article flow:

- Zabbix raises a problem
- a Zabbix Action uses a custom script media type
- the alert script starts a detached disposable runner container and returns immediately
- the runner starts Codex with the event, host, and access needed for analysis
- Codex gathers current event context, recent history, peer events, global problems, and any read-only host diagnostics it needs
- the runner writes one short summary back into the Zabbix problem update history

This demo keeps delivery inside Zabbix. Slack is intentionally out of scope here.
The goal is one short summary over the event that adds useful context instead of rephrasing the trigger.
The demo skill lives in [`SKILL.md`](SKILL.md).

## Stack

- Zabbix server
- Zabbix web UI
- PostgreSQL
- five SSH-accessible demo hosts with `zabbix_agent2`
- one bootstrap container that provisions hosts, triggers, media type, and action
- one custom `zabbix-server` image that contains the alert script and `docker` CLI
- one `ai-runner` image with the summary logic

## What the demo creates

- host group `Demo LLM Summary`
- host `demo-host-cpu`
- host `demo-host-agent`
- host `demo-host-nginx`
- host `demo-host-mem`
- host `demo-host-disk`
- trigger `Demo CPU load is high`
- trigger `Demo agent data stopped`
- trigger `Demo nginx process is down`
- trigger `Demo memory hog RSS is high`
- trigger `Demo disk free space is low`
- script media type `Demo AI Summary Script`
- trigger action `Demo AI Summary`
  - applies to all trigger problem events in the demo Zabbix instance

## Start

```bash
cd zabbix-llm-summary-demo
cp .env.example .env
docker compose up --build -d
```

Before the first run, point `DEMO_CODEX_HOME` in `.env` to a local Codex home directory. The default model settings in [`.env.example`](.env.example) use `gpt-5.4` with `xhigh` reasoning.

Open Zabbix at [http://localhost:8080](http://localhost:8080).

Default credentials:

- user: `Admin`
- password: `zabbix`

Initial bootstrap may take about 1-2 minutes on the first run.

## Trigger the demo alerts

High CPU on the first host:

```bash
docker compose exec demo-host-cpu start-cpu-burn 4 600
```

Stop the agent on the second host:

```bash
docker compose exec demo-host-agent stop-zabbix-agent
```

The third host starts with a broken `nginx` config, so `Demo nginx process is down` should appear automatically after bootstrap and the first item polls.

Restore the third host:

```bash
docker compose exec demo-host-nginx fix-nginx-config
docker compose exec demo-host-nginx start-nginx
```

Break it again for another run:

```bash
docker compose exec demo-host-nginx stop-nginx
docker compose exec demo-host-nginx break-nginx-config
docker compose exec demo-host-nginx start-nginx
```

Start the memory hog on the fourth host:

```bash
docker compose exec demo-host-mem start-memory-hog 256 600
```

Fill the small demo filesystem on the fifth host:

```bash
docker compose exec demo-host-disk fill-demo-disk 58
```

Restore the second host:

```bash
docker compose exec demo-host-agent start-zabbix-agent
```

Stop the CPU burn:

```bash
docker compose exec demo-host-cpu stop-cpu-burn
```

Stop the memory hog:

```bash
docker compose exec demo-host-mem stop-memory-hog
```

Clean up the filled filesystem:

```bash
docker compose exec demo-host-disk cleanup-demo-disk
```

Expected timing:

- `Demo CPU load is high`: usually 20-40 seconds
- `Demo agent data stopped`: usually 90-120 seconds because it is based on `nodata()`
- `Demo nginx process is down`: usually 20-40 seconds after bootstrap or after you break the config again
- `Demo memory hog RSS is high`: usually 20-40 seconds after starting the hog
- `Demo disk free space is low`: usually 20-40 seconds after filling `/demo-fill`

## Run the scenarios without LLM

Disable the trigger action first:

```bash
docker compose run --rm zabbix-bootstrap /app/action_status.py disable
```

Check the current state:

```bash
docker compose run --rm zabbix-bootstrap /app/action_status.py status
```

With the action disabled, you can run any of the helper commands above and inspect raw Zabbix problems without waiting for summaries.

Re-enable the action when you want the comments back:

```bash
docker compose run --rm zabbix-bootstrap /app/action_status.py enable
```

## What to show in the article

1. Open `Demo nginx process is down` and show the short summary in the event update history.
2. Repeat with `Demo disk free space is low` to show a cause-focused summary instead of a rephrased trigger.
3. Use `Demo memory hog RSS is high` or the built-in `Linux: Zabbix agent is not available (for 3m)` as extra examples.

Expected summary shape:

- the exact phrasing varies because the summary comes from Codex
- the output should stay short and factual
- the useful version adds cause or scope instead of repeating the alert text

## SSH access for manual diagnostics

All demo hosts allow password login for a disposable local user:

```bash
ssh demo@localhost -p 2201
ssh demo@localhost -p 2202
ssh demo@localhost -p 2203
ssh demo@localhost -p 2204
ssh demo@localhost -p 2205
```

Default password: `demo`

Useful commands inside the hosts:

```bash
demo-status
uptime
ps w
tail -n 20 /var/log/demo/actions.log
tail -n 50 /var/log/demo/zabbix-agent2.log
tail -n 50 /var/log/demo/nginx.log
tail -n 50 /var/log/demo/memory-hog.log
df -h /demo-fill
```

## Codex

The runner uses `codex exec` inside the runner container.
The summary logic stays in [`SKILL.md`](SKILL.md), not in a fixed diagnostics playbook.
The Zabbix media type script is asynchronous: it spawns the runner container and exits immediately, so Zabbix does not wait for full summary generation.

To use Codex inside the runner, set these values in `.env`:

```bash
DEMO_CODEX_HOME=$HOME/.codex
CODEX_MODEL=gpt-5.4
CODEX_REASONING_EFFORT=xhigh
```

For simplicity, the demo mounts the whole `${DEMO_CODEX_HOME}` directory into `/root/.codex/` inside the ephemeral runner container.

## Logs

Useful places to inspect when debugging the flow:

```bash
docker compose logs -f zabbix-server
docker compose logs zabbix-bootstrap
```

If you change bootstrap logic and need to re-apply hosts, items, triggers, media type, or action settings:

```bash
docker compose run --rm --build zabbix-bootstrap
```

## Notes

- This repository is a demo, not a production reference.
- In production, the surrounding flow is usually different: separate event delivery, tighter SSH access, and infrastructure inventory as a source of truth.

Stop and clean up:

```bash
docker compose down -v
```
