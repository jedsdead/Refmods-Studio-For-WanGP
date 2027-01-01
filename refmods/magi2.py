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

2.1, voices: a mod can also keep one voice (2 to 30 s), as MAGI-2's audio codec encodes it (audio.0, [S, 64]) and as
a small WAV to listen to (sound.0). Those are additions to the ComfyUI format. An armed voice joins the generation's
audio references after its own, and its stored tokens replace the audio encoding. Making one needs MAGI-2's audio
codec (ear_vae_44k.pyt and audio_latent_stats.safetensors, downloaded the way WanGP downloads them).
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import traceback
from contextvars import ContextVar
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
AUDIO_RATE = 43.066                          # MAGI-2's audio tokens per second
VOICE_SECONDS = (2.0, 30.0)                  # MAGI-2's limits for one audio reference
VOICE_TOTAL = 60.0                           # ... and for all of them together
CODEC_FOLDER = "MAGI-2-NVFP4"                # where WanGP keeps MAGI-2's audio codec and its latent stats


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
    voice = (header.get("audio.0") or {}).get("shape") or []
    voice_seconds = round(voice[0] / AUDIO_RATE, 2) if len(voice) == 2 else 0.0
    return {"name": meta.get("name") or name.split("/")[-1], "pictures": count, "tokens": tokens,
            "size": int(meta.get("size") or 0), "description": meta.get("description") or "",
            "concept_type": extra.get("concept_type") or "identity", "sizes": sizes,
            "converted_from": extra.get("converted_from") or "", "voice_seconds": voice_seconds,
            "voice_tokens": voice[0] if len(voice) == 2 else 0, "usable": count > 0 or voice_seconds > 0}


def load(name: str) -> Tuple[List[Image.Image], List[torch.Tensor]]:
    from safetensors import safe_open
    path = mod_path(name)
    with safe_open(path, "pt") as f:
        meta = f.metadata() or {}
        if meta.get("format") != FORMAT:
            raise ValueError(f"{name} is not a MAGI-2 RefMod")
        count = int(meta.get("count") or 0)
        images = [Image.open(io.BytesIO(f.get_tensor(f"image.{i}").numpy().tobytes())).convert("RGB") for i in range(count)]
        latents = [f.get_tensor(f"latent.{i}") for i in range(count)]
    return images, latents


def load_voice(name: str) -> Optional[torch.Tensor]:
    """The mod's voice as MAGI-2's audio tokens [S, 64], or None."""
    from safetensors import safe_open
    with safe_open(mod_path(name), "pt") as f:
        return f.get_tensor("audio.0") if "audio.0" in f.keys() else None


def read_sound(name: str) -> Optional[bytes]:
    """The mod's voice as WAV bytes, to listen to."""
    from safetensors import safe_open
    try:
        with safe_open(mod_path(name), "pt") as f:
            return f.get_tensor("sound.0").numpy().tobytes() if "sound.0" in f.keys() else None
    except Exception:
        return None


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
             description: str = "", extra: Optional[dict] = None, voice: Optional[torch.Tensor] = None,
             sound: Optional[bytes] = None) -> str:
    """Write a mod in the ComfyUI pack's format (plus a "studio" metadata entry, and a voice, which the pack
    doesn't read)."""
    from safetensors.torch import save_file
    name = _clean_relpath(name)
    tensors = {}
    for i, (image, latent) in enumerate(zip(images, latents)):
        png = io.BytesIO()
        _limit(image).save(png, "PNG")
        tensors[f"image.{i}"] = torch.frombuffer(bytearray(png.getvalue()), dtype=torch.uint8)
        tensors[f"latent.{i}"] = latent.detach().to("cpu").contiguous()
    if voice is not None:
        tensors["audio.0"] = voice.detach().to("cpu", torch.float32).contiguous()
        if sound:
            tensors["sound.0"] = torch.frombuffer(bytearray(sound), dtype=torch.uint8)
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


_CODEC = {"encoder": None}


