"""Opt-in TripoSR subprocess adapter. No model downloads are performed."""

import hashlib
import json
import os
import re
import struct
import subprocess
import time
import uuid
from pathlib import Path

from .mesh import MAX_BYTES, Cancelled

RUNNER = Path(__file__).with_name("triposr_runner.py")
DEVICE_IDS = ("cpu", "cuda:0", "cuda:1")
_CUDA_VERSION = re.compile(r"[0-9]{1,3}\.[0-9]{1,3}(?:\.[0-9]{1,3})?\Z")
_DEVICE_NAME = re.compile(r"[^A-Za-z0-9 ._()+-]")
_WHITESPACE = re.compile(r"\s+")
_COMPUTE_CAPABILITY = re.compile(r"[0-9]{1,2}\.[0-9]{1,2}\Z")


def _normalize_probe_devices(values):
    devices = [{"id": "cpu", "kind": "cpu"}]
    seen = {"cpu"}
    if not isinstance(values, list):
        return devices
    for value in values:
        if not isinstance(value, dict):
            continue
        identifier = value.get("id")
        if identifier not in DEVICE_IDS[1:] or identifier in seen or value.get("kind") != "cuda":
            continue
        device = {"id": identifier, "kind": "cuda"}
        name = value.get("name")
        if isinstance(name, str):
            safe_name = _WHITESPACE.sub(" ", _DEVICE_NAME.sub(" ", name)).strip()[:96]
            if safe_name:
                device["name"] = safe_name
        capability = value.get("compute_capability")
        if isinstance(capability, str) and _COMPUTE_CAPABILITY.fullmatch(capability):
            device["compute_capability"] = capability
        memory = value.get("memory_bytes")
        if isinstance(memory, int) and not isinstance(memory, bool) and 0 < memory <= 2**63 - 1:
            device["memory_bytes"] = memory
        devices.append(device)
        seen.add(identifier)
    return devices


