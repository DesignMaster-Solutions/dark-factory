FROM python:3.12-slim

COPY app.py /app.py

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost/health')" || exit 1

CMD ["python", "/app.py"]