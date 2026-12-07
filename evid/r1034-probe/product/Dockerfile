FROM python:3.12-slim
COPY app.py /app.py
HEALTHCHECK --interval=1s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health') or exit(0)"
CMD ["python3", "/app.py"]
