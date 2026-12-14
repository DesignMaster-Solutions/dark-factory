FROM python:3.11-slim

WORKDIR /app

COPY app.py .

RUN python -m compileall app.py

HEALTHCHECK --interval=2s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/health', timeout=5)"

EXPOSE 5000

CMD ["python3", "app.py"]