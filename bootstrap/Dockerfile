FROM python:3.12-alpine

WORKDIR /app

RUN pip install --no-cache-dir zabbix_utils

COPY *.py /app/

ENTRYPOINT ["python3"]
CMD ["/app/bootstrap.py"]
