ARG FROM=python:3-slim
FROM ${FROM}

WORKDIR /app

COPY app.py .

EXPOSE 8000

HEALTHCHECK --interval=2s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["python3", "app.py"]