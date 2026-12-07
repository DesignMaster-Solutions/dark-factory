FROM python:3.12-slim

COPY app.py /app.py

HEALTHCHECK CMD --interval=2s --timeout=2s --start-period=5s curl -f http://localhost:8000/health || exit 1

CMD ["python", "/app.py"]