def _codec_files(status=None) -> Tuple[str, str]:
    """MAGI-2's audio codec and its latent stats, downloaded the way WanGP downloads them when they're missing."""
    from shared.utils import files_locator as fl
    codec = f"{CODEC_FOLDER}/pretrained_weight/ear_vae_44k.pyt"
    stats = f"{CODEC_FOLDER}/audio_latent_stats.safetensors"
    wanted = []
    if not fl.locate_file(codec, error_if_none=False):
        wanted.append(dict(repoId="earlab/EAR_VAE", sourceFolderList=["pretrained_weight"],
                           targetFolderList=[CODEC_FOLDER], fileList=[["ear_vae_44k.pyt"]]))
    if not fl.locate_file(stats, error_if_none=False):
        wanted.append(dict(repoId="mesmertech/" + CODEC_FOLDER, sourceFolderList=[""], targetFolderList=[CODEC_FOLDER],
                           fileList=[["audio_latent_stats.safetensors"]]))
    if wanted:
        if status:
            status("Downloading MAGI-2's audio codec…")
        from shared.utils.download import process_files_def
        for definition in wanted:
            process_files_def(**definition)
    paths = fl.locate_file(codec, error_if_none=False), fl.locate_file(stats, error_if_none=False)
    if not all(paths):
        raise FileNotFoundError("MAGI-2's audio codec couldn't be found or downloaded; load a MAGI-2 Full model once")
    return paths


def _voice_encoder(status=None):
    if _CODEC["encoder"] is None:
        from models.magi2.full.audio import load_codec
        if status:
            status("Loading MAGI-2's audio encoder…")
        encoder, _decoder = load_codec(*_codec_files(status))
        device = "cuda" if torch.cuda.is_available() else "cpu"
        _CODEC["encoder"] = encoder.to(device)
    return _CODEC["encoder"]


def release_voice_encoder():
    _CODEC["encoder"] = None
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def _ffmpeg() -> str:
    try:
        from models.magi2.full.references import FFMPEG
        return FFMPEG
    except Exception:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()


def cut_voice(path: str, start: float = 0.0, seconds: float = 0.0) -> Tuple[str, float]:
    """The part of a sound (or a video's sound) to keep, as a temporary WAV, and its length.
    Raises when it's outside MAGI-2's 2 to 30 seconds."""
    seconds = float(seconds or VOICE_SECONDS[1])
    seconds = min(seconds, VOICE_SECONDS[1])
    handle, out = tempfile.mkstemp(suffix=".wav", prefix="refmods_voice_")
    os.close(handle)
    command = [_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{max(0.0, float(start or 0)):.3f}",
               "-t", f"{seconds:.3f}", "-i", str(path), "-map", "0:a:0", "-vn", "-ac", "2", "-ar", "44100",
               "-acodec", "pcm_s16le", out]
    result = subprocess.run(command, capture_output=True)
    if result.returncode != 0 or not os.path.getsize(out):
        os.remove(out)
        raise ValueError(f"{os.path.basename(str(path))} has no sound to use")
    length = (os.path.getsize(out) - 44) / (44100 * 4)
    if length < VOICE_SECONDS[0] - 0.05:
        os.remove(out)
        raise ValueError(f"a MAGI-2 voice needs at least {VOICE_SECONDS[0]:g} seconds; this one is {length:.1f}s")
    return out, length


def _listen_copy(path: str) -> bytes:
    """A small WAV (mono, 22 kHz) of the voice, for the Library to play."""
    result = subprocess.run([_ffmpeg(), "-hide_banner", "-loglevel", "error", "-i", str(path), "-ac", "1",
                             "-ar", "22050", "-acodec", "pcm_s16le", "-f", "wav", "pipe:1"], capture_output=True)
    return result.stdout if result.returncode == 0 else b""


def encode_voice(path: str, status=None) -> torch.Tensor:
    """A cut voice (cut_voice) as MAGI-2's audio tokens [S, 64], the way MAGI-2 encodes an audio reference."""
    from models.magi2.full.references import load_reference_audio
    waveform = torch.from_numpy(load_reference_audio(path))
    encoder = _voice_encoder(status)
    if status:
        status("MAGI-2 RefMod: encoding the voice")
    with torch.inference_mode():
        device = next(encoder.parameters()).device
        return encoder(waveform.to(device)).float().cpu().clone()


