FROM python:3.12-slim

EXPOSE 8000

COPY app.py /app/

HEALTHCHECK --interval=1s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')" || exit 1

CMD ["python", "/app/app.py"]
