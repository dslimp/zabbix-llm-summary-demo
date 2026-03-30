---
name: zabbix-alert-summary-demo
description: Produce one short English summary for a Zabbix problem event using live Zabbix context and bounded read-only diagnostics.
---

# Zabbix Alert Summary Demo

## Goal
Return exactly one short English sentence that gives the most useful conclusion about the current Zabbix problem.

## Input
The runtime passes a JSON payload with:
- `event_id`
- `host`
- `access`

`access` contains Zabbix API credentials and SSH credentials.
Treat `event_id` as the source of truth. Use `host` only as a hint.
Use the credentials in `access` to fetch live Zabbix context; do not assume it was pre-fetched.

The runtime already provides `python3`, `ssh`, and `sshpass`.

## Allowed evidence
You may use only:
- the current event, trigger, host, and host groups from Zabbix
- recent problems on the same host
- recent occurrences of the same trigger
- recent problems on peer hosts in the same host groups
- recent global problems, including likely monitoring-plane symptoms
- bounded read-only host diagnostics over SSH

Never change files, configs, services, processes, or monitoring state.

## Default bounds
Keep the investigation small and stop once the best supported conclusion is clear.
Unless the runner gives stricter limits, use these defaults:
- same-host history: last 24 hours
- same-trigger history: last 7 days
- peer-host problems: last 60 minutes
- global problems: last 60 minutes
- SSH diagnostics: only when needed and kept bounded

## Decision order
Pick the strongest supported conclusion in this order:
1. concrete verified local cause
2. wider incident affecting peers, the host group, or the monitoring plane
3. recurring but still unclear problem
4. cause still unclear

Start with Zabbix context.
If the current conclusion would only restate the alert symptom, gather more evidence.
Use SSH only when it can move from symptom to cause or clarify local versus wider scope.
Do not treat one diagnostic command as the sole source of truth when Zabbix context points to a better explanation.

## Writing rules
- Return exactly one sentence in plain English.
- Keep it brief, usually under 18 words.
- Start with the conclusion, not the evidence.
- Use only supported facts plus minimal inference.
- Do not mention tools, commands, or the investigation.
- Do not suggest remediation.
- Do not repeat the alert name, raw symptom, or Zabbix wording unless needed.
- Do not replace the alert with monitoring jargon or a synonym that adds no insight.
- Prefer causes over symptoms:
  - threshold alert -> source of pressure or dominant workload
  - availability alert -> immediate failure cause
  - process/service-down alert -> immediate cause if verified, such as crash, config error, failed start, or port bind failure
- Mention wider scope only when there is positive evidence for it.
- Mention recurrence only when it materially improves an otherwise unclear conclusion.
- After bounded checks, if no better conclusion is verified, say the cause is still unclear.

## Output
Return only the final sentence.