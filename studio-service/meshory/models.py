"""Read-only inventory of locally configured Studio providers and models."""

import os
import re

_CHECKPOINT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,120}\.safetensors\Z")


def _availability(flag, instance):
    if instance is not None:
        return "available"
    return "unavailable" if os.environ.get(flag) == "1" else "disabled"


def _device_summary(devices):
    summary = []
    for device in devices or []:
        identifier = device.get("id")
        kind = device.get("kind")
        if not isinstance(identifier, str) or not isinstance(kind, str):
            continue
        record = {"id": identifier, "kind": kind}
        memory = device.get("memory_bytes")
        if isinstance(memory, int) and not isinstance(memory, bool) and memory >= 0:
            record["memory_bytes"] = memory
        summary.append(record)
    return summary


def registry(generator=None, background_remover=None, text_provider=None):
    """Return capability states and discovered model names without local paths."""
    triposr_state = _availability("MESHORY_TRIPOSR_ENABLED", generator)
    comfy_state = _availability("MESHORY_COMFYUI_ENABLED", text_provider)
    rembg_state = _availability("MESHORY_REMBG_ENABLED", background_remover)
    providers = [
        {
            "id": "triposr",
            "kind": "image_to_3d",
            "status": triposr_state,
            "capabilities": ["image_to_3d"] if generator else [],
            "devices": _device_summary(generator.devices) if generator else [],
            "torch_version": getattr(generator, "torch_version", None) if generator else None,
        },
        {
            "id": "comfyui",
            "kind": "image_generation",
            "status": comfy_state,
            "capabilities": ["text_to_image", "image_inpaint", "image_transform"] if text_provider else [],
            "checkpoint_count": len(text_provider.checkpoint_names) if text_provider else 0,
            "selected_checkpoint": text_provider.checkpoint if text_provider else None,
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
        for name in text_provider.checkpoint_names:
            if not isinstance(name, str) or not _CHECKPOINT_NAME.fullmatch(name):
                continue
            models.append({
                "id": "comfyui:" + name,
                "provider_id": "comfyui",
                "name": name,
                "status": "available",
                "selected": name == text_provider.checkpoint,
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
