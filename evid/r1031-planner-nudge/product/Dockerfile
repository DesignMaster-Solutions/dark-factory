FROM python:3.12-slim

COPY app.py /app.py

HEALTHCHECK --interval=2s --timeout=5s --start-period=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')" || exit 1

CMD ["python", "/app.py"]