"""Optional loopback MCP bridge for the local Studio API."""

import hmac
import json
import os
import re
import urllib.error
import urllib.request

from mcp.server import MCPServer
from starlette.responses import PlainTextResponse

API = "http://127.0.0.1:8765/v1"
HOSTS = {"127.0.0.1:8766", "localhost:8766"}
ORIGINS = {"http://" + host for host in HOSTS}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_api(token, endpoint, body=None):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(API + endpoint, data=data, headers={
        "Authorization":"Bearer " + token, "Content-Type":"application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=10) as response:
            payload = response.read(1024 * 1024 + 1)
        if len(payload) > 1024 * 1024:
            raise ValueError("Studio response exceeds the limit")
        return json.loads(payload)
    except (OSError, ValueError, urllib.error.URLError):
        raise ValueError("Local Studio API request failed") from None


class BearerGate:
    def __init__(self, app, token):
        self.app, self.token = app, token.encode()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = {k.lower():v for k,v in scope["headers"]}
            host = headers.get(b"host", b"").decode("latin1")
            origin = headers.get(b"origin", b"").decode("latin1")
            if host not in HOSTS or (origin and origin not in ORIGINS):
                await PlainTextResponse("Forbidden", status_code=403)(scope, receive, send)
                return
            provided = headers.get(b"authorization", b"")
            if not hmac.compare_digest(provided, b"Bearer " + self.token):
                await PlainTextResponse("Authentication required", status_code=401,
                    headers={"WWW-Authenticate":"Bearer"})(scope, receive, send)
                return
        await self.app(scope, receive, send)


def create_app(mcp_token=None, api_token=None, fetch=request_api):
    mcp_token = mcp_token or os.environ.get("MESHORY_MCP_TOKEN", "")
    api_token = api_token or os.environ.get("MESHORY_API_TOKEN", "")
    if any(len(t) < 32 or len(t) > 512 or not t.isascii() or not t.isprintable() for t in (mcp_token, api_token)):
        raise RuntimeError("Set distinct valid Studio and MCP tokens of at least 32 characters")
    if hmac.compare_digest(mcp_token, api_token):
        raise RuntimeError("Studio and MCP tokens must be distinct")
    server = MCPServer("Meshory local Studio", version="0.1.0")

    @server.tool()
    def studio_health() -> dict:
        """Read the local Studio worker capability summary."""
        health = fetch(api_token, "/health")
        return {k:health.get(k) for k in ("api_version", "worker_ready", "operations", "generation_available", "devices")}

    @server.tool()
    def studio_job(job_id: str) -> dict:
        """Read the status of a local Studio job by its ID."""
        if not re.fullmatch(r"[0-9a-f]{32}", job_id):
            raise ValueError("Invalid job ID")
        job = fetch(api_token, "/jobs/" + job_id)
        return {"id":job["id"], "status":job["status"], "progress":job["progress"],
                "operation":job["request"]["operation"], "batch_id":job.get("batch_id")}

    @server.tool()
    def inspect_stl(sha256: str, confirm: bool = False) -> dict:
        """Queue analysis of an existing local artifact after explicit user confirmation."""
        if not confirm or not re.fullmatch(r"[0-9a-f]{64}", sha256):
            raise ValueError("A valid artifact checksum and confirmation are required")
        job = fetch(api_token, "/jobs", {"operation":"analyze_stl", "sha256":sha256})
        return {"id":job["id"], "status":job["status"]}

    return BearerGate(server.streamable_http_app(json_response=True, stateless_http=True, host="127.0.0.1"), mcp_token)
