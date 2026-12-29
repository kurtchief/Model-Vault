"""Executed by the separately provisioned, trusted TripoSR Python environment."""

import argparse
import json
import re
import struct
import sys
import warnings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--image")
    parser.add_argument("--weights")
    parser.add_argument("--output")
    parser.add_argument("--device", choices=("cpu", "cuda:0", "cuda:1"), default="cpu")
    parser.add_argument("--resolution", type=int, choices=(128, 256), default=128)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--photo-bust", action="store_true")
    parser.add_argument("--width-mm", type=float)
    args = parser.parse_args()

    import numpy as np
    import torch
    from PIL import Image
    from tsr.system import TSR

    if args.probe:
        devices = [{"id": "cpu", "kind": "cpu"}]
        cuda_version = torch.version.cuda
        version_pattern = r"[0-9]{1,3}\.[0-9]{1,3}(?:\.[0-9]{1,3})?"
        if not isinstance(cuda_version, str) or not re.fullmatch(version_pattern, cuda_version):
            cuda_version = None
        if torch.cuda.is_available():
            for i in range(min(torch.cuda.device_count(), 2)):
                try:
                    props = torch.cuda.get_device_properties(i)
                    name = re.sub(r"\s+", " ", re.sub(r"[^A-Za-z0-9 ._()+-]", " ", str(props.name))).strip()[:96]
                    capability = f"{props.major}.{props.minor}"
                    device = {"id": f"cuda:{i}", "kind": "cuda"}
                    if name:
                        device["name"] = name
                    if re.fullmatch(r"[0-9]{1,2}\.[0-9]{1,2}", capability):
                        device["compute_capability"] = capability
                    if isinstance(props.total_memory, int) and props.total_memory > 0:
                        device["memory_bytes"] = props.total_memory
                    devices.append(device)
                except (RuntimeError, ValueError, TypeError):
                    continue
        print(json.dumps({"devices": devices, "torch_version": torch.__version__,
                          "cuda_runtime_version": cuda_version}))
        return 0
    if not all((args.image, args.weights, args.output)):
        return 2
    try:
        Image.MAX_IMAGE_PIXELS = 16_777_216
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(args.image) as original:
                if original.format not in ("PNG", "JPEG") or original.width * original.height > Image.MAX_IMAGE_PIXELS:
                    return 2
                image = original.convert("RGBA")
        background = Image.new("RGBA", image.size, (128, 128, 128, 255))
        image = Image.alpha_composite(background, image).convert("RGB")
        image.thumbnail((1024, 1024))
        np.random.seed(args.seed)
        torch.manual_seed(args.seed)
        if args.device.startswith("cuda") and not torch.cuda.is_available():
            return 3
        model = TSR.from_pretrained(args.weights, config_name="config.yaml", weight_name="model.ckpt")
        model.renderer.set_chunk_size(8192)
        model.to(args.device)
        with torch.no_grad():
            codes = model([image], device=args.device)
            mesh = model.extract_mesh(codes, True, resolution=args.resolution)[0]
        if args.photo_bust:
            if args.resolution != 128 or not args.width_mm or not 30 <= args.width_mm <= 100:
                return 2
            if not mesh.is_watertight or not mesh.is_winding_consistent or not mesh.is_volume:
                return 5
            x_extent = float(mesh.bounds[1][0] - mesh.bounds[0][0])
            if not 0 < x_extent < float("inf"):
                return 5
            mesh.apply_scale(args.width_mm / x_extent)
            mesh.apply_translation((
                -(mesh.bounds[0][0] + mesh.bounds[1][0]) / 2,
                -(mesh.bounds[0][1] + mesh.bounds[1][1]) / 2,
                -mesh.bounds[0][2],
            ))
            data = mesh.export(file_type="stl")
            if not isinstance(data, bytes) or not 84 <= len(data) <= 64 * 1024 * 1024:
                return 4
            count = struct.unpack_from("<I", data, 80)[0]
            if not 0 < count <= 50_000 or len(data) != 84 + count * 50:
                return 4
        else:
            data = mesh.export(file_type="glb")
        if not isinstance(data, bytes) or not 12 <= len(data) <= 64 * 1024 * 1024 or data[:4] != b"glTF":
            if not args.photo_bust:
                return 4
        with open(args.output, "xb") as output:
            output.write(data)
        return 0
    except torch.cuda.OutOfMemoryError:
        return 42
    except Exception:
        return 3


if __name__ == "__main__":
    sys.exit(main())
