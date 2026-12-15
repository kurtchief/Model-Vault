# Studio processing service

The optional service runs independently of ModelVault. The current CPU worker
analyzes and transforms binary STL files. It does not generate models or use
GPUs. The library works without the service or Python. Enable the experimental
Meshory Studio workspace in Settings to connect to the local service. Enter the
session token in the connection form. ModelVault holds it in memory for the
current workspace session. The desktop bridge accepts only the fixed loopback
endpoint on port 8765. Provider adapters and remote connections remain in development.

The Model Workshop searches indexed STL models and submits a copy after
confirmation. The Processing Center displays job events and supports cancellation,
retry and resume. Completed transforms can be saved to a new STL file. Existing
destinations are rejected. Choose Save and import to library to place a result
inside an enabled library source. The destination must match its folder scope.
The catalog records the source asset, source checksum, operation, settings and
derived checksum. The relationship is visible in model details. If catalog
registration fails after writing, the saved file is retained for a source scan.
The Printing Studio opens the existing printing workspace.

## Local development

Install Python 3.12 and [uv](https://docs.astral.sh/uv/getting-started/installation/)
using your approved package manager. From the repository root, run the following
in PowerShell. The token stays in the current shell environment.

```powershell
uv --directory studio-service sync --locked
uv --directory studio-service run --locked pytest -q
Set-Location studio-service
$env:MESHORY_API_TOKEN = & .\.venv\Scripts\python.exe -c 'import secrets; print(secrets.token_urlsafe(48))'
$env:MESHORY_DATA_DIR = Join-Path (Get-Location) '.data'
uv run --locked uvicorn meshory.api:create_app --factory --host 127.0.0.1 --port 8765
```

On Linux, run the same `uv sync --locked` and `uv run --locked pytest -q` commands
inside `studio-service`. Generate a token with `.venv/bin/python -c 'import secrets;
print(secrets.token_urlsafe(48))'` and export it as `MESHORY_API_TOKEN`. Set
`MESHORY_DATA_DIR` to a private writable directory and start Uvicorn with the
same loopback address. Use one process per data directory. Stop with Ctrl+C.
The worker records interrupted jobs for explicit resume after a restart.

For updates, stop the service, back up the data directory, check out the desired
revision and run `uv sync --locked` before testing and restarting. To uninstall,
stop the service and remove the virtual environment. Retain or securely remove
the data directory according to your retention policy. This service has no
automatic deployment or system service registration.

## API

Every endpoint requires `Authorization: Bearer <token>`. Use a randomly generated
token of at least 32 characters. The service never accepts filesystem paths or
shell commands from callers. It stores content-addressed artifacts and job
provenance under the configured data directory.

| Method and path | Behavior |
|---|---|
| `GET /v1/health` | Worker readiness, CPU device, supported operations and size limit |
| `PUT /v1/artifacts/{sha256}` | Upload raw bytes, verifying the lowercase SHA-256 digest, up to 64 MiB |
| `GET /v1/artifacts/{sha256}` | Download bytes with the checksum in `X-Content-SHA256` |
| `POST /v1/jobs` | Submit `operation`, `sha256`, optional positive `scale` and three-value `translation` |
| `GET /v1/jobs` | List jobs with `limit` and `offset` |
| `GET /v1/jobs/{id}` | Read state, progress, events, request and result |
| `POST /v1/jobs/{id}/cancel` | Cancel queued or running work |
| `POST /v1/jobs/{id}/resume` | Requeue interrupted work from the beginning |
| `POST /v1/jobs/{id}/retry` | Create a linked new attempt for unsuccessful work |

`analyze_stl` reports bounds, triangle count and degeneracy. `transform_stl`
applies uniform scale and translation, recomputes normals and returns a new
artifact checksum. The original remains unchanged. Input must be a complete
binary STL with finite values. Only one CPU job runs at a time. Progress and
cancellation are checked between bounded blocks. Resume restarts processing.

The default loopback setup is intended for a trusted local machine. Remote use
requires a separately administered TLS reverse proxy, access controls and storage
quotas. Never expose plain HTTP or share the token in logs. GPU scheduling,
model weights, cloud providers, retention automation and remote deployment have
no implementation yet. Two T4 devices must be measured separately when a GPU
adapter is available.