def create(name: str, pictures: List[Image.Image], size: int = 0, description: str = "", concept: str = "identity",
           converted_from: str = "", status=None, voice: Optional[Tuple[str, float, float]] = None) -> str:
    """A new MAGI-2 mod from pictures (at most 50) and/or a voice (path, start, seconds). size = longest side for a
    compressed mod, 0 = full."""
    pictures = [_limit(p) for p in pictures][:MAX_REFERENCE_IMAGES]
    if not pictures and not voice:
        raise ValueError("give at least one picture or a voice")
    voice_tokens, sound, seconds = None, None, 0.0
    if voice:
        cut, seconds = cut_voice(*voice)
        try:
            voice_tokens = encode_voice(cut, status)
            sound = _listen_copy(cut)
        finally:
            release_voice_encoder()
            os.remove(cut)
    latents = encode_pictures(pictures, size, status) if pictures else []
    name = free_name(name)
    extra = {"concept_type": concept or "identity"}
    if converted_from:
        extra["converted_from"] = converted_from
    save_mod(name, pictures, latents, size, description, extra, voice_tokens, sound)
    tokens = sum(z.shape[1] * z.shape[2] * z.shape[3] for z in latents)
    if status:
        made = [f"{len(pictures)} picture(s), {tokens:,} tokens"] if pictures else []
        made += [f"a {seconds:.1f}s voice"] if voice_tokens is not None else []
        status(f"MAGI-2 RefMod '{name}' finished: " + " and ".join(made))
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


def selected(selection: dict) -> List[Tuple[str, List[Image.Image], List[torch.Tensor], Optional[torch.Tensor]]]:
    """(name, pictures, weakened latents, voice tokens or None) for every armed mod that's on and above strength 0.
    A row's use_audio = False leaves its voice out."""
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
        voice = None
        if row.get("use_audio", True) is not False:
            try:
                voice = load_voice(name)
            except Exception as e:
                _log(f"'{name}': its voice couldn't be read ({e})")
        if not images and voice is None:
            continue
        out.append((name, images, [weaken(z, min(1.0, strength)) for z in latents], voice))
    return out


def _tag(refs):
    return " and ".join(filter(None, [", ".join(refs[:-1]), refs[-1]])) if refs else ""


def name_mods(prompt: str, mods, first: int, first_voice: int = 0) -> Tuple[str, List[str]]:
    """<name> in the prompt becomes the mod's ref numbers ("ref_3 and ref_4"), as the ComfyUI pack does with
    figure_N; a voice's number (first_voice on, counted after every picture and video) comes last. Returns the
    prompt and the log lines."""
    lines = []
    for name, images, _latents, voice in mods:
        refs = [f"ref_{first + i}" for i in range(len(images))]
        first += len(refs)
        if voice is not None and first_voice:
            refs.append(f"ref_{first_voice}")
            first_voice += 1
        leaf = name.split("/")[-1]
        for alias in dict.fromkeys([name, leaf]):
            prompt = re.sub(rf"<\s*{re.escape(alias)}\s*>", _tag(refs), prompt, flags=re.IGNORECASE)
        lines.append(f"{name} -> {', '.join(refs)}")
    return prompt, lines


LAST_LABELS = {"text": ""}
_VOICES: ContextVar = ContextVar("refmods_magi2_voices", default=None)


class Voice(str):
    """An armed mod's voice among a generation's audio references: a str (MAGI-2 keeps paths there) that carries
    its stored tokens, so the hook can put them in place of the encoding."""

    def __new__(cls, name, tokens):
        self = super().__new__(cls, f"refmods-voice:{name}")
        self.tokens, self.seconds = tokens, len(tokens) / AUDIO_RATE
        return self


