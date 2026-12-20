# Exposure — Stage 2

Build and start the service with no manual setup and no outbound network at run time:

```sh
docker build --network none -t exposure-stage-2 stage-2/
docker run -d --name exposure-stage-2 -e PORT=8080 -p 8080:8080 exposure-stage-2
```

The service binds `PORT` (default `8080`) and answers `GET /health` with `200` once ready.
