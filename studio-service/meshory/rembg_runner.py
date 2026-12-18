"""Run a locally provisioned U²-Net model with rembg in an isolated interpreter."""

import argparse
import hashlib
import importlib.metadata
import json
import sys
import warnings
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--input")
    parser.add_argument("--output")
    args = parser.parse_args()
    try:
        if importlib.metadata.version("rembg") != "2.0.88":
            return 2
        model = Path(args.model)
        if not model.is_file() or not 0 < model.stat().st_size <= 1024**3:
            return 2
        digest = hashlib.sha256()
        with model.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != args.sha256:
            return 2

        import onnxruntime as ort
        from rembg.sessions.u2net import U2netSession
        from PIL import Image, ImageChops

        if "CPUExecutionProvider" not in ort.get_available_providers():
            return 2
        if args.probe:
            print(json.dumps({"engine":"rembg-u2net"}))
            return 0
        if not args.input or not args.output:
            return 2
        Image.MAX_IMAGE_PIXELS = 4_194_304
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(args.input, formats=("PNG","JPEG")) as source:
                if source.width * source.height > Image.MAX_IMAGE_PIXELS:
                    return 2
                image = source.convert("RGBA")

        # Supply the verified local model directly. The upstream downloader is
        # never invoked by this session.
        class LocalSession(U2netSession):
            @classmethod
            def download_models(cls, *args, **kwargs):
                return str(model)

        options = ort.SessionOptions()
        options.inter_op_num_threads = 2
        options.intra_op_num_threads = 2
        session = LocalSession("u2net", options, providers=["CPUExecutionProvider"])
        mask = session.predict(image.convert("RGB"))[0].convert("L")
        if mask.size != image.size:
            return 3
        image.putalpha(ImageChops.multiply(image.getchannel("A"), mask))
        image.info.clear()
        with open(args.output, "xb") as output:
            image.save(output, format="PNG")
        return 0
    except Exception:
        return 3


if __name__ == "__main__":
    sys.exit(main())