class TripoAdapter:
    def __init__(self, python: Path, weights: Path, devices: list[dict], torch_version: str | None = None,
                 cuda_version: str | None = None):
        self.python = python
        self.weights = weights
        self.devices = _normalize_probe_devices(devices)
        self.torch_version = torch_version
        self.cuda_version = cuda_version

    @classmethod
    def from_environment(cls):
        if os.environ.get("MESHORY_TRIPOSR_ENABLED") != "1":
            return None
        python = Path(os.environ.get("MESHORY_TRIPOSR_PYTHON", ""))
        weights = Path(os.environ.get("MESHORY_TRIPOSR_WEIGHTS", ""))
        if not python.is_absolute() or not python.is_file() or not weights.is_absolute() or not all(
                (weights / name).is_file() for name in ("config.yaml", "model.ckpt")):
            return None
        try:
            result = subprocess.run([str(python), "-I", str(RUNNER), "--probe"], capture_output=True,
                                    timeout=60, env=cls.environment(), check=True)
            probe = json.loads(result.stdout)
            if not isinstance(probe, dict):
                return None
            devices = _normalize_probe_devices(probe.get("devices"))
            torch_version = probe.get("torch_version")
            if not isinstance(torch_version, str) or not 1 <= len(torch_version) <= 64 or any(
                    character not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.+-_"
                    for character in torch_version):
                torch_version = None
            cuda_version = probe.get("cuda_runtime_version")
            if not isinstance(cuda_version, str) or not _CUDA_VERSION.fullmatch(cuda_version):
                cuda_version = None
            return cls(python, weights, devices, torch_version, cuda_version) if devices else None
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
            return None

    @staticmethod
    def environment():
        allowed = {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "HOME", "USERPROFILE",
                   "CUDA_PATH", "CUDA_HOME", "CUDA_VISIBLE_DEVICES", "LD_LIBRARY_PATH",
                   "HF_HOME", "HF_HUB_CACHE", "TRANSFORMERS_CACHE", "XDG_CACHE_HOME",
                   "OMP_NUM_THREADS", "MKL_NUM_THREADS"}
        env = {key: value for key, value in os.environ.items() if key.upper() in allowed}
        env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONNOUSERSITE="1")
        return env

    def generate(self, root: Path, request: dict, progress, cancelled, publish=None):
        device = request["device"]
        if device not in {d["id"] for d in self.devices}:
            raise ValueError("Requested generation device is unavailable")
        temporary = root / (uuid.uuid4().hex + ".glb.partial")
        command = [str(self.python), "-I", str(RUNNER), "--image", str(root / request["sha256"]),
                   "--weights", str(self.weights), "--output", str(temporary), "--device", device,
                   "--resolution", str(request["resolution"]), "--seed", str(request["seed"])]
        process = None
        try:
            process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       env=self.environment())
            deadline = time.monotonic() + 1800
            progress(0.05)
            while process.poll() is None:
                if cancelled():
                    raise Cancelled()
                if time.monotonic() >= deadline:
                    raise ValueError("Generation exceeded the 30 minute limit")
                try:
                    if temporary.stat().st_size > MAX_BYTES:
                        raise ValueError("Generated GLB exceeds the artifact size limit")
                except FileNotFoundError:
                    pass
                time.sleep(0.2)
            if process.returncode == 42:
                raise ValueError("Generation ran out of GPU memory. Retry on another device or CPU")
            if process.returncode != 0:
                raise ValueError("TripoSR generation failed. Check the engine installation and input image")
            size = temporary.stat().st_size
            if not 12 <= size <= MAX_BYTES:
                raise ValueError("Generated GLB exceeds the artifact size limit")
            digest = hashlib.sha256()
            with temporary.open("rb") as stream:
                header = stream.read(12)
                if header[:4] != b"glTF" or int.from_bytes(header[4:8], "little") != 2 or int.from_bytes(header[8:12], "little") != size:
                    raise ValueError("Engine did not produce a valid GLB header")
                digest.update(header)
                chunk_header = stream.read(8)
                json_size = int.from_bytes(chunk_header[:4], "little")
                if len(chunk_header) != 8 or chunk_header[4:] != b"JSON" or not 0 < json_size <= min(size - 20, 16 * 1024 * 1024):
                    raise ValueError("Engine did not produce a supported GLB JSON chunk")
                document = stream.read(json_size)
                try:
                    parsed = json.loads(document)
                    if parsed.get("asset", {}).get("version") != "2.0" or not any(
                            mesh.get("primitives") for mesh in parsed.get("meshes", [])):
                        raise ValueError()
                except (ValueError, AttributeError, TypeError):
                    raise ValueError("Engine did not produce a GLB mesh") from None
                digest.update(chunk_header)
                digest.update(document)
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    if cancelled():
                        raise Cancelled()
                    digest.update(chunk)
            checksum = digest.hexdigest()
            if publish:
                publish(temporary, checksum)
            else:
                os.replace(temporary, root / checksum)
            progress(1.0)
            return {"sha256": checksum, "format": "glb", "bytes": size, "engine": "triposr"}
        finally:
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            temporary.unlink(missing_ok=True)

    def generate_photo_bust(self, root: Path, request: dict, output: Path, progress, cancelled):
        """Generate a bounded, scaled binary STL for the X08 print workflow."""
        device = request["device"]
        if device not in {item["id"] for item in self.devices}:
            raise ValueError("Requested generation device is unavailable")
        command = [str(self.python), "-I", str(RUNNER), "--image", str(root / request["sha256"]),
                   "--weights", str(self.weights), "--output", str(output), "--device", device,
                   "--resolution", "128", "--seed", str(request["seed"]), "--photo-bust",
                   "--width-mm", str(request["width_mm"])]
        process = None
        try:
            process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       env=self.environment())
            deadline = time.monotonic() + 1800
            progress(0.05)
            while process.poll() is None:
                if cancelled():
                    raise Cancelled()
                if time.monotonic() >= deadline:
                    raise ValueError("Generation exceeded the 30 minute limit")
                try:
                    if output.stat().st_size > MAX_BYTES:
                        raise ValueError("Generated photo bust exceeds the artifact size limit")
                except FileNotFoundError:
                    pass
                time.sleep(0.2)
            if process.returncode == 42:
                raise ValueError("Generation ran out of GPU memory. Retry on another device or CPU")
            if process.returncode != 0:
                raise ValueError("TripoSR photo-bust generation failed. Check the engine and input image")
            size = output.stat().st_size
            if not 84 <= size <= MAX_BYTES:
                raise ValueError("Generated photo bust exceeds the artifact size limit")
            with output.open("rb") as stream:
                header = stream.read(84)
            triangles = struct.unpack_from("<I", header, 80)[0]
            if not 0 < triangles <= 50_000 or size != 84 + triangles * 50:
                raise ValueError("Engine did not produce a bounded binary STL")
            progress(0.2)
            return {"engine": "triposr", "format": "stl", "triangles": triangles}
        except BaseException:
            output.unlink(missing_ok=True)
            raise
        finally:
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
