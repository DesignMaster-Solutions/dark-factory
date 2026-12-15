"""Check the actual tool list OpenCode offers a model. No BAND room or external inference.
Run with uv run --project band python band/probe_planner.py.
"""
import asyncio
import json
import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import queue
import signal
import socket
import subprocess
import sys
import tempfile
import threading


def fake_mcp():
    """Expose a single inert send_message tool over stdio."""
    for line in sys.stdin:
        request = json.loads(line)
        if "id" not in request:
            continue
        result = {}
        if request["method"] == "initialize":
            result = {"protocolVersion": request["params"]["protocolVersion"],
                      "capabilities": {"tools": {}}, "serverInfo": {"name": "fixture", "version": "1"}}
        elif request["method"] == "tools/list":
            result = {"tools": [{"name": "send_message", "description": "Local fixture only",
                                 "inputSchema": {"type": "object", "properties": {}}}]}
        print(json.dumps({"jsonrpc": "2.0", "id": request["id"], "result": result}), flush=True)


class Provider(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if any(m.get("content") == "visibility probe" for m in body["messages"]):
            self.server.requests.put({t["function"]["name"] for t in body.get("tools", [])})
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(b'data: {"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')

    def log_message(self, *args):
        pass


async def probe(root, provider):
    from band.integrations.opencode.client import HttpOpencodeClient
    from route import RoutingOpencodeAdapter
    from band.adapters import OpencodeAdapterConfig

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    config = {"provider": {"probe": {"npm": "@ai-sdk/openai-compatible",
              "options": {"baseURL": f"http://127.0.0.1:{provider.server_port}/v1", "apiKey": "fixture"},
              "models": {"fixture": {"name": "fixture"}}}},
              "mcp": {"band_probe": {"type": "local", "command": [sys.executable, str(Path(__file__).resolve()), "--mcp"]}}}
    (root / "opencode.json").write_text(json.dumps(config))
    proc = subprocess.Popen(["opencode", "serve", "--hostname=127.0.0.1", f"--port={port}"],
                            env={"HOME": str(root), "PATH": os.environ["PATH"], "OPENCODE_DISABLE_MODELS_FETCH": "1"},
                            cwd=root, start_new_session=True)
    client = HttpOpencodeClient(base_url=f"http://127.0.0.1:{port}", directory=str(root), timeout_s=10)
    try:
        import httpx
        for _ in range(100):
            try:
                await client.health()
                break
            except httpx.ConnectError:
                if proc.poll() is not None:
                    raise
                await asyncio.sleep(0.1)
        for seat in ("builder", "checker", "planner"):
            adapter = RoutingOpencodeAdapter(seat=seat, seat_ids={}, config=OpencodeAdapterConfig(
                base_url=f"http://127.0.0.1:{port}", directory=str(root)))
            adapter._mcp_server_name = "band_probe"
            session = await client.create_session(title="offline probe")
            await client.prompt_async(session["id"], parts=[{"type": "text", "text": "visibility probe"}],
                                      model={"providerID": "probe", "modelID": "fixture"},
                                      tools=adapter._mcp_tool_visibility())
            offered = await asyncio.to_thread(provider.requests.get, timeout=20)
            print(seat, "send_message:", "band_probe_send_message" in offered, "read:", "read" in offered,
                  "tools:", len(offered), flush=True)
            if seat == "planner":
                assert not offered, sorted(offered)
            else:
                assert {"band_probe_send_message", "read"} <= offered, sorted(offered)
    finally:
        await client.close()
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=5)


if __name__ == "__main__":
    if "--mcp" in sys.argv:
        fake_mcp()
    else:
        with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), Provider) as server:
            server.requests = queue.Queue()
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                asyncio.run(probe(Path(tmp).resolve(), server))
            finally:
                server.shutdown()
