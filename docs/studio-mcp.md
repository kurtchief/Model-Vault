# Local Studio MCP bridge

The optional bridge exposes the local Studio API through MCP Streamable HTTP.
It uses the official Python SDK, a separate bearer token and a fixed loopback
API destination. It accepts requests only for the listed loopback hosts and
origins. The bridge is intended for a single trusted local user. It does not
provide an OAuth authorization server or a remote deployment configuration.

## Start locally

Start the Studio service as described in [service setup](studio-service.md).
In a separate PowerShell session, set `MESHORY_API_TOKEN` to the same session
token used by the service. Set `MESHORY_MCP_TOKEN` to a different random token
of at least 32 characters. Keep both tokens out of files and command history.
Then run from the repository root

```powershell
uv --directory studio-service sync --locked --extra mcp
uv --directory studio-service run --locked --extra mcp uvicorn meshory.mcp_bridge:create_app --factory --host 127.0.0.1 --port 8766 --no-access-log
```

Configure a trusted MCP client to use `http://127.0.0.1:8766/mcp` with an
`Authorization` header containing the MCP bearer token. Use the client's secure
credential storage. Stop the bridge with Ctrl+C. Do not expose this listener to
the network. Remote access requires a separately reviewed authentication and
transport configuration.

## Tools

- `studio_health` returns the local worker capability summary.
- `studio_job` returns status for a validated job ID.
- `inspect_stl` queues analysis of an existing artifact checksum. The client
  must obtain user confirmation before setting `confirm` to true. The tool
  cannot upload files or select filesystem paths.

Protocol tests cover authentication, origin rejection, tool discovery and
confirmation. A loopback test also connects the bridge to a temporary Studio
service. Use with an independently configured MCP client remains to be verified.
