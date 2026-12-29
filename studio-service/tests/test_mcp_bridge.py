import pytest
from starlette.testclient import TestClient

pytest.importorskip("mcp.server")
from meshory.mcp_bridge import create_app

MCP_TOKEN = "m" * 32
API_TOKEN = "a" * 32


def test_mcp_requires_distinct_tokens():
    with pytest.raises(RuntimeError):
        create_app(MCP_TOKEN, MCP_TOKEN)
    with pytest.raises(RuntimeError):
        create_app("short", API_TOKEN)


def test_mcp_http_auth_and_tool_calls():
    calls = []
    def fetch(token, endpoint, body=None):
        calls.append((endpoint, body))
        assert token == API_TOKEN
        if endpoint == "/health":
            return {"api_version":1, "worker_ready":True, "secret":"hidden"}
        return {"id":"b"*32, "status":"queued"}

    app = create_app(MCP_TOKEN, API_TOKEN, fetch)
    with TestClient(app, base_url="http://127.0.0.1:8766") as client:
        headers = {"Authorization":"Bearer " + MCP_TOKEN, "Accept":"application/json, text/event-stream"}
        assert client.post("/mcp", json={}).status_code == 401
        assert client.post("/mcp", headers={**headers,"Origin":"https://example.org"}, json={}).status_code == 403
        init = client.post("/mcp", headers=headers, json={"jsonrpc":"2.0", "id":1, "method":"initialize",
            "params":{"protocolVersion":"2025-11-25", "capabilities":{}, "clientInfo":{"name":"test", "version":"1"}}})
        assert init.status_code == 200, init.text
        headers["MCP-Protocol-Version"] = "2025-11-25"
        listed = client.post("/mcp", headers=headers, json={"jsonrpc":"2.0", "id":2, "method":"tools/list"})
        assert listed.status_code == 200, listed.text
        assert {t["name"] for t in listed.json()["result"]["tools"]} == {"studio_health", "studio_job", "inspect_stl"}
        health = client.post("/mcp", headers=headers, json={"jsonrpc":"2.0", "id":3, "method":"tools/call",
            "params":{"name":"studio_health", "arguments":{}}})
        assert health.status_code == 200 and "hidden" not in health.text
        refused = client.post("/mcp", headers=headers, json={"jsonrpc":"2.0", "id":4, "method":"tools/call",
            "params":{"name":"inspect_stl", "arguments":{"sha256":"c"*64}}})
        assert refused.json()["result"]["isError"]
        accepted = client.post("/mcp", headers=headers, json={"jsonrpc":"2.0", "id":5, "method":"tools/call",
            "params":{"name":"inspect_stl", "arguments":{"sha256":"c"*64, "confirm":True}}})
        assert not accepted.json()["result"].get("isError", False)
        assert calls == [("/health", None), ("/jobs", {"operation":"analyze_stl", "sha256":"c"*64})]


def test_mcp_bridge_to_live_loopback_service(tmp_path, monkeypatch):
    import socket
    import threading
    import time
    import uvicorn
    from meshory import mcp_bridge
    from meshory.api import create_app as studio_app

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(128)
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(studio_app(tmp_path, API_TOKEN), log_level="error", access_log=False))
    thread = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 15
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server.started
        monkeypatch.setattr(mcp_bridge, "API", f"http://127.0.0.1:{port}/v1")
        with TestClient(create_app(MCP_TOKEN, API_TOKEN), base_url="http://127.0.0.1:8766") as client:
            headers = {"Authorization":"Bearer " + MCP_TOKEN, "Accept":"application/json, text/event-stream",
                       "MCP-Protocol-Version":"2025-11-25"}
            response = client.post("/mcp", headers=headers, json={"jsonrpc":"2.0", "id":1,
                "method":"tools/call", "params":{"name":"studio_health", "arguments":{}}})
            assert response.status_code == 200 and not response.json()["result"].get("isError", False)
            assert '"worker_ready":true' in response.text.replace("\\\"", '"').replace(" ", "")
    finally:
        server.should_exit = True
        thread.join(timeout=15)
        sock.close()
        assert not thread.is_alive()
