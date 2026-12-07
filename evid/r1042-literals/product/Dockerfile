FROM python:3.12-slim

EXPOSE 8000

HEALTHCHECK CMD curl -f http://localhost:8000/health || exit 1

WORKDIR /app

COPY app.py .

CMD ["python", "app.py"]