# Build and Run

## Build
```bash
docker build -t exposure-stage1 .
```

## Run
```bash
docker run -d --name exposure-stage1 -e PORT=8080 -p 8080:8080 exposure-stage1
```

The service will be available at `http://localhost:8080` and the health endpoint at `http://localhost:8080/health`.