FROM python:3.11-slim

WORKDIR /app

COPY app.py .

EXPOSE 8000

HEALTHCHECK --interval=2s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2); exit(0)" || exit 1

CMD ["python3", "app.py"]