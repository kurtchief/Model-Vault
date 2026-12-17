from fastapi.testclient import TestClient

from meshory.api import create_app
from meshory.background_removal import BackgroundRemover
from meshory.comfy_image import ComfyImageProvider
from meshory.generation import TripoAdapter, _normalize_probe_devices
from test_service import TOKEN


AUTH = {"Authorization": "Bearer " + TOKEN}


def test_probe_device_normalization_keeps_cpu_and_distinct_safe_gpus():
    devices = _normalize_probe_devices([
        {"id": "cuda:0", "kind": "cuda", "name": "Tesla T4\nunsafe/path", "compute_capability": "7.5",
         "memory_bytes": 16 * 1024**3, "serial": "private-value"},
        {"id": "cuda:0", "kind": "cuda", "name": "duplicate"},
        {"id": "cuda:1", "kind": "cuda", "name": "Tesla T4", "compute_capability": "bad", "memory_bytes": True},
        {"id": "cuda:2", "kind": "cuda", "name": "ignored"},
        {"id": "cpu", "kind": "cuda", "name": "not-a-cpu"},
    ])

    assert devices == [
        {"id": "cpu", "kind": "cpu"},
        {"id": "cuda:0", "kind": "cuda", "name": "Tesla T4 unsafe path", "compute_capability": "7.5",
         "memory_bytes": 16 * 1024**3},
        {"id": "cuda:1", "kind": "cuda", "name": "Tesla T4"},
    ]


def test_model_registry_reports_disabled_providers_without_paths(tmp_path, monkeypatch):
    for flag in ("MESHORY_TRIPOSR_ENABLED", "MESHORY_COMFYUI_ENABLED", "MESHORY_REMBG_ENABLED"):
        monkeypatch.delenv(flag, raising=False)

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert client.get("/v1/models").status_code == 401
        response = client.get("/v1/models", headers=AUTH)

    assert response.status_code == 200
    inventory = response.json()
    assert inventory["schema_version"] == 1
    assert {provider["status"] for provider in inventory["providers"]} == {"disabled"}
    assert inventory["models"] == []
    assert str(tmp_path) not in response.text
    assert TOKEN not in response.text


def test_model_registry_lists_only_verified_synthetic_provider_capabilities(tmp_path, monkeypatch):
    monkeypatch.setenv("MESHORY_CPU_WORKERS", "2")
    class FakeMesh:
        devices = [
            {"id": "cpu", "kind": "cpu"},
            {"id": "cuda:0", "kind": "cuda", "name": "NVIDIA Tesla T4", "compute_capability": "7.5",
             "memory_bytes": 16 * 1024**3},
            {"id": "cuda:1", "kind": "cuda", "name": "NVIDIA Tesla T4", "compute_capability": "7.5",
             "memory_bytes": 16 * 1024**3},
        ]
        torch_version = "2.5.1"
        cuda_version = "12.4"

    class FakeText:
        checkpoint = "local-checkpoint.safetensors"
        checkpoint_names = (checkpoint, "unsafe-checkpoint")

    class FakeRemoval:
        digest = "a" * 64

    monkeypatch.setattr(TripoAdapter, "from_environment", lambda: FakeMesh())
    monkeypatch.setattr(ComfyImageProvider, "from_environment", lambda: FakeText())
    monkeypatch.setattr(BackgroundRemover, "from_environment", lambda: FakeRemoval())
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        inventory = client.get("/v1/models", headers=AUTH).json()
        health = client.get("/v1/health", headers=AUTH).json()

    providers = {provider["id"]: provider for provider in inventory["providers"]}
    assert {provider["status"] for provider in providers.values()} == {"available"}
    assert providers["triposr"]["torch_version"] == "2.5.1"
    assert providers["triposr"]["cuda_runtime_version"] == "12.4"
    assert providers["triposr"]["devices"] == [
        {"id": "cpu", "kind": "cpu"},
        {"id": "cuda:0", "kind": "cuda", "name": "NVIDIA Tesla T4", "compute_capability": "7.5",
         "memory_bytes": 16 * 1024**3},
        {"id": "cuda:1", "kind": "cuda", "name": "NVIDIA Tesla T4", "compute_capability": "7.5",
         "memory_bytes": 16 * 1024**3},
    ]
    model_names = {model["name"] for model in inventory["models"]}
    assert "local-checkpoint.safetensors" in model_names
    assert "unsafe-checkpoint" not in str(inventory)
    assert all(model["license_status"] == "unverified" for model in inventory["models"])
    assert next(model for model in inventory["models"] if model["provider_id"] == "comfyui")["selected"]
    assert {device["id"]: device["concurrency"] for device in health["devices"]} == {
        "cpu": 2, "cuda:0": 1, "cuda:1": 1,
    }
    assert health["worker_capacity"]["cuda:0"] == {"limit": 1, "running": 0}
    assert health["worker_capacity"]["cuda:1"] == {"limit": 1, "running": 0}


