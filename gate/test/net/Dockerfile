FROM python:3.12-slim
# a dependency fetched at build time: must fail the gate
RUN pip install --no-cache-dir requests
CMD ["python", "-c", "import requests, time; time.sleep(3600)"]
