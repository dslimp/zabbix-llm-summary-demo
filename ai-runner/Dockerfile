FROM python:3.12-alpine

RUN apk add --no-cache nodejs npm openssh-client sshpass && \
    npm install -g @openai/codex@0.117.0 && \
    mkdir -p /root/.codex

WORKDIR /app

COPY ai-runner/runner.py /app/runner.py
COPY SKILL.md /app/SKILL.md

ENTRYPOINT ["python3", "/app/runner.py"]
