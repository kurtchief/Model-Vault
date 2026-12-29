import io
import json
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from meshory.api import create_app
from meshory.comfy_image import ComfyImageProvider
from meshory.mesh import Cancelled
from meshory.generation import TripoAdapter
from test_service import AUTH, TOKEN, upload, wait_for


@pytest.fixture
def comfy_server():
    state = {"graphs": [], "bad_path": False, "deleted": []}
    output = io.BytesIO()
    Image.new("RGB", (512, 512), "blue").save(output, format="PNG")
    uploads = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def reply(self, data):
            body = data if isinstance(data, bytes) else json.dumps(data).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            raw = self.rfile.read(int(self.headers["Content-Length"]))
            if self.path == "/upload/image":
                import re
                filename = re.search(rb'filename="([^"]+)"', raw).group(1).decode()
                uploads.append(filename)
                self.reply({"name": filename, "subfolder": "", "type": "input"})
                return
            data = json.loads(raw)
            if self.path == "/prompt":
                state["graphs"].append(data["prompt"])
                state["id"] = str(uuid.uuid4())
                self.reply({"prompt_id": state["id"]})
            elif self.path == "/queue":
                state["deleted"].extend(data["delete"])
                self.reply({})
            else:
                self.send_error(404)

        def do_GET(self):
            if self.path == "/object_info/CheckpointLoaderSimple":
                self.reply({"CheckpointLoaderSimple": {"input": {"required": {"ckpt_name": [["test.safetensors"]]}}}})
            elif self.path == "/history/" + state["id"]:
                prefix = state["graphs"][-1]["7"]["inputs"]["filename_prefix"]
                filename = "../bad.png" if state["bad_path"] else prefix + "_00001_.png"
                self.reply({state["id"]: {"status": {"completed": True}, "outputs": {
                    "7": {"images": [{"filename": filename, "subfolder": "", "type": "output"}]}}}})
            elif self.path.startswith("/view?"):
                self.reply(output.getvalue())
            else:
                self.send_error(404)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        state["uploads"] = uploads
        yield ComfyImageProvider("test.safetensors", f"http://127.0.0.1:{server.server_port}"), state
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_text_image_protocol_and_validation(tmp_path, monkeypatch, comfy_server):
    provider, state = comfy_server
    provider.checkpoint_names = ("test.safetensors", "alternate.safetensors")
    monkeypatch.setattr(ComfyImageProvider, "from_environment", lambda: provider)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        health = client.get("/v1/health", headers=AUTH).json()
        assert health["text_image_available"]
        assert health["text_image_checkpoints"] == ["test.safetensors", "alternate.safetensors"]
        assert client.post("/v1/generation/text-image", json={"prompt": "test"}).status_code == 401
        for invalid in ({"prompt": ""}, {"prompt": "test", "width": 513}, {"prompt": "test", "steps": 41},
                        {"prompt": "bad\x00text"}, {"prompt": "test", "graph": {}},
                        {"prompt": "test", "checkpoint": "../model.safetensors"}):
            assert client.post("/v1/generation/text-image", headers=AUTH, json=invalid).status_code == 422
        response = client.post("/v1/generation/text-image", headers=AUTH,
                               json={"prompt": "blue cube", "seed": 12,"checkpoint":"alternate.safetensors"})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed"
        assert job["request"]["recipe"]["checkpoint"] == "alternate.safetensors"
        graph = state["graphs"][-1]
        assert graph["1"]["inputs"]["ckpt_name"] == "alternate.safetensors"
        assert [node["class_type"] for node in graph.values()] == [
            "CheckpointLoaderSimple", "CLIPTextEncode", "CLIPTextEncode", "EmptyLatentImage", "KSampler", "VAEDecode", "SaveImage"]
        assert graph["5"]["inputs"]["seed"] == 12
        png = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
        assert png.startswith(b"\x89PNG\r\n\x1a\n")
        state["bad_path"] = True
        failed = client.post("/v1/generation/text-image", headers=AUTH, json={"prompt": "test"}).json()
        assert "output path" in wait_for(client, failed["id"])["error"]
        assert state["deleted"] == [state["id"]]


def test_text_image_unavailable_and_cancelled(tmp_path, monkeypatch, comfy_server):
    provider, state = comfy_server
    monkeypatch.setattr(ComfyImageProvider, "from_environment", lambda: None)
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert client.post("/v1/generation/text-image", headers=AUTH, json={"prompt": "test"}).status_code == 503
        assert client.post("/v1/images/inpaint", headers=AUTH, json={"sha256":"0"*64,
            "mask_sha256":"1"*64,"settings":{"prompt":"test"}}).status_code == 503
        assert client.post("/v1/images/transform", headers=AUTH, json={"sha256":"0"*64,
            "settings":{"prompt":"test"}}).status_code == 503
    with pytest.raises(Cancelled):
        provider.generate({"prompt":"x","negative":"","width":512,"height":512,"seed":0,"steps":1},
                          tmp_path / "unused", lambda _: None, lambda: True)
    assert not state["graphs"]


