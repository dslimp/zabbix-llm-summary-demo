FROM zabbix/zabbix-agent2:alpine-7.0-latest

USER root

RUN apk add --no-cache nginx openssh-server procps python3 shadow && adduser -D -s /bin/sh demo && mkdir -p /run/sshd /run/nginx /etc/nginx/http.d /etc/zabbix/zabbix_agent2.d /var/log/demo && chown -R demo:demo /home/demo /var/log/demo

COPY entrypoint.sh /usr/local/bin/demo-entrypoint.sh
COPY bin/ /usr/local/bin/

RUN chmod 0755 /usr/local/bin/*

EXPOSE 22 80 10050

ENTRYPOINT ["/usr/local/bin/demo-entrypoint.sh"]
