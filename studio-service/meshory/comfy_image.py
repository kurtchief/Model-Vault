"""Opt-in local ComfyUI text-to-image adapter with a fixed built-in graph."""

import io
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from PIL import Image

from .mesh import Cancelled, MAX_BYTES
from .image_tools import read_image

BASE = "http://127.0.0.1:8188"
CHECKPOINT = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,120}\.safetensors\Z")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class ComfyImageProvider:
    def __init__(self, checkpoint, base=BASE):
        self.checkpoint = checkpoint
        self.checkpoint_names = (checkpoint,)
        self.base = base
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(self, path, payload=None, limit=1024*1024, raw=None, content_type=None):
        data = raw if raw is not None else json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(self.base+path, data=data,
                                     headers={"Content-Type":content_type or "application/json"} if data else {})
        try:
            with self.http.open(req, timeout=5) as response:
                body = response.read(limit+1)
        except (OSError, urllib.error.URLError):
            raise ValueError("Local ComfyUI is unavailable") from None
        if len(body) > limit:
            raise ValueError("ComfyUI response exceeds the size limit")
        return body

    @classmethod
    def from_environment(cls):
        if os.environ.get("MESHORY_COMFYUI_ENABLED") != "1":
            return None
        name = os.environ.get("MESHORY_COMFYUI_CHECKPOINT", "")
        if not CHECKPOINT.fullmatch(name):
            return None
        provider = cls(name)
        try:
            info = json.loads(provider.request("/object_info/CheckpointLoaderSimple"))
            names = info["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"][0]
            if not isinstance(names, list):
                return None
            provider.checkpoint_names = tuple(v for v in names[:128] if isinstance(v,str) and CHECKPOINT.fullmatch(v))
            return provider if name in provider.checkpoint_names else None
        except (ValueError, KeyError, IndexError, TypeError):
            return None

    def for_checkpoint(self, checkpoint):
        if checkpoint not in self.checkpoint_names:
            raise ValueError("Requested local checkpoint is unavailable")
        selected = object.__new__(ComfyImageProvider)
        selected.checkpoint = checkpoint
        selected.checkpoint_names = self.checkpoint_names
        selected.base = self.base
        selected.http = self.http
        return selected

    def graph(self, recipe, prefix):
        return {
            "1":{"class_type":"CheckpointLoaderSimple","inputs":{"ckpt_name":self.checkpoint}},
            "2":{"class_type":"CLIPTextEncode","inputs":{"clip":["1",1],"text":recipe["prompt"]}},
            "3":{"class_type":"CLIPTextEncode","inputs":{"clip":["1",1],"text":recipe["negative"]}},
            "4":{"class_type":"EmptyLatentImage","inputs":{"width":recipe["width"],"height":recipe["height"],"batch_size":1}},
            "5":{"class_type":"KSampler","inputs":{"model":["1",0],"positive":["2",0],"negative":["3",0],
                 "latent_image":["4",0],"seed":recipe["seed"],"steps":recipe["steps"],"cfg":7.0,
                 "sampler_name":"euler","scheduler":"normal","denoise":1.0}},
            "6":{"class_type":"VAEDecode","inputs":{"samples":["5",0],"vae":["1",2]}},
            "7":{"class_type":"SaveImage","inputs":{"images":["6",0],"filename_prefix":prefix}},
        }

    def generate(self, recipe, destination, progress, cancelled):
        prefix = "Meshory_" + uuid.uuid4().hex
        data = self.run_graph(self.graph(recipe, prefix), prefix, (recipe["width"], recipe["height"]), progress, cancelled)
        with destination.open("xb") as output:
            output.write(data)
        progress(1)
        return {"format":"png","dimensions_px":[recipe["width"],recipe["height"]],
                "engine":"comfyui","checkpoint":self.checkpoint}

    def run_graph(self, graph, prefix, size, progress, cancelled):
        if cancelled():
            raise Cancelled()
        reply = json.loads(self.request("/prompt", {"prompt":graph}))
        prompt_id = reply.get("prompt_id", "")
        if not isinstance(prompt_id,str) or not re.fullmatch(r"[0-9a-f-]{36}",prompt_id):
            raise ValueError("ComfyUI rejected the generation workflow")
        deadline = time.monotonic()+600
        try:
            while time.monotonic() < deadline:
                if cancelled():
                    raise Cancelled()
                history = json.loads(self.request("/history/"+prompt_id))
                entry = history.get(prompt_id)
                if entry:
                    status = entry.get("status", {})
                    if status.get("status_str") == "error":
                        raise ValueError("ComfyUI generation failed")
                    if status.get("completed"):
                        images = entry.get("outputs", {}).get("7", {}).get("images", [])
                        if len(images) != 1:
                            raise ValueError("ComfyUI returned an unexpected image count")
                        image = images[0]
                        filename = image.get("filename", "")
                        if (not isinstance(filename,str) or not filename.startswith(prefix) or
                            not re.fullmatch(r"[A-Za-z0-9_]+\.png",filename) or
                            image.get("subfolder") != "" or image.get("type") != "output"):
                            raise ValueError("ComfyUI returned an unsupported output path")
                        query = urllib.parse.urlencode({"filename":filename,"subfolder":"","type":"output"})
                        data = self.request("/view?"+query,limit=MAX_BYTES)
                        with Image.open(io.BytesIO(data), formats=("PNG",)) as result:
                            if result.size != size:
                                raise ValueError("ComfyUI returned an unexpected image size")
                            result.load()
                        return data
                progress(0.1)
                time.sleep(0.5)
            raise ValueError("ComfyUI generation exceeded the ten minute limit")
        except (Cancelled, ValueError):
            # Remove only this queued prompt. Running work can continue on the
            # shared server and its result is discarded.
            try:
                self.request("/queue", {"delete":[prompt_id]})
            except ValueError:
                pass
            raise

    def upload_png(self, image):
        encoded = io.BytesIO()
        image.save(encoded, format="PNG")
        name = "Meshory_" + uuid.uuid4().hex + ".png"
        boundary = "meshory" + uuid.uuid4().hex
        header = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{name}\"\r\n"
                  "Content-Type: image/png\r\n\r\n").encode()
        body = header + encoded.getvalue() + f"\r\n--{boundary}--\r\n".encode()
        reply = json.loads(self.request("/upload/image", raw=body, content_type="multipart/form-data; boundary="+boundary))
        if reply.get("name") != name or reply.get("subfolder", "") != "" or reply.get("type") != "input":
            raise ValueError("ComfyUI returned an unexpected input path")
        return name

    def inpaint(self, source, mask_path, recipe, destination, progress, cancelled):
        image = read_image(source)
        mask = read_image(mask_path).convert("L")
        if image.size != mask.size or any(v < 256 or v > 1024 or v % 8 for v in image.size):
            raise ValueError("Inpainting requires matching images, 256–1024 pixels per side in multiples of 8")
        if not mask.getbbox():
            raise ValueError("The mask must contain a white or gray area to edit")
        if cancelled():
            raise Cancelled()
        image_name = self.upload_png(image.convert("RGB"))
        mask_name = self.upload_png(mask.convert("RGB"))
        prefix = "Meshory_" + uuid.uuid4().hex
        graph = self.graph({**recipe, "width":image.width, "height":image.height}, prefix)
        graph.update({
            "4":{"class_type":"LoadImage","inputs":{"image":image_name}},
            "8":{"class_type":"LoadImage","inputs":{"image":mask_name}},
            "9":{"class_type":"ImageToMask","inputs":{"image":["8",0],"channel":"red"}},
            "10":{"class_type":"VAEEncodeForInpaint","inputs":{"pixels":["4",0],"vae":["1",2],
                 "mask":["9",0],"grow_mask_by":6}},
        })
        graph["5"]["inputs"]["latent_image"] = ["10",0]
        data = self.run_graph(graph, prefix, image.size, progress, cancelled)
        with Image.open(io.BytesIO(data), formats=("PNG",)) as generated:
            result = Image.composite(generated.convert("RGBA"), image, mask)
        if cancelled():
            raise Cancelled()
        with destination.open("xb") as output:
            result.save(output, format="PNG")
        progress(1)
        return {"format":"png","dimensions_px":list(image.size),"engine":"comfyui","checkpoint":self.checkpoint}

    def transform(self, source, recipe, destination, progress, cancelled):
        image = read_image(source)
        if any(v < 256 or v > 1024 or v % 8 for v in image.size):
            raise ValueError("Image transforms require 256–1024 pixels per side in multiples of 8")
        if cancelled():
            raise Cancelled()
        image_name = self.upload_png(image.convert("RGB"))
        prefix = "Meshory_" + uuid.uuid4().hex
        graph = self.graph({**recipe,"width":image.width,"height":image.height}, prefix)
        graph["4"] = {"class_type":"LoadImage","inputs":{"image":image_name}}
        graph["8"] = {"class_type":"VAEEncode","inputs":{"pixels":["4",0],"vae":["1",2]}}
        graph["5"]["inputs"]["latent_image"] = ["8",0]
        graph["5"]["inputs"]["denoise"] = recipe["strength"]
        data = self.run_graph(graph, prefix, image.size, progress, cancelled)
        with destination.open("xb") as output:
            output.write(data)
        progress(1)
        return {"format":"png","dimensions_px":list(image.size),"engine":"comfyui","checkpoint":self.checkpoint}
