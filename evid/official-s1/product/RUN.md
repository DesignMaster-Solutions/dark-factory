# Run the Exposure Stage 1 service

```bash
docker build -t exposure-stage-1 .
docker run -p 5000:5000 -e PORT=5000 exposure-stage-1
```

Or with Docker Compose:

```yaml
version: '3'
services:
  exposure:
    build: .
    ports:
      - "5000:5000"
    environment:
      - PORT=5000
```