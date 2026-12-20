# Exposure — Stage 1

Build and start the service with no manual setup and no outbound network at run time:

```sh
docker build --network none -t exposure-stage-1 stage-1/
docker run -d --name exposure-stage-1 -e PORT=8080 -p 8080:8080 exposure-stage-1
```

The service binds `PORT` (default `8080`) and answers `GET /health` with `200` once ready.
