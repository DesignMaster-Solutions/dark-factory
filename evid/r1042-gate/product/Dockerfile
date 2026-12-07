FROM python:3.12-slim
WORKDIR /app
COPY app.py .
HEALTHCHECK --interval=2s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5)"
CMD ["python3", "app.py"]