def test_model_registry_sanitizes_device_details_and_cuda_runtime(tmp_path, monkeypatch):
    class FakeMesh:
        devices = [
            {"id": "cuda:0", "kind": "cuda", "name": "NVIDIA T4\nsecret/path", "compute_capability": "7.5",
             "memory_bytes": 16 * 1024**3},
            {"id": "cuda:1", "kind": "cuda", "name": "NVIDIA T4", "compute_capability": "7.5;bad",
             "memory_bytes": True},
        ]
        torch_version = "2.5.1"
        cuda_version = "12.4;unexpected"

    monkeypatch.setattr(TripoAdapter, "from_environment", lambda: FakeMesh())
    monkeypatch.setattr(ComfyImageProvider, "from_environment", lambda: None)
    monkeypatch.setattr(BackgroundRemover, "from_environment", lambda: None)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        response = client.get("/v1/models", headers=AUTH)

    inventory = response.json()
    triposr = next(provider for provider in inventory["providers"] if provider["id"] == "triposr")
    assert triposr["cuda_runtime_version"] is None
    assert triposr["devices"] == [
        {"id": "cuda:0", "kind": "cuda", "name": "NVIDIA T4 secret path", "compute_capability": "7.5",
         "memory_bytes": 16 * 1024**3},
        {"id": "cuda:1", "kind": "cuda", "name": "NVIDIA T4"},
    ]
    assert "secret/path" not in response.text


def test_model_registry_distinguishes_configured_but_unavailable_providers(tmp_path, monkeypatch):
    for flag in ("MESHORY_TRIPOSR_ENABLED", "MESHORY_COMFYUI_ENABLED", "MESHORY_REMBG_ENABLED"):
        monkeypatch.setenv(flag, "1")
    monkeypatch.setattr(TripoAdapter, "from_environment", lambda: None)
    monkeypatch.setattr(ComfyImageProvider, "from_environment", lambda: None)
    monkeypatch.setattr(BackgroundRemover, "from_environment", lambda: None)

    with TestClient(create_app(tmp_path, TOKEN)) as client:
        inventory = client.get("/v1/models", headers=AUTH).json()

    assert {provider["status"] for provider in inventory["providers"]} == {"unavailable"}
    assert all(not provider["capabilities"] for provider in inventory["providers"])
    assert inventory["models"] == []


def test_model_registry_filters_pathlike_selected_and_discovered_checkpoint_names(tmp_path, monkeypatch):
    private_value = "/private/sample/checkpoint.safetensors"

    class FakeText:
        checkpoint = private_value
        checkpoint_names = ("safe-model.safetensors", private_value)

    monkeypatch.setattr(TripoAdapter, "from_environment", lambda: None)
    monkeypatch.setattr(ComfyImageProvider, "from_environment", lambda: FakeText())
    monkeypatch.setattr(BackgroundRemover, "from_environment", lambda: None)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        response = client.get("/v1/models", headers=AUTH)

    assert response.status_code == 200
    inventory = response.json()
    comfyui = next(provider for provider in inventory["providers"] if provider["id"] == "comfyui")
    assert comfyui["checkpoint_count"] == 1
    assert comfyui["selected_checkpoint"] is None
    assert [model["name"] for model in inventory["models"]] == ["safe-model.safetensors"]
    assert private_value not in response.text
