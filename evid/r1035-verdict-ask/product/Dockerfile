FROM python:3.12-slim

COPY server.py /app/server.py

WORKDIR /app

HEALTHCHECK --interval=2s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

CMD ["python3", "/app/server.py"]
