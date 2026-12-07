FROM python:3.11-slim

WORKDIR /app

COPY main.py .

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD python3 -c "import urllib.request; import json; r = urllib.request.urlopen('http://localhost/health'); assert r.status == 200; assert json.loads(r.read().decode())['status'] == 'ok'"

CMD ["python3", "main.py"]