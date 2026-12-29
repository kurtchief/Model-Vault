"""Read-only inventory of locally configured Studio providers and models."""

import os
import re

_CHECKPOINT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,120}\.safetensors\Z")
_DEVICE_NAME = re.compile(r"[^A-Za-z0-9 ._()+-]")
_WHITESPACE = re.compile(r"\s+")
_COMPUTE_CAPABILITY = re.compile(r"[0-9]{1,2}\.[0-9]{1,2}\Z")
_CUDA_VERSION = re.compile(r"[0-9]{1,3}\.[0-9]{1,3}(?:\.[0-9]{1,3})?\Z")


def _availability(flag, instance):
    if instance is not None:
        return "available"
    return "unavailable" if os.environ.get(flag) == "1" else "disabled"


def _device_summary(devices):
    summary = []
    seen = set()
    for device in devices or []:
        if not isinstance(device, dict):
            continue
        identifier = device.get("id")
        kind = device.get("kind")
        if (identifier not in ("cpu", "cuda:0", "cuda:1") or identifier in seen
                or kind != ("cpu" if identifier == "cpu" else "cuda")):
            continue
        record = {"id": identifier, "kind": kind}
        memory = device.get("memory_bytes")
        if isinstance(memory, int) and not isinstance(memory, bool) and 0 < memory <= 2**63 - 1:
            record["memory_bytes"] = memory
        name = device.get("name")
        if isinstance(name, str):
            safe_name = _WHITESPACE.sub(" ", _DEVICE_NAME.sub(" ", name)).strip()[:96]
            if safe_name:
                record["name"] = safe_name
        capability = device.get("compute_capability")
        if isinstance(capability, str) and _COMPUTE_CAPABILITY.fullmatch(capability):
            record["compute_capability"] = capability
        summary.append(record)
        seen.add(identifier)
    return summary


def _checkpoint_name(value):
    if isinstance(value, str) and _CHECKPOINT_NAME.fullmatch(value):
        return value
    return None


def registry(generator=None, background_remover=None, text_provider=None):
    """Return capability states and discovered model names without local paths."""
    triposr_state = _availability("MESHORY_TRIPOSR_ENABLED", generator)
    comfy_state = _availability("MESHORY_COMFYUI_ENABLED", text_provider)
    rembg_state = _availability("MESHORY_REMBG_ENABLED", background_remover)
    checkpoint_names = []
    selected_checkpoint = None
    if text_provider:
        discovered = getattr(text_provider, "checkpoint_names", ())
        if isinstance(discovered, (list, tuple)):
            checkpoint_names = [name for name in map(_checkpoint_name, discovered) if name is not None]
        selected_checkpoint = _checkpoint_name(getattr(text_provider, "checkpoint", None))
        if selected_checkpoint not in checkpoint_names:
            selected_checkpoint = None
    providers = [
        {
            "id": "triposr",
            "kind": "image_to_3d",
            "status": triposr_state,
            "capabilities": ["image_to_3d"] if generator else [],
            "devices": _device_summary(generator.devices) if generator else [],
            "torch_version": getattr(generator, "torch_version", None) if generator else None,
            "cuda_runtime_version": (getattr(generator, "cuda_version", None)
                                     if generator and isinstance(getattr(generator, "cuda_version", None), str)
                                     and _CUDA_VERSION.fullmatch(generator.cuda_version) else None),
        },
        {
            "id": "comfyui",
            "kind": "image_generation",
            "status": comfy_state,
            "capabilities": ["text_to_image", "image_inpaint", "image_transform"] if text_provider else [],
            "checkpoint_count": len(checkpoint_names),
            "selected_checkpoint": selected_checkpoint,
        },
        {
            "id": "rembg",
            "kind": "background_removal",
            "status": rembg_state,
            "capabilities": ["background_removal"] if background_remover else [],
            "engine_version": "2.0.88" if background_remover else None,
        },
    ]
    models = []
    if generator:
        models.append({
            "id": "triposr-local",
            "provider_id": "triposr",
            "name": "TripoSR local weights",
            "status": "available",
            "runtime_version": getattr(generator, "torch_version", None),
            "license_status": "unverified",
        })
    if text_provider:
        for name in checkpoint_names:
            models.append({
                "id": "comfyui:" + name,
                "provider_id": "comfyui",
                "name": name,
                "status": "available",
                "selected": name == selected_checkpoint,
                "license_status": "unverified",
            })
    if background_remover:
        models.append({
            "id": "rembg-u2net",
            "provider_id": "rembg",
            "name": "U²-Net",
            "status": "available",
            "version": "2.0.88",
            "sha256": background_remover.digest,
            "license_status": "unverified",
        })
    return {"schema_version": 1, "providers": providers, "models": models}
