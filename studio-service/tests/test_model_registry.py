from fastapi.testclient import TestClient

from meshory.api import create_app
from meshory.background_removal import BackgroundRemover
from meshory.comfy_image import ComfyImageProvider
from meshory.generation import TripoAdapter
from test_service import TOKEN


AUTH = {"Authorization": "Bearer " + TOKEN}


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
    class FakeMesh:
        devices = [{"id": "cpu", "kind": "cpu"},
                   {"id": "cuda:0", "kind": "cuda", "memory_bytes": 16 * 1024**3}]
        torch_version = "2.5.1"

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

    providers = {provider["id"]: provider for provider in inventory["providers"]}
    assert {provider["status"] for provider in providers.values()} == {"available"}
    assert providers["triposr"]["torch_version"] == "2.5.1"
    assert providers["triposr"]["devices"] == [
        {"id": "cpu", "kind": "cpu"},
        {"id": "cuda:0", "kind": "cuda", "memory_bytes": 16 * 1024**3},
    ]
    model_names = {model["name"] for model in inventory["models"]}
    assert "local-checkpoint.safetensors" in model_names
    assert "unsafe-checkpoint" not in str(inventory)
    assert all(model["license_status"] == "unverified" for model in inventory["models"])
    assert next(model for model in inventory["models"] if model["provider_id"] == "comfyui")["selected"]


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
