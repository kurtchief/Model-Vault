"""Opt-in, offline rembg provider in a separately provisioned Python environment."""

import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

from PIL import Image

from .image_tools import read_image
from .mesh import Cancelled

RUNNER = Path(__file__).with_name("rembg_runner.py")


class BackgroundRemover:
    def __init__(self, python, model, digest):
        self.python, self.model, self.digest = python, model, digest

    @classmethod
    def from_environment(cls):
        if os.environ.get("MESHORY_REMBG_ENABLED") != "1":
            return None
        python = Path(os.environ.get("MESHORY_REMBG_PYTHON", ""))
        model = Path(os.environ.get("MESHORY_REMBG_MODEL", ""))
        digest = os.environ.get("MESHORY_REMBG_MODEL_SHA256", "")
        if not python.is_absolute() or not python.is_file() or not model.is_absolute() or not model.is_file() or (
                len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest)):
            return None
        adapter = cls(python, model, digest)
        try:
            result = subprocess.run(adapter.command("--probe"), capture_output=True, timeout=120,
                                    env=adapter.environment(), check=True)
            return adapter if json.loads(result.stdout).get("engine") == "rembg-u2net" else None
        except (OSError, subprocess.SubprocessError, ValueError, TypeError, AttributeError):
            return None

    @staticmethod
    def environment():
        allowed = {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "HOME", "USERPROFILE", "LD_LIBRARY_PATH"}
        env = {key:value for key,value in os.environ.items() if key.upper() in allowed}
        env.update(OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2", PYTHONNOUSERSITE="1")
        return env

    def command(self, *args):
        return [str(self.python), "-I", str(RUNNER), "--model", str(self.model), "--sha256", self.digest, *args]

    def remove(self, source, destination, progress, cancelled):
        original = read_image(source)
        if cancelled():
            raise Cancelled()
        process = None
        try:
            process = subprocess.Popen(self.command("--input", str(source), "--output", str(destination)),
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=self.environment())
            deadline = time.monotonic() + 300
            progress(0.05)
            while process.poll() is None:
                if cancelled():
                    raise Cancelled()
                if time.monotonic() >= deadline:
                    raise ValueError("Background removal exceeded the five minute limit")
                time.sleep(0.2)
            if process.returncode != 0:
                raise ValueError("Background removal failed. Check the local engine and model")
            result = read_image(destination)
            with Image.open(destination) as image:
                if result.size != original.size or image.format != "PNG" or image.mode != "RGBA":
                    raise ValueError("Background removal returned an invalid image")
            if cancelled():
                raise Cancelled()
            progress(1)
            return {"format":"png","dimensions_px":list(result.size),"engine":"rembg-u2net",
                    "model_sha256":self.digest,"engine_version":"2.0.88"}
        finally:
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
