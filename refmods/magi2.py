"""
magi2.py -- RefMods for MAGI-2 Full (Refmods Studio 2.0).

A MAGI-2 RefMod is a saved character: its reference pictures, kept in the file because MAGI-2's vision encoder reads
them for every clip, and each picture's Wan 2.2 VAE latent, so the VAE step is skipped. The file format is the one of
Hearmeman24's MAGI-2-RefMods for ComfyUI ("magi2-refmod-1": image.N PNG bytes, latent.N [48, 1, h, w], and format /
name / count / size / description in the metadata), so mods move between ComfyUI and WanGP as they are. The idea
comes from Luisa's ComfyUI-MiniMaxH3Mod, by way of that port.

Arming: the mods' pictures join the generation's reference images (after its own), each carrying its stored latent,
which replaces the VAE encoding of that picture (strength below 1 blends it with a blurred copy, so the likeness
fades). MAGI-2 numbers references ref_1, ref_2... pictures first; WanGP also takes <Picture N>. Writing <name> in the
prompt names all of a mod's pictures, as in ComfyUI.

Creating needs only the Wan 2.2 VAE (the file Wan 2.2 5B and MAGI-2 use), never the MAGI-2 model.
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import threading
import traceback
from typing import List, Optional, Tuple

import numpy as np
import torch
from PIL import Image, ImageOps

from . import storage

FORMAT = "magi2-refmod-1"
MAGI_SETTING = "magi2_refmod_state"          # custom_settings id carrying the selection
MAGI_STASH_KEY = "_magi2_refmod_selection"   # session-state key for the Generator page's panel
MAX_PICTURE = 2048                           # longest side of the pictures kept in the file
MAX_ROWS = 8
MAX_REFERENCE_IMAGES = 50                    # MAGI-2's own limit
VAE_FILE = "Wan2.2_VAE.safetensors"
VAE_REPO = "DeepBeepMeep/Wan2.2"
_HIDDEN_FLAG = "§"                           # never in a video_prompt_type, so WanGP keeps the box hidden
_PATCH_MARKER = "_magi2_refmod_patched"
IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


def _log(msg: str) -> None:
    print(f"[Refmods] MAGI-2: {msg}", flush=True)


# ── Where mods live ───────────────────────────────────────────────────────

def mods_dir() -> str:
    """loras/refmods_plugin/magi2, beside the H3 and Flux folders."""
    d = os.path.join(os.path.dirname(storage.refmods_dir()), "magi2")
    os.makedirs(d, exist_ok=True)
    return d


def _clean_relpath(name: str) -> str:
    parts = [re.sub(r"[^\w\- ]+", "_", p).strip(" _") for p in re.split(r"[\\/]+", str(name or ""))]
    parts = [p[:80] for p in parts if p and p not in (".", "..")]
    if not parts:
        raise ValueError("give the mod a name")
    return "/".join(parts)


def mod_path(name: str) -> str:
    return os.path.join(mods_dir(), *_clean_relpath(name).split("/")) + ".safetensors"


def _header(path: str) -> Optional[dict]:
    """The safetensors header (tensor shapes and metadata), read without loading anything."""
    try:
        with open(path, "rb") as f:
            n = int.from_bytes(f.read(8), "little")
            if not 0 < n < (1 << 24):
                return None
            return json.loads(f.read(n))
    except (OSError, ValueError):
        return None


def is_mod(path: str) -> bool:
    header = _header(path)
    return bool(header) and (header.get("__metadata__") or {}).get("format") == FORMAT


def list_mods() -> List[str]:
    root = mods_dir()
    out = []
    for folder, _dirs, files in os.walk(root):
        for f in sorted(files):
            if f.endswith(".safetensors"):
                path = os.path.join(folder, f)
                if is_mod(path):
                    out.append(os.path.relpath(path, root).replace(os.sep, "/")[: -len(".safetensors")])
    return sorted(out, key=str.casefold)


def read_meta(name: str) -> Optional[dict]:
    """What the Library shows: name, pictures, tokens, the compressed size, the description."""
    path = mod_path(name)
    header = _header(path)
    if not header or (header.get("__metadata__") or {}).get("format") != FORMAT:
        return None
    meta = dict(header.get("__metadata__") or {})
    count = int(meta.get("count") or 0)
    tokens, sizes = 0, []
    for i in range(count):
        shape = (header.get(f"latent.{i}") or {}).get("shape") or []
        if len(shape) == 4:
            tokens += shape[1] * shape[2] * shape[3]
            sizes.append((shape[3] * 16, shape[2] * 16))
    extra = {}
    try:
        extra = json.loads(meta.get("studio") or "{}")
    except ValueError:
        pass
    return {"name": meta.get("name") or name.split("/")[-1], "pictures": count, "tokens": tokens,
            "size": int(meta.get("size") or 0), "description": meta.get("description") or "",
            "concept_type": extra.get("concept_type") or "identity", "sizes": sizes,
            "converted_from": extra.get("converted_from") or "", "usable": count > 0}


def load(name: str) -> Tuple[List[Image.Image], List[torch.Tensor]]:
    from safetensors import safe_open
    path = mod_path(name)
    with safe_open(path, "pt") as f:
        meta = f.metadata() or {}
        if meta.get("format") != FORMAT:
            raise ValueError(f"{name} is not a MAGI-2 RefMod")
        count = int(meta["count"])
        images = [Image.open(io.BytesIO(f.get_tensor(f"image.{i}").numpy().tobytes())).convert("RGB") for i in range(count)]
        latents = [f.get_tensor(f"latent.{i}") for i in range(count)]
    return images, latents


def read_preview(name: str, index: int = 0) -> Optional[bytes]:
    """A stored picture as PNG bytes (the Library makes its thumbnails from them)."""
    from safetensors import safe_open
    try:
        with safe_open(mod_path(name), "pt") as f:
            if int((f.metadata() or {}).get("count") or 0) <= index:
                return None
            return f.get_tensor(f"image.{index}").numpy().tobytes()
    except Exception:
        return None


def save_mod(name: str, images: List[Image.Image], latents: List[torch.Tensor], size: int = 0,
             description: str = "", extra: Optional[dict] = None) -> str:
    """Write a mod in the ComfyUI pack's format (plus a "studio" metadata entry the pack ignores)."""
    from safetensors.torch import save_file
    name = _clean_relpath(name)
    tensors = {}
    for i, (image, latent) in enumerate(zip(images, latents)):
        png = io.BytesIO()
        _limit(image).save(png, "PNG")
        tensors[f"image.{i}"] = torch.frombuffer(bytearray(png.getvalue()), dtype=torch.uint8)
        tensors[f"latent.{i}"] = latent.detach().to("cpu").contiguous()
    meta = {"format": FORMAT, "name": name.split("/")[-1], "count": str(len(images)), "size": str(int(size or 0)),
            "description": description or "", "studio": json.dumps(extra or {})}
    path = mod_path(name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    part = path + ".part"
    save_file(tensors, part, metadata=meta)
    os.replace(part, path)
    return name


def _rewrite(old: str, new: str, updates: dict) -> str:
    """Rename and/or change a mod's metadata (the tensors are copied unchanged)."""
    from safetensors import safe_open
    from safetensors.torch import save_file
    src = mod_path(old)
    with safe_open(src, "pt") as f:
        meta = dict(f.metadata() or {})
        tensors = {k: f.get_tensor(k).clone() for k in f.keys()}
    extra = {}
    try:
        extra = json.loads(meta.get("studio") or "{}")
    except ValueError:
        pass
    for key, value in updates.items():
        if key in ("description", "name"):
            meta[key] = str(value or "")
        else:
            extra[key] = value
    meta["studio"] = json.dumps(extra)
    new = _clean_relpath(new)
    meta["name"] = meta.get("name") if old == new else new.split("/")[-1]
    dst = mod_path(new)
    if dst != src and os.path.exists(dst):
        raise ValueError(f"a MAGI-2 mod called '{new}' already exists")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    save_file(tensors, dst + ".part", metadata=meta)
    os.replace(dst + ".part", dst)
    if dst != src:
        os.remove(src)
    return new


def rename_and_update(name: str, new_name: Optional[str] = None, description: Optional[str] = None,
                      concept: Optional[str] = None) -> str:
    updates = {}
    if description is not None:
        updates["description"] = description
    if concept:
        updates["concept_type"] = concept
    target = name
    if new_name:
        typed = new_name.lstrip("/")
        folder = name.rpartition("/")[0]
        target = typed if new_name.startswith("/") or "/" in typed else (f"{folder}/{typed}" if folder else typed)
    return _rewrite(name, target, updates)


def free_name(name: str) -> str:
    name = _clean_relpath(name)
    if not os.path.exists(mod_path(name)):
        return name
    n = 2
    while os.path.exists(mod_path(f"{name}_{n}")):
        n += 1
    return f"{name}_{n}"


def copy_mod(name: str) -> str:
    target = free_name(name)
    shutil.copy2(mod_path(name), mod_path(target))
    return _rewrite(target, target, {"name": target.split("/")[-1]})


def delete_mod(name: str) -> bool:
    path = mod_path(name)
    if os.path.isfile(path):
        os.remove(path)
        return True
    return False


def list_folders() -> List[str]:
    root = mods_dir()
    out = []
    for folder, dirs, _files in os.walk(root):
        for d in dirs:
            out.append(os.path.relpath(os.path.join(folder, d), root).replace(os.sep, "/"))
    return sorted(out, key=str.casefold)


def create_folder(folder: str) -> str:
    folder = _clean_relpath(folder)
    os.makedirs(os.path.join(mods_dir(), *folder.split("/")), exist_ok=True)
    return folder


def delete_folder(folder: str) -> str:
    folder = _clean_relpath(folder)
    path = os.path.join(mods_dir(), *folder.split("/"))
    if any(files for _r, _d, files in os.walk(path)):
        raise ValueError("the folder isn't empty")
    shutil.rmtree(path, ignore_errors=True)
    return folder


def move_mods(names, folder: str):
    """([(old, new)], [(name, why)]), as the Library's move expects."""
    moved, skipped = [], []
    folder = _clean_relpath(folder) if folder else ""
    for name in names:
        target = (f"{folder}/" if folder else "") + name.split("/")[-1]
        try:
            if target != name:
                os.makedirs(os.path.dirname(mod_path(target)), exist_ok=True)
                if os.path.exists(mod_path(target)):
                    raise ValueError("a mod of that name is already there")
                shutil.move(mod_path(name), mod_path(target))
            moved.append((name, target))
        except Exception as e:
            skipped.append((name, str(e)))
    return moved, skipped


# ── Pictures and latents ──────────────────────────────────────────────────

def _limit(image: Image.Image) -> Image.Image:
    image = ImageOps.exif_transpose(image).convert("RGB")
    if max(image.size) > MAX_PICTURE:
        image = image.copy()
        image.thumbnail((MAX_PICTURE, MAX_PICTURE), Image.Resampling.LANCZOS)
    return image


def shrink(frames: np.ndarray, size: int) -> np.ndarray:
    """[1, H, W, 3] uint8 with its longest side at most `size`, in whole 16 px VAE cells (0 = unchanged); as the
    ComfyUI pack does for its Compressed mode."""
    h, w = frames.shape[1:3]
    if not size or max(h, w) <= size:
        return frames
    k = size / max(h, w)
    fit = [max(16, round(x * k / 16) * 16) for x in (w, h)]
    return np.asarray(Image.fromarray(frames[0]).resize(fit, Image.Resampling.LANCZOS)).copy()[None]


def weaken(latent: torch.Tensor, strength: float) -> torch.Tensor:
    """Blend a latent with a blurred copy of itself: 1 = untouched, lower fades the likeness (the ComfyUI pack's rule)."""
    if strength >= 1:
        return latent
    z = latent.float()
    size = z.shape[1:]
    blur = torch.nn.functional.adaptive_avg_pool3d(z[None], (1, max(1, size[1] // 8), max(1, size[2] // 8)))
    blur = torch.nn.functional.interpolate(blur, size=size, mode="trilinear", align_corners=False)[0]
    return (strength * z + (1 - strength) * blur).to(latent.dtype)


_VAE = {"vae": None, "lock": threading.Lock()}


def vae_path(status=None) -> str:
    """The Wan 2.2 VAE file, downloaded the way WanGP downloads it when it isn't there yet."""
    from shared.utils import files_locator as fl
    path = fl.locate_file(VAE_FILE, error_if_none=False)
    if path and os.path.isfile(path):
        return path
    if status:
        status(f"Downloading the Wan 2.2 VAE ({VAE_FILE}, about 1.4 GB)…")
    from shared.utils.download import process_files_def
    process_files_def(repoId=VAE_REPO, sourceFolderList=[""], fileList=[[VAE_FILE]])
    path = fl.locate_file(VAE_FILE, error_if_none=False)
    if not path or not os.path.isfile(path):
        raise FileNotFoundError(f"{VAE_FILE} couldn't be downloaded; put it in WanGP's ckpts folder")
    return path


def _encoder(status=None):
    """The Wan 2.2 VAE's encoder alone (no MAGI-2 model), on the GPU when there is one."""
    if _VAE["vae"] is None:
        from models.wan.modules.vae2_2 import Wan2_2_VAE
        device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.float16 if device == "cuda" else torch.float32
        if status:
            status("Loading the Wan 2.2 VAE encoder…")
        _VAE["vae"] = Wan2_2_VAE(vae_pth=vae_path(status), dtype=dtype, device=device, encoder_only=True)
    return _VAE["vae"]


def release_encoder():
    _VAE["vae"] = None
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def encode_pictures(pictures: List[Image.Image], size: int = 0, status=None) -> List[torch.Tensor]:
    """Each picture as MAGI-2 prepares a reference image (SandAI's size buckets, whole-cell padding), shrunk for a
    compressed mod, encoded with the Wan 2.2 VAE: [48, 1, h, w] float each, on the CPU."""
    from models.magi2.full.references import prepare_reference_image
    latents = []
    with _VAE["lock"]:
        vae = _encoder(status)
        try:
            with torch.inference_mode():
                for i, picture in enumerate(pictures, 1):
                    if status:
                        status(f"MAGI-2 RefMod: encoding picture {i} of {len(pictures)}")
                    frames = shrink(prepare_reference_image(picture), size)
                    pixels = torch.from_numpy(frames).permute(3, 0, 1, 2).float().div_(127.5).sub_(1)
                    latent = vae.encode([pixels.to(device=vae.device, dtype=vae.dtype)], tile_size=0)[0]
                    latents.append(latent.float().cpu().clone())
        finally:
            release_encoder()
    return latents


def create(name: str, pictures: List[Image.Image], size: int = 0, description: str = "", concept: str = "identity",
           converted_from: str = "", status=None) -> str:
    """A new MAGI-2 mod from pictures (at most 50). size = longest side for a compressed mod, 0 = full."""
    pictures = [_limit(p) for p in pictures][:MAX_REFERENCE_IMAGES]
    if not pictures:
        raise ValueError("give at least one picture")
    latents = encode_pictures(pictures, size, status)
    name = free_name(name)
    extra = {"concept_type": concept or "identity"}
    if converted_from:
        extra["converted_from"] = converted_from
    save_mod(name, pictures, latents, size, description, extra)
    tokens = sum(z.shape[1] * z.shape[2] * z.shape[3] for z in latents)
    if status:
        status(f"MAGI-2 RefMod '{name}' finished: {len(pictures)} picture(s), {tokens:,} tokens")
    return name


# ── The selection, and the generation hook ────────────────────────────────

def read_selection(custom_settings) -> Optional[dict]:
    if not isinstance(custom_settings, dict):
        return None
    raw = custom_settings.get(MAGI_SETTING)
    if not raw:
        return None
    try:
        data = json.loads(raw) if isinstance(raw, str) else dict(raw)
    except Exception:
        return None
    return data if isinstance(data, dict) and data.get("rows") else None


def selected(selection: dict) -> List[Tuple[str, List[Image.Image], List[torch.Tensor]]]:
    """(name, pictures, weakened latents) for every armed mod that's on and above strength 0."""
    out = []
    for row in selection.get("rows") or []:
        name = row.get("mod")
        try:
            strength = float(row.get("strength", 1.0))
        except (TypeError, ValueError):
            strength = 1.0
        if not name or strength <= 0 or row.get("on", True) is False:
            continue
        try:
            images, latents = load(name)
        except Exception as e:
            _log(f"skipping '{name}': {e}")
            continue
        out.append((name, images, [weaken(z, min(1.0, strength)) for z in latents]))
    return out


def _tag(refs):
    return " and ".join(filter(None, [", ".join(refs[:-1]), refs[-1]])) if refs else ""


def name_mods(prompt: str, mods, first: int) -> Tuple[str, List[str]]:
    """<name> in the prompt becomes the mod's ref numbers ("ref_3 and ref_4"), as the ComfyUI pack does with
    figure_N. Returns the prompt and the log lines."""
    lines = []
    for name, images, _latents in mods:
        refs = [f"ref_{first + i}" for i in range(len(images))]
        first += len(refs)
        leaf = name.split("/")[-1]
        for alias in dict.fromkeys([name, leaf]):
            prompt = re.sub(rf"<\s*{re.escape(alias)}\s*>", _tag(refs), prompt, flags=re.IGNORECASE)
        lines.append(f"{name} -> {', '.join(refs)}")
    return prompt, lines


LAST_LABELS = {"text": ""}


def _wrap_model() -> bool:
    try:
        from models.magi2 import magi2_model
    except Exception as e:
        _log(f"MAGI-2 not found ({e!r}); MAGI-2 RefMods are off")
        return False
    Model = magi2_model.Magi2Model
    if getattr(Model, _PATCH_MARKER, False):
        return True
    orig_generate, orig_encode = Model.generate, getattr(Model, "_encode_full_references", None)
    if orig_encode is None:
        _log("this WanGP's MAGI-2 has no _encode_full_references; MAGI-2 RefMods are off")
        return False

    def patched_encode(self, refs, *args, **kwargs):
        marks = [getattr(image, "_magi2_refmod", None) for image in (refs.images or ())]
        if not any(m is not None for m in marks):
            return orig_encode(self, refs, *args, **kwargs)
        from dataclasses import replace
        real = tuple(image for image, mark in zip(refs.images, marks) if mark is None)
        out = orig_encode(self, replace(refs, images=real), *args, **kwargs)
        encoded = iter(out.images)
        device = getattr(self, "device", None) or "cuda"
        images = tuple(next(encoded) if mark is None else mark.to(device=device, dtype=torch.float32) for mark in marks)
        return replace(out, images=images)

    def patched_generate(self, *args, **kwargs):
        LAST_LABELS["text"] = ""
        selection = read_selection(kwargs.get("custom_settings"))
        if not selection or not getattr(self, "full", False):
            if selection:
                _log("MAGI-2 RefMods work with MAGI-2 Full (and its Q2 / Q1.5 models) only")
            return orig_generate(self, *args, **kwargs)
        mods = selected(selection)
        if not mods:
            return orig_generate(self, *args, **kwargs)
        video_prompt_type = str(kwargs.get("video_prompt_type") or "")
        own = list(kwargs.get("original_input_ref_images") or kwargs.get("input_ref_images") or []) if "I" in video_prompt_type else []
        pictures = []
        for _name, images, latents in mods:
            for image, latent in zip(images, latents):
                picture = image.copy()
                picture._magi2_refmod = latent
                pictures.append(picture)
        total = len(own) + len(pictures)
        if total > MAX_REFERENCE_IMAGES:
            _log(f"{total} reference pictures with the mods; MAGI-2 takes {MAX_REFERENCE_IMAGES}, so the last are left out")
            pictures = pictures[: max(0, MAX_REFERENCE_IMAGES - len(own))]
        kwargs["original_input_ref_images"] = own + pictures
        kwargs["input_ref_images"] = own + pictures
        if "I" not in video_prompt_type:
            kwargs["video_prompt_type"] = video_prompt_type + "I"
        prompt_key = "input_prompt" if "input_prompt" in kwargs else None
        if prompt_key:
            kwargs[prompt_key], lines = name_mods(str(kwargs[prompt_key] or ""), mods, len(own) + 1)
        else:
            _prompt, lines = name_mods("", mods, len(own) + 1)
        LAST_LABELS["text"] = "; ".join(lines)
        _log(f"injecting {len(mods)} mod(s), {len(pictures)} picture(s) after {len(own)} of the generation's own: "
             + LAST_LABELS["text"])
        return orig_generate(self, *args, **kwargs)

    patched_generate.__wrapped__ = orig_generate
    patched_encode.__wrapped__ = orig_encode
    Model.generate = patched_generate
    Model._encode_full_references = patched_encode
    setattr(Model, _PATCH_MARKER, True)
    return True


def is_magi2_capable(model_type, get_base_model_type_fn=None) -> bool:
    """MAGI-2 Full and its Q2 / Q1.5 models (their model_def has magi2_full)."""
    model_type = str(model_type or "")
    if not model_type:
        return False
    try:
        from .patches import _wgp_modules
        modules = _wgp_modules()
        if modules:
            return bool((modules[0].get_model_def(model_type) or {}).get("magi2_full"))
    except Exception:
        pass
    base = model_type
    if callable(get_base_model_type_fn):
        try:
            base = get_base_model_type_fn(model_type) or model_type
        except Exception:
            pass
    return str(base).startswith("magi2_full")


def _declare_setting() -> None:
    """Declare MAGI_SETTING on MAGI-2 Full's model definitions, so it survives WanGP's task validation."""
    try:
        from models.magi2 import magi2_handler
    except Exception:
        return
    Handler = magi2_handler.family_handler
    if getattr(Handler, _PATCH_MARKER, False):
        return
    orig = Handler.query_model_def
    setting = {"id": MAGI_SETTING, "name": "Magi2RefModState",
               "label": "MAGI-2 RefMods (managed by Refmods Studio -- leave blank)",
               "type": "text", "default": "", "video_prompt_type": _HIDDEN_FLAG}

    @staticmethod
    def patched_query_model_def(base_model_type, model_def):
        result = orig(base_model_type, model_def)
        if isinstance(result, dict) and result.get("magi2_full"):
            existing = [s for s in (result.get("custom_settings") or []) if isinstance(s, dict)]
            if MAGI_SETTING not in {s.get("id") for s in existing}:
                result["custom_settings"] = existing + [dict(setting)]
        return result

    Handler.query_model_def = patched_query_model_def
    setattr(Handler, _PATCH_MARKER, True)


def install() -> Optional[str]:
    """Hook MAGI-2 Full. Returns an error sentence, or None."""
    try:
        _declare_setting()
        if _wrap_model():
            _log("hooked MAGI-2 Full")
            return None
        return "no MAGI-2 Full model code found in this WanGP"
    except Exception as e:
        _log("could not hook MAGI-2:\n" + traceback.format_exc())
        return repr(e)


def fold_stash(state, settings: dict, model_type, get_base_model_type_fn=None) -> dict:
    """The Generator page panel's selection folded into a MAGI-2 model's settings (from patches' hooks)."""
    if not (isinstance(state, dict) and isinstance(settings, dict) and is_magi2_capable(model_type, get_base_model_type_fn)):
        return settings
    stash = state.get(MAGI_STASH_KEY)
    existing = dict(settings.get("custom_settings") or {})
    if stash:
        existing[MAGI_SETTING] = stash
    elif MAGI_SETTING in existing:
        existing.pop(MAGI_SETTING, None)
    else:
        return settings
    settings = dict(settings)
    settings["custom_settings"] = existing or None
    return settings
