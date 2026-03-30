#!/bin/sh
set -eu

: "${DEMO_ROLE:=generic}"
: "${DEMO_SSH_USER:=demo}"
: "${DEMO_SSH_PASSWORD:=demo}"
: "${ZBX_SERVER_HOST:=zabbix-server}"
: "${ZBX_HOSTNAME:=$(hostname)}"

echo "${DEMO_SSH_USER}:${DEMO_SSH_PASSWORD}" | chpasswd

mkdir -p /run/sshd /etc/zabbix/zabbix_agent2.d /var/log/demo /demo-fill
touch \
    /var/log/demo/actions.log \
    /var/log/demo/disk.log \
    /var/log/demo/memory-hog.log \
    /var/log/demo/nginx.log \
    /var/log/demo/sshd.log \
    /var/log/demo/zabbix-agent2.log
printf '%s\n' "${DEMO_ROLE}" >/etc/demo-role

cat >/etc/ssh/sshd_config <<EOF
Port 22
Protocol 2
HostKey /etc/ssh/ssh_host_rsa_key
HostKey /etc/ssh/ssh_host_ecdsa_key
HostKey /etc/ssh/ssh_host_ed25519_key
PermitRootLogin no
PasswordAuthentication yes
KbdInteractiveAuthentication no
ChallengeResponseAuthentication no
UsePAM no
PrintMotd no
AllowUsers ${DEMO_SSH_USER}
AllowTcpForwarding no
X11Forwarding no
PidFile /run/sshd.pid
Subsystem sftp internal-sftp
EOF

ssh-keygen -A

cat >/etc/motd <<EOF
Demo host role: ${DEMO_ROLE}
Available helpers:
  demo-status
  start-zabbix-agent
  stop-zabbix-agent
EOF

if [ "${DEMO_ROLE}" = "cpu" ]; then
cat >>/etc/motd <<EOF
  start-cpu-burn [workers] [duration_seconds]
  stop-cpu-burn
EOF
fi

if [ "${DEMO_ROLE}" = "nginx" ]; then
cat >>/etc/motd <<EOF
  break-nginx-config
  fix-nginx-config
  start-nginx
  stop-nginx
EOF
fi

if [ "${DEMO_ROLE}" = "mem" ]; then
cat >>/etc/motd <<EOF
  start-memory-hog [megabytes] [duration_seconds]
  stop-memory-hog
EOF
fi

if [ "${DEMO_ROLE}" = "disk" ]; then
cat >>/etc/motd <<EOF
  fill-demo-disk [megabytes]
  cleanup-demo-disk
EOF
fi

cat >/etc/zabbix/zabbix_agent2.conf <<EOF
PidFile=/run/zabbix_agent2.pid
LogType=file
LogFile=/var/log/demo/zabbix-agent2.log
Server=${ZBX_SERVER_HOST}
ServerActive=${ZBX_SERVER_HOST}
Hostname=${ZBX_HOSTNAME}
ListenPort=10050
Timeout=10
Include=/etc/zabbix/zabbix_agent2.d/*.conf
EOF

cat >/etc/zabbix/zabbix_agent2.d/demo-userparams.conf <<EOF
UserParameter=demo.memory.rss,/usr/local/bin/demo-memory-rss
EOF

/usr/sbin/sshd -E /var/log/demo/sshd.log
/usr/local/bin/start-zabbix-agent

if [ "${DEMO_ROLE}" = "nginx" ]; then
    /usr/local/bin/break-nginx-config
    /usr/local/bin/start-nginx || true
fi

trap 'pkill -x nginx >/dev/null 2>&1 || true; pkill -f /usr/local/bin/memory-hog.py >/dev/null 2>&1 || true; pkill -x zabbix_agent2 >/dev/null 2>&1 || true; pkill -x sshd >/dev/null 2>&1 || true; rm -f /run/demo-cpu-burn.pids /run/demo-memory-hog.pid; exit 0' INT TERM

while :; do
    if ! pgrep -x sshd >/dev/null 2>&1; then
        echo "sshd exited" >&2
        exit 1
    fi
    sleep 5
done