def _own_media(kwargs, own_images) -> Tuple[int, int]:
    """(videos, standalone audio references) the generation brings itself, as MAGI-2 will count them."""
    try:
        from models.magi2.full.references import reference_inputs
        orig = getattr(reference_inputs, "__wrapped__", reference_inputs)
        keys = ("video_prompt_type", "video_guide", "video_guide2", "video_guide3", "audio_prompt_type", "audio_guide",
                "audio_guide2", "audio_guide3")
        refs = orig({k: kwargs.get(k) for k in keys}, own_images)
        return len(refs.videos), list(refs.parents).count(-1)
    except Exception:
        return 0, 0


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

    from models.magi2.full import references as magi_refs
    References = magi_refs.References
    orig_inputs, orig_validate = magi_refs.reference_inputs, References.validate

    def patched_inputs(settings, images):
        refs = orig_inputs(settings, images)
        voices = _VOICES.get()
        if not voices:
            return refs
        from dataclasses import replace
        return replace(refs, audios=tuple(refs.audios) + tuple(voices), parents=tuple(refs.parents) + (-1,) * len(voices))

    def patched_validate(self):
        ours = [a for a in self.audios if isinstance(a, Voice)]
        if not ours:
            return orig_validate(self)
        from dataclasses import replace
        keep = [(a, p) for a, p in zip(self.audios, self.parents) if not isinstance(a, Voice)]
        orig_validate(replace(self, audios=tuple(a for a, _p in keep), parents=tuple(p for _a, p in keep)))
        total = sum(v.seconds for v in ours)
        for path, parent in keep:
            if parent == -1:
                total += magi_refs.media_seconds(path) or 0.0
        if total > VOICE_TOTAL + 0.1 * len(ours):
            raise ValueError(f"MAGI-2 takes up to {VOICE_TOTAL:g} seconds of audio references; with the armed "
                             f"voices there are {total:.1f}. Turn a voice off on the MAGI-2 panel.")

    def patched_encode(self, refs, *args, **kwargs):
        marks = [getattr(image, "_magi2_refmod", None) for image in (refs.images or ())]
        voices = [a if isinstance(a, Voice) else None for a in (refs.audios or ())]
        if not any(m is not None for m in marks) and not any(v is not None for v in voices):
            return orig_encode(self, refs, *args, **kwargs)
        from dataclasses import replace
        real = tuple(image for image, mark in zip(refs.images, marks) if mark is None)
        real_audio = [(a, p) for a, p, v in zip(refs.audios, refs.parents, voices) if v is None]
        out = orig_encode(self, replace(refs, images=real, audios=tuple(a for a, _p in real_audio),
                                        parents=tuple(p for _a, p in real_audio)), *args, **kwargs)
        device = getattr(self, "device", None) or "cuda"
        encoded = iter(out.images)
        images = tuple(next(encoded) if mark is None else mark.to(device=device, dtype=torch.float32) for mark in marks)
        heard = iter(out.audios)
        audios = tuple(next(heard) if v is None else v.tokens.to(device=device, dtype=torch.float32) for v in voices)
        return replace(out, images=images, audios=audios, parents=tuple(refs.parents))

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
        own_videos, own_audio = _own_media(kwargs, own)
        pictures = []
        for _name, images, latents, _voice in mods:
            for image, latent in zip(images, latents):
                picture = image.copy()
                picture._magi2_refmod = latent
                pictures.append(picture)
        total = len(own) + len(pictures)
        if total > MAX_REFERENCE_IMAGES:
            _log(f"{total} reference pictures with the mods; MAGI-2 takes {MAX_REFERENCE_IMAGES}, so the last are left out")
            pictures = pictures[: max(0, MAX_REFERENCE_IMAGES - len(own))]
        if pictures:
            kwargs["original_input_ref_images"] = own + pictures
            kwargs["input_ref_images"] = own + pictures
            if "I" not in video_prompt_type:
                kwargs["video_prompt_type"] = video_prompt_type + "I"
        voices = [Voice(name, voice) for name, _images, _latents, voice in mods if voice is not None]
        first_voice = len(own) + len(pictures) + own_videos + own_audio + 1
        prompt_key = "input_prompt" if "input_prompt" in kwargs else None
        if prompt_key:
            kwargs[prompt_key], lines = name_mods(str(kwargs[prompt_key] or ""), mods, len(own) + 1, first_voice)
        else:
            _prompt, lines = name_mods("", mods, len(own) + 1, first_voice)
        LAST_LABELS["text"] = "; ".join(lines)
        _log(f"injecting {len(mods)} mod(s), {len(pictures)} picture(s) after {len(own)} of the generation's own"
             + (f" and {len(voices)} voice(s) after {own_audio} audio reference(s) of its own" if voices else "")
             + ": " + LAST_LABELS["text"])
        token = _VOICES.set(voices)
        try:
            return orig_generate(self, *args, **kwargs)
        finally:
            _VOICES.reset(token)

    patched_generate.__wrapped__ = orig_generate
    patched_encode.__wrapped__ = orig_encode
    patched_inputs.__wrapped__ = orig_inputs
    patched_validate.__wrapped__ = orig_validate
    Model.generate = patched_generate
    Model._encode_full_references = patched_encode
    magi_refs.reference_inputs = patched_inputs   # generate imports it at each call, so it gets this one
    References.validate = patched_validate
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
