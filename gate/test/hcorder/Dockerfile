FROM python:3.12-slim
COPY app.py /app.py
HEALTHCHECK CMD --interval=2s --timeout=2s python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["python", "/app.py"]