def test_text_mesh_chains_local_providers_and_preserves_intermediate(tmp_path, monkeypatch, comfy_server):
    import hashlib

    provider, _state = comfy_server

    class FakeMesh:
        devices = [{"id": "cpu", "kind": "cpu"}]

        def generate(self, root, request, progress, cancelled, publish=None):
            image = (root / request["sha256"]).read_bytes()
            assert image.startswith(b"\x89PNG")
            assert hashlib.sha256(image).hexdigest() == request["sha256"]
            data = b"glTF synthetic protocol fixture"
            digest = hashlib.sha256(data).hexdigest()
            temporary = root / "synthetic-output.partial"
            temporary.write_bytes(data)
            if publish:
                publish(temporary, digest)
            else:
                temporary.replace(root / digest)
            progress(1)
            return {"sha256": digest, "format": "glb", "engine": "triposr"}

    monkeypatch.setattr(ComfyImageProvider, "from_environment", lambda: provider)
    monkeypatch.setattr(TripoAdapter, "from_environment", lambda: FakeMesh())
    with TestClient(create_app(tmp_path, TOKEN)) as client:
        assert client.post("/v1/generation/text-mesh", headers=AUTH,
                           json={"image": {"prompt": "cube"}, "device": "cuda:0"}).status_code == 422
        response = client.post("/v1/generation/text-mesh", headers=AUTH, json={"image": {"prompt": "cube"}})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed"
        assert job["request"]["recipe"]["checkpoint"] == "test.safetensors"
        assert job["result"]["format"] == "glb"
        image = client.get("/v1/artifacts/" + job["result"]["intermediate_image_sha256"], headers=AUTH).content
        assert image.startswith(b"\x89PNG")


def test_masked_inpaint_preserves_unmasked_pixels_and_checks_inputs(tmp_path, monkeypatch, comfy_server):
    provider, state = comfy_server
    monkeypatch.setattr(ComfyImageProvider, "from_environment", lambda: provider)
    source_file, mask_file = tmp_path / "source.png", tmp_path / "mask.png"
    Image.new("RGB", (512, 512), "red").save(source_file)
    mask = Image.new("L", (512, 512), 0)
    for x in range(256):
        for y in range(512):
            mask.putpixel((x, y), 255)
    mask.save(mask_file)
    with TestClient(create_app(tmp_path / "service", TOKEN)) as client:
        source_hash = upload(client, source_file.read_bytes())
        mask_hash = upload(client, mask_file.read_bytes())
        response = client.post("/v1/images/inpaint", headers=AUTH, json={"sha256": source_hash,
            "mask_sha256": mask_hash, "settings": {"prompt": "blue sky"}})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed"
        assert len(state["uploads"]) == 2
        graph = state["graphs"][-1]
        assert graph["10"]["class_type"] == "VAEEncodeForInpaint"
        assert graph["9"]["class_type"] == "ImageToMask"
        assert graph["5"]["inputs"]["latent_image"] == ["10", 0]
        result_bytes = client.get("/v1/artifacts/" + job["result"]["sha256"], headers=AUTH).content
        with Image.open(io.BytesIO(result_bytes)) as result:
            assert result.getpixel((20, 20))[:3] == (0, 0, 255)
            assert result.getpixel((500, 500))[:3] == (255, 0, 0)
        mismatch = Image.new("L", (256, 256), 255)
        mismatch.save(mask_file)
        with pytest.raises(ValueError, match="matching images"):
            provider.inpaint(source_file, mask_file, {"prompt": "test", "negative": "", "seed": 0, "steps": 4},
                             tmp_path / "mismatch.png", lambda _: None, lambda: False)
        corrupt = tmp_path / "corrupt.png"
        corrupt.write_bytes(b"not an image")
        with pytest.raises(ValueError):
            provider.inpaint(source_file, corrupt, {"prompt": "test", "negative": "", "seed": 0, "steps": 4},
                             tmp_path / "corrupt-output.png", lambda _: None, lambda: False)


def test_image_to_image_transform_records_strength_and_keeps_source(tmp_path, monkeypatch, comfy_server):
    provider, state = comfy_server
    monkeypatch.setattr(ComfyImageProvider, "from_environment", lambda: provider)
    source = io.BytesIO()
    Image.new("RGB", (512, 512), "red").save(source, format="PNG")
    original = source.getvalue()
    with TestClient(create_app(tmp_path / "service", TOKEN)) as client:
        digest = upload(client, original)
        for strength in (0, 0.96):
            assert client.post("/v1/images/transform", headers=AUTH,
                json={"sha256": digest,"strength":strength,"settings":{"prompt":"painted"}}).status_code == 422
        response = client.post("/v1/images/transform", headers=AUTH,
            json={"sha256":digest,"strength":0.35,"settings":{"prompt":"painted","seed":12}})
        assert response.status_code == 201
        job = wait_for(client, response.json()["id"])
        assert job["status"] == "completed"
        graph = state["graphs"][-1]
        assert graph["4"]["class_type"] == "LoadImage"
        assert graph["8"]["class_type"] == "VAEEncode"
        assert graph["5"]["inputs"]["latent_image"] == ["8",0]
        assert graph["5"]["inputs"]["denoise"] == 0.35
        assert client.get("/v1/artifacts/"+digest, headers=AUTH).content == original
