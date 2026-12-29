"""Optional external mesh-engine discovery and isolated process execution."""

from __future__ import annotations

import hashlib
import os
import re
import signal
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .mesh import Cancelled

MAX_ENGINE_INPUT_BYTES = 256 * 1024 * 1024
MAX_ENGINE_OUTPUT_BYTES = 256 * 1024 * 1024
MAX_ENGINE_TIMEOUT_SECONDS = 3600
_VERSION = re.compile(r"(?:Blender|AutoRemesher|Instant Meshes)[^\r\n]{0,80}", re.IGNORECASE)


class _EngineTemporaryDirectory:
    """Retry transient Windows handle release after an engine tree is stopped."""

    def __init__(self, parent: Path):
        self._temporary = tempfile.TemporaryDirectory(prefix="meshory-engine-", dir=parent)

    def __enter__(self):
        return self._temporary.name

    def __exit__(self, exc_type, exc_value, traceback):
        for attempt in range(20):
            try:
                self._temporary.cleanup()
                return False
            except PermissionError as error:
                if (os.name != "nt" or getattr(error, "winerror", None) != 32
                        or attempt == 19):
                    raise
                time.sleep(0.05)


@dataclass(frozen=True)
class MeshEngine:
    """A discovered optional executable and its declared capabilities."""

    id: str
    name: str
    executable: Path | None
    version: str | None
    capabilities: tuple[str, ...]

    @property
    def available(self) -> bool:
        return self.executable is not None

    def public_record(self) -> dict:
        return {"id": self.id, "name": self.name,
                "status": "available" if self.available else "disabled",
                "version": self.version, "capabilities": list(self.capabilities),
                "optional": True}


ENGINE_SPECS = (
    ("blender", "Blender", "MESHORY_BLENDER_PATH",
     ("blender", "blender.exe"),
     ("quad_remesh", "decimate", "smooth", "transform", "uv_unwrap", "geometry_cleanup"), ("--version",)),
    ("autoremesher", "AutoRemesher", "MESHORY_AUTOREMESHER_PATH",
     ("autoremesher", "autoremesher.exe"), ("quad_remesh", "retopology"), ("--help",)),
    ("instant_meshes", "Instant Meshes", "MESHORY_INSTANT_MESHES_PATH",
     ("Instant Meshes.exe", "InstantMeshes.exe", "instant-meshes"),
     ("quad_remesh", "retopology"), ("--help",)),
)


def _terminate_engine_process(process: subprocess.Popen) -> None:
    """Stop an optional engine and its descendants before removing its workspace."""
    if process.poll() is not None:
        return
    if os.name == "nt":
        system_root = os.environ.get("SYSTEMROOT") or os.environ.get("WINDIR")
        taskkill = Path(system_root) / "System32" / "taskkill.exe" if system_root else None
        if taskkill is not None and taskkill.is_file():
            try:
                subprocess.run([str(taskkill), "/PID", str(process.pid), "/T", "/F"],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=5, check=False,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except (OSError, subprocess.TimeoutExpired):
                pass
    else:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    try:
        process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            process.kill()
        else:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        process.wait()


def autoremesher_arguments(input_path: Path, output_path: Path, report_path: Path,
                           target_quads: int, edge_scaling: float = 1.0,
                           sharp_edge: float = 90.0, smooth_normal: float = 0.0,
                           adaptivity: float = 1.0, anisotropy: float = 1.0) -> list[str]:
    """Build AutoRemesher's documented headless CLI without invoking a shell."""
    if not 4 <= target_quads <= 1_000_000:
        raise ValueError("Target quad count is outside supported bounds")
    if not 0.05 <= edge_scaling <= 20:
        raise ValueError("Edge scaling is outside supported bounds")
    if not 0 <= sharp_edge <= 180:
        raise ValueError("Sharp-edge angle is outside supported bounds")
    if not 0 <= smooth_normal <= 1:
        raise ValueError("Normal smoothing is outside supported bounds")
    if not 0 <= adaptivity <= 1 or not 0 <= anisotropy <= 1:
        raise ValueError("Adaptivity and anisotropy must be between zero and one")
    paths = (input_path, output_path, report_path)
    if any("\0" in str(path) for path in paths) or len(set(map(str, paths))) != 3:
        raise ValueError("AutoRemesher paths must be distinct and valid")
    return ["--input", str(input_path), "--output", str(output_path),
            "--report", str(report_path), "--target-quads", str(target_quads),
            "--edge-scaling", str(edge_scaling), "--sharp-edge", str(sharp_edge),
            "--smooth-normal", str(smooth_normal), "--adaptivity", str(adaptivity),
            "--anisotropy", str(anisotropy)]


def run_autoremesher(engine: MeshEngine, input_path: Path, scratch_root: Path,
                     target_quads: int, timeout_seconds: int,
                     progress: Callable[[float], None], cancelled: Callable[[], bool],
                     validate_output: Callable[[Path], dict],
                     publish_output: Callable[[Path, str, dict], dict]) -> dict:
    """Execute the documented AutoRemesher OBJ CLI through the shared boundary."""
    def build(source, output):
        return autoremesher_arguments(source, output, output.with_suffix(".report.txt"),
                                      target_quads)

    return run_mesh_engine(engine, input_path, scratch_root, "remeshed.obj", build,
                           timeout_seconds, 64 * 1024 * 1024, progress, cancelled,
                           validate_output, publish_output)


def instant_meshes_arguments(input_path: Path, output_path: Path, target_faces: int,
                             crease_degrees: float = 90.0, smooth_iterations: int = 2) -> list[str]:
    """Build Instant Meshes' documented deterministic batch command."""
    if not 4 <= target_faces <= 25_000:
        raise ValueError("Target face count is outside supported bounds")
    if not 0 <= crease_degrees <= 180:
        raise ValueError("Crease angle is outside supported bounds")
    if not isinstance(smooth_iterations, int) or isinstance(smooth_iterations, bool) or not 0 <= smooth_iterations <= 10:
        raise ValueError("Smoothing iterations are outside supported bounds")
    if "\0" in str(input_path) or "\0" in str(output_path) or input_path == output_path:
        raise ValueError("Instant Meshes paths must be distinct and valid")
    return ["--output", str(output_path), "--faces", str(target_faces),
            "--deterministic", "--crease", str(crease_degrees),
            "--smooth", str(smooth_iterations), str(input_path)]


def run_instant_meshes(engine: MeshEngine, input_path: Path, scratch_root: Path,
                       target_faces: int, timeout_seconds: int,
                       progress: Callable[[float], None], cancelled: Callable[[], bool],
                       validate_output: Callable[[Path], dict],
                       publish_output: Callable[[Path, str, dict], dict],
                       crease_degrees: float = 90.0, smooth_iterations: int = 2) -> dict:
    """Run Instant Meshes deterministic OBJ batch mode through shared isolation."""
    def build(source, output):
        return instant_meshes_arguments(source, output, target_faces,
                                        crease_degrees, smooth_iterations)

    return run_mesh_engine(engine, input_path, scratch_root, "remeshed.obj", build,
                           timeout_seconds, 64 * 1024 * 1024, progress, cancelled,
                           validate_output, publish_output)


def _version(executable: Path, arguments: tuple[str, ...]) -> str | None:
    try:
        result = subprocess.run([str(executable), *arguments], cwd=executable.parent,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=5, check=False,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return None
    output = result.stdout[:8192].decode("utf-8", "replace")
    match = _VERSION.search(output)
    return " ".join(match.group(0).split())[:96] if match else None


def _windows_blender_candidates(environ: dict[str, str]) -> list[Path]:
    """Build standard Blender paths from Windows environment roots, never a user path."""
    candidates = []
    for base in (environ.get("PROGRAMFILES"), environ.get("PROGRAMFILES(X86)"),
                 environ.get("LOCALAPPDATA")):
        if not base:
            continue
        root = Path(base) / ("Programs" if base == environ.get("LOCALAPPDATA") else "")
        root = root / "Blender Foundation"
        try:
            candidates.extend(sorted(root.glob("Blender*/blender.exe"), reverse=True))
            direct = root / "blender.exe"
            if direct.is_file():
                candidates.append(direct)
        except OSError:
            continue
    return candidates


def discover_mesh_engines(configured_paths: dict[str, str] | None = None,
                          environ: dict[str, str] | None = None,
                          which: Callable[[str], str | None] = shutil.which,
                          version_probe: Callable[[Path, tuple[str, ...]], str | None] = _version
                          ) -> list[MeshEngine]:
    """Discover optional tools from explicit settings or PATH, without scanning user data."""
    configured_paths = configured_paths or {}
    environ = os.environ if environ is None else environ
    result = []
    for engine_id, name, variable, executable_names, capabilities, version_args in ENGINE_SPECS:
        requested = configured_paths.get(engine_id) or environ.get(variable)
        discovered = Path(os.path.expandvars(requested)).expanduser() if requested else None
        if discovered is None:
            found = None
            for candidate in executable_names:
                found = which(candidate)
                if found:
                    break
            discovered = Path(found) if found else None
        if discovered is None and engine_id == "blender" and os.name == "nt":
            discovered = next((candidate for candidate in _windows_blender_candidates(environ)
                               if candidate.is_file()), None)
        if discovered is not None:
            try:
                resolved = discovered.resolve(strict=True)
                if not resolved.is_file():
                    resolved = None
            except (OSError, RuntimeError):
                resolved = None
        else:
            resolved = None
        result.append(MeshEngine(engine_id, name, resolved,
                                 version_probe(resolved, version_args) if resolved else None,
                                 capabilities))
    return result


def run_mesh_engine(engine: MeshEngine, input_path: Path, scratch_root: Path,
                    output_name: str, build_arguments: Callable[[Path, Path], list[str]],
                    timeout_seconds: int, max_output_bytes: int,
                    progress: Callable[[float], None], cancelled: Callable[[], bool],
                    validate_output: Callable[[Path], dict],
                    publish_output: Callable[[Path, str, dict], dict]) -> dict:
    """Run an optional engine in a private temporary directory and publish only validated output.

    Engine-specific command construction and geometry validation are injected by an
    adapter. The source is copied before execution, argument arrays are passed without
    a shell, and the temporary tree is removed on failure, timeout, or cancellation.
    """
    if not engine.available:
        raise ValueError("Optional mesh engine is not configured")
    if (not 1 <= timeout_seconds <= MAX_ENGINE_TIMEOUT_SECONDS or
            not 1 <= max_output_bytes <= MAX_ENGINE_OUTPUT_BYTES):
        raise ValueError("Optional mesh engine limits exceed supported bounds")
    input_path = input_path.resolve(strict=True)
    if not input_path.is_file() or input_path.stat().st_size > MAX_ENGINE_INPUT_BYTES:
        raise ValueError("Optional mesh engine input is not a bounded file")
    if (not output_name or Path(output_name).name != output_name or
            output_name in (".", "..") or "\0" in output_name):
        raise ValueError("Optional mesh engine output name is invalid")

    scratch_root.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with _EngineTemporaryDirectory(scratch_root) as temporary:
        work = Path(temporary)
        isolated_input = work / ("input" + input_path.suffix.lower())
        output_path = work / output_name
        shutil.copyfile(input_path, isolated_input)
        if cancelled():
            raise Cancelled()
        arguments = build_arguments(isolated_input, output_path)
        if not isinstance(arguments, list) or any(
                not isinstance(value, str) or "\0" in value for value in arguments):
            raise ValueError("Optional mesh engine arguments must be a safe string list")
        command = [str(engine.executable), *arguments]
        progress(0.05)
        environment = {key: os.environ[key] for key in
                       ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP") if key in os.environ}
        environment.update({"HOME": str(work / "home"), "USERPROFILE": str(work / "home"),
                            "APPDATA": str(work / "appdata"),
                            "LOCALAPPDATA": str(work / "localappdata"),
                            "XDG_CONFIG_HOME": str(work / "home" / ".config")})
        for key in ("HOME", "APPDATA", "LOCALAPPDATA", "XDG_CONFIG_HOME"):
            Path(environment[key]).mkdir(parents=True, exist_ok=True)
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | \
            getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            process = subprocess.Popen(command, cwd=work, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       env=environment, shell=False,
                                       creationflags=creationflags,
                                       start_new_session=(os.name != "nt"))
        except OSError:
            raise ValueError("Optional mesh engine could not be started") from None
        progress(0.1)
        while process.poll() is None:
            if cancelled():
                _terminate_engine_process(process)
                raise Cancelled()
            if time.monotonic() - started > timeout_seconds:
                _terminate_engine_process(process)
                raise ValueError("Optional mesh engine exceeded its time limit")
            time.sleep(0.05)
        if process.returncode != 0:
            raise ValueError("Optional mesh engine failed")
        if not output_path.is_file() or output_path.stat().st_size > max_output_bytes:
            raise ValueError("Optional mesh engine output is missing or exceeds its size limit")
        progress(0.9)
        validation = validate_output(output_path)
        if not isinstance(validation, dict) or validation.get("valid") is not True:
            detail = validation.get("error") if isinstance(validation, dict) else None
            if isinstance(detail, str) and 0 < len(detail) <= 160:
                raise ValueError(detail)
            raise ValueError("Optional mesh engine output failed geometry validation")
        digest = hashlib.sha256()
        with output_path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
                if cancelled():
                    raise Cancelled()
        metadata = {"engine_id": engine.id, "engine_version": engine.version,
                    "capability": validation.get("capability"),
                    "output_bytes": output_path.stat().st_size,
                    "duration_seconds": round(time.monotonic() - started, 3),
                    "validation": validation}
        published = publish_output(output_path, digest.hexdigest(), metadata)
        progress(1.0)
        return {"sha256": digest.hexdigest(), **metadata, **published}
