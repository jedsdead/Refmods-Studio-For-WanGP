"""
The Refmods app's Create page: what a mod made from the chosen sources would
cost (the estimate), and the specs the extraction tasks run with. The tasks
themselves run through library_service.Jobs, like every other model job.

Sources arrive as upload tokens (library_service.save_upload); pictures are
cropped in the page and uploaded again, so here a source is just a file.
"""

from __future__ import annotations

import math
import os

from . import core, flux, storage, magi2
from . import library_service as lib

FPS = 24
MIN_AUDIO_SECONDS = 2.0
DEFAULT_AUDIO_SECONDS = 4.0
MAX_CLIP_SECONDS = 15.0
H3_PICTURE_LIMIT = 9            # H3's documented picture-reference limit
AUDIO_TOKENS_PER_SECOND = 80


# -- reading the sources ----------------------------------------------------------

def probe(token):
    """What the page needs to show a source: kind, size, length."""
    path = lib.upload_path(token)
    if not path:
        raise FileNotFoundError(token)
    ext = os.path.splitext(path)[1].lower()
    info = {"token": token, "name": os.path.basename(path).split("_", 1)[-1], "kind": "image"}
    if ext in (".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac", ".opus"):
        info["kind"] = "audio"
        info["seconds"] = _audio_seconds(path)
        return info
    if ext in (".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v", ".gif"):
        info["kind"] = "video"
        info["seconds"] = round(float(storage.video_duration_seconds(path) or 0.0), 2)
        size = storage.video_size(path)
        info["width"], info["height"] = (size or (0, 0))
        return info
    from PIL import Image
    with Image.open(path) as im:
        info["width"], info["height"] = im.size
    return info


def _audio_seconds(path):
    try:
        import soundfile as sf
        data = sf.info(str(path))
        return round(data.frames / float(data.samplerate), 2)
    except Exception:                                                  # noqa: BLE001
        return None


# -- the estimate -------------------------------------------------------------------

def _picture_tokens(width, height, form):
    if form.get("mode") != "encode":
        return max(1, int(form.get("pool_h", 16)) // 2) * max(1, int(form.get("pool_w", 16)) // 2)
    width, height = max(1, int(width or 1280)), max(1, int(height or 720))
    scale = min(1.0, float(form.get("ref_resolution", 1024)) / min(width, height))
    return max(1, round(height * scale / 32)) * max(1, round(width * scale / 32))


def _span(source):
    seconds = float(source.get("seconds") or 0.0)
    start = float(source.get("start") or 0.0)
    end = float(source.get("end") or seconds or MAX_CLIP_SECONDS)
    return max(0.0, min(end - start, MAX_CLIP_SECONDS))


def _trimmed(source):
    if not source:
        return False
    seconds = float(source.get("seconds") or 0.0)
    return bool(float(source.get("start") or 0.0) > 0.01 or
                (source.get("end") and seconds and float(source["end"]) < seconds - 0.05))


def audio_source(sources):
    return next((s for s in sources if s["kind"] == "audio"), None)


def _h3_estimate(sources, form):
    """(pictures, clip seconds, tokens, bytes, warnings) for one H3 mod."""
    pictures = clips = tokens = enc_frames = 0
    clip_seconds = 0.0
    warnings = []
    per_second = max(0.05, float(form.get("pictures_per_second") or 1.0))
    as_pictures = bool(form.get("video_as_pictures"))
    for s in sources:
        if s["kind"] == "image":
            pictures += 1
            enc_frames += 1
            tokens += _picture_tokens(s.get("width"), s.get("height"), form)
        elif s["kind"] == "video":
            span = _span(s)
            if as_pictures:
                count = max(1, math.ceil(span * per_second - 1e-9))
                pictures += count
                enc_frames += count
                tokens += count * _picture_tokens(s.get("width"), s.get("height"), form)
            else:
                clips += 1
                clip_seconds += span
                frames = max(1, round(span * FPS))
                latent_t = (frames - 1) // 4 + 1
                tokens += latent_t * _picture_tokens(s.get("width"), s.get("height"), form)
                enc_frames += min(core.ENC_MAX_CLIP_FRAMES, max(1, math.ceil(span * 2)))
    if form.get("merge") and form.get("mode") != "encode" and pictures > 1 and not clips:
        tokens = _picture_tokens(0, 0, form)
        pictures, enc_frames = 1, 1
    tokens *= max(1, int(form.get("multiplier") or 1))
    cap = int(form.get("max_tokens") or 0)
    if cap and tokens > cap:   # nothing is dropped quietly: Create waits until it fits
        form["_blocked"] = (f"it would be {tokens:,} tokens, over the {cap:,} cap. Use fewer pictures, a shorter trim, "
                            "fewer pictures per second or Compressed, or raise Max tokens under Advanced")
    audio = _audio_part(sources, form, warnings, has_visual=bool(pictures or clips))
    tokens += audio
    edge = int(form.get("enc_resolution") or core.ENC_MAX_EDGE)
    still_kb = 220 * (edge / 1024.0) ** 2
    size = tokens * 128 + enc_frames * still_kb * 1024 + audio * 64
    if pictures > H3_PICTURE_LIMIT:
        warnings.append(f"{pictures} pictures is past H3's documented limit of {H3_PICTURE_LIMIT} picture "
                        "references. Fewer pictures per second, a shorter trim or Compressed with Merge keeps it "
                        "inside.")
    if clips > 1:
        warnings.append("Several clips go into one video mod, one after another.")
    if clip_seconds > MAX_CLIP_SECONDS + 0.05:
        warnings.append("More than 15 s of video: H3 takes up to 15 s of reference video.")
    return {"pictures": pictures, "clip_seconds": round(clip_seconds, 1), "tokens": int(tokens),
            "bytes": int(size), "warnings": warnings}


def _audio_part(sources, form, warnings, has_visual):
    audio = [s for s in sources if s["kind"] == "audio"]
    seconds = float(form.get("audio_seconds") or DEFAULT_AUDIO_SECONDS)
    use_clip = bool(form.get("use_clip_audio")) and not audio and any(s["kind"] == "video" for s in sources)
    if not audio and not use_clip:
        return 0
    if audio:
        real = audio[0].get("seconds")
        if real is not None and _trimmed(audio[0]):
            real = _span(audio[0])
            seconds = real
        if real is not None and real < MIN_AUDIO_SECONDS - 0.05:
            warnings.append(f"The audio is only {real:.1f}s. H3 needs at least {MIN_AUDIO_SECONDS:g}s, so this would "
                            "be refused.")
            form["_blocked"] = "the audio is too short"
            return 0
        if real is not None:
            seconds = min(seconds, real)
        if len(audio) > 1:
            warnings.append("Only the first audio file is used.")
    return int(round(seconds * AUDIO_TOKENS_PER_SECOND))


def _flux_estimate(sources, form):
    budget = int(form.get("budget") or flux.DEFAULT_BUDGET)
    per_second = max(0.05, float(form.get("pictures_per_second") or 1.0))
    pictures = 0
    for s in sources:
        if s["kind"] == "image":
            pictures += 1
        elif s["kind"] == "video":
            seconds = float(s.get("seconds") or 0.0)          # Flux takes the whole video
            pictures += min(flux.MAX_VIDEO_PICTURES, max(1, math.ceil(seconds * per_second - 1e-9)))
    layout = form.get("layout") or flux.LAYOUT_SEPARATE
    refs = pictures if layout == flux.LAYOUT_SEPARATE else min(1, pictures)
    tokens = refs * budget
    warnings = []
    if any(s["kind"] == "audio" for s in sources):
        warnings.append("Flux mods have no sound, so the audio is left out.")
    return {"pictures": pictures, "references": refs, "clip_seconds": 0, "tokens": int(tokens),
            "bytes": int(tokens * flux.LATENT_CHANNELS * 2), "warnings": warnings}


def _magi2_estimate(sources, form):
    """2.0: each picture is kept whole (fitted into SandAI's size buckets, padded in 16 px cells) or shrunk to a
    longest side; a Wan 2.2 latent is 1/16 of the pixels each way."""
    per_second = max(0.05, float(form.get("pictures_per_second") or 1.0))
    size = int(form.get("magi_size") or 0) if form.get("magi_mode") == "compressed" else 0
    pictures, cells = 0, 0
    for s in sources:
        if s["kind"] == "image":
            count = 1
        elif s["kind"] == "video":
            count = min(flux.MAX_VIDEO_PICTURES, max(1, math.ceil(float(s.get("seconds") or 0.0) * per_second - 1e-9)))
        else:
            continue
        w, h = int(s.get("width") or 1024), int(s.get("height") or 1024)
        try:                                       # the size bucket MAGI-2 fits a reference picture into
            from models.magi2.full.references import _select_bucket
            w, h = _select_bucket(w, h)
        except Exception:                                              # noqa: BLE001
            pass
        scale = min(1.0, size / max(w, h, 1)) if size else 1.0
        cells += count * max(1, round(w * scale / 16)) * max(1, round(h * scale / 16))
        pictures += count
    warnings = []
    if pictures > 50:
        warnings.append("MAGI-2 takes at most 50 reference pictures in one generation.")
    voice = magi2_voice(sources, form)
    voice_tokens = 0
    if voice:
        seconds = voice[2]
        if len([s for s in sources if s["kind"] == "audio"]) > 1:
            warnings.append("Only the first audio file becomes the voice.")
        if seconds < magi2.VOICE_SECONDS[0] - 0.05:
            warnings.append(f"The voice is only {seconds:.1f}s; MAGI-2 needs at least {magi2.VOICE_SECONDS[0]:g}s.")
            form["_blocked"] = "the voice is too short"
        elif voice[3]:
            warnings.append(f"Only the first {magi2.VOICE_SECONDS[1]:g}s of the sound is kept; trim it to choose the part.")
        voice_tokens = int(round(min(seconds, magi2.VOICE_SECONDS[1]) * magi2.AUDIO_RATE))
    return {"pictures": pictures, "references": pictures + (1 if voice else 0), "clip_seconds": voice[2] if voice else 0,
            "tokens": int(cells) + voice_tokens, "bytes": int(cells * 48 * 4 + voice_tokens * 64 * 4), "warnings": warnings}


def magi2_voice(sources, form):
    """2.1: (source, start, seconds, longer than MAGI-2 takes) of a MAGI-2 mod's voice: the first audio file, or with
    "Use the clip's own sound" the first video's sound; its trim picks the part, otherwise up to 30 s from the start."""
    source = next((s for s in sources if s["kind"] == "audio"), None)
    if source is None and form.get("use_clip_audio"):
        source = next((s for s in sources if s["kind"] == "video"), None)
    if source is None:
        return None
    length = float(source.get("seconds") or magi2.VOICE_SECONDS[1])
    start = float(source.get("start") or 0.0) if _trimmed(source) else 0.0
    end = float(source.get("end") or length) if _trimmed(source) else length
    seconds = max(0.0, end - start)
    return source, start, min(seconds, magi2.VOICE_SECONDS[1]), seconds > magi2.VOICE_SECONDS[1] + 0.05


def _groups(sources, form):
    """[(suffix, sources)]: one group with everything, or one per picture or video
    (an audio file then goes with each, as its soundtrack)."""
    if form.get("split") != "each":
        return [("", sources)]
    audio = [s for s in sources if s["kind"] == "audio"]
    visual = [s for s in sources if s["kind"] != "audio"]
    if not visual:
        return [("", sources)]
    out = []
    for s in visual:
        stem = os.path.splitext(s.get("name") or "source")[0]
        stem = "".join(c if c.isalnum() or c in "-_" else "_" for c in stem).strip("_")[:40] or "source"
        out.append((stem, [s] + audio))
    return out


def estimate(form, sources):
    form = dict(form or {})
    family = form.get("family") if form.get("family") in ("flux", "magi2") else "h3"
    sources = [dict(s) for s in sources or [] if s.get("kind") in ("image", "video", "audio")]
    if family in ("flux", "magi2"):
        sources = [s for s in sources if s["kind"] != "audio"] + [s for s in sources if s["kind"] == "audio"]
    groups = _groups(sources, form)
    mods, total_tokens, total_bytes, warnings = [], 0, 0, []
    for suffix, group in groups:
        e = (_flux_estimate(group, form) if family == "flux" else _magi2_estimate(group, form) if family == "magi2"
             else _h3_estimate(group, form))
        e["name"] = target_name(form.get("name"), suffix)
        mods.append(e)
        total_tokens += e["tokens"]
        total_bytes += e["bytes"]
        for w in e["warnings"]:
            if w not in warnings:
                warnings.append(w)
    blockers = []
    if not str(form.get("name") or "").strip():
        blockers.append("Give the mod a name.")
    if not sources:
        blockers.append("Add a picture, video" + ("" if family == "flux" else " or audio file") + ".")
    if family == "flux" and sources and not any(s["kind"] != "audio" for s in sources):
        blockers.append("Flux mods need a picture or video.")
    if family == "magi2" and mods and sum(m["pictures"] for m in mods) > 0 and max(m["pictures"] for m in mods) > 50:
        blockers.append("A MAGI-2 mod holds at most 50 pictures; lower pictures per second or split the videos.")
    if form.get("_blocked"):
        blockers.append(f"Can't create: {form['_blocked']}.")
    if not form.get("model") and family != "magi2":      # MAGI-2 needs only the Wan 2.2 VAE
        blockers.append("Pick a " + ("Flux" if family == "flux" else "MiniMax H3") + " model.")
    existing = [m["name"] for m in mods if _exists(family, m["name"])]
    if existing and form.get("save", True):
        warnings.append("A mod with this name exists, so it gets a number added: " + ", ".join(existing) + ".")
    return {"mods": mods, "tokens": total_tokens, "bytes": total_bytes, "warnings": warnings,
            "blockers": blockers, "ready": not blockers}


def _exists(family, name):
    try:
        if family == "magi2":
            return os.path.isfile(magi2.mod_path(name))
        return os.path.isfile(flux.mod_path(name) if family == "flux" else storage.mod_path(name) + ".safetensors")
    except Exception:                                                  # noqa: BLE001
        return False


def target_name(name, suffix=""):
    name = str(name or "").strip().replace("\\", "/").strip("/") or "my_mod"
    return f"{name}_{suffix}" if suffix else name


def free_name(family, name):
    if family == "flux":
        return flux.free_name(name)
    if family == "magi2":
        return magi2.free_name(name)
    if not _exists("h3", name):
        return name
    return storage.free_mod_name(name, "")


# -- the specs the tasks run with ------------------------------------------------------

def plan(form, sources):
    """[(family, model, spec)] for each mod to make."""
    form = dict(form or {})
    family = form.get("family") if form.get("family") in ("flux", "magi2") else "h3"
    paths = {}
    for s in sources:
        path = lib.upload_path(s.get("token"))
        if not path:
            raise RuntimeError(f"the file {s.get('name')} is no longer uploaded; add it again")
        paths[s["token"]] = path
    out = []
    for suffix, group in _groups([dict(s) for s in sources], form):
        name = target_name(form.get("name"), suffix)
        if form.get("save", True):
            name = free_name(family, name)
        images = [paths[s["token"]] for s in group if s["kind"] == "image"]
        videos = [paths[s["token"]] for s in group if s["kind"] == "video"]
        audio = [paths[s["token"]] for s in group if s["kind"] == "audio"]
        order = [["img" if s["kind"] == "image" else "vid", paths[s["token"]]]
                 for s in group if s["kind"] in ("image", "video")]
        trims = {os.path.basename(paths[s["token"]]): [float(s.get("start") or 0.0),
                                                      float(s.get("end") or s.get("seconds") or MAX_CLIP_SECONDS)]
                 for s in group if s["kind"] in ("video", "audio") and _trimmed(s)}
        audio_seconds = float(form.get("audio_seconds") or DEFAULT_AUDIO_SECONDS)
        if audio and _trimmed(audio_source(group)):
            audio_seconds = min(MAX_CLIP_SECONDS, _span(audio_source(group)))
        if family == "magi2":
            voice = magi2_voice(group, form)
            out.append(("magi2", None, {
                "voice_path": paths[voice[0]["token"]] if voice else None,
                "voice_start": voice[1] if voice else 0.0, "voice_seconds": voice[2] if voice else 0.0,
                "name": name, "images": images, "videos": videos, "order": order,
                "pictures_per_second": float(form.get("pictures_per_second") or 1.0),
                "size": int(form.get("magi_size") or 0) if form.get("magi_mode") == "compressed" else 0,
                "concept_type": form.get("concept") or "identity", "description": form.get("description") or ""}))
            continue
        if family == "flux":
            out.append(("flux", form.get("model"), {
                "name": name, "images": images, "videos": videos, "order": order,
                "pictures_per_second": float(form.get("pictures_per_second") or 1.0),
                "layout": form.get("layout") or flux.LAYOUT_SEPARATE,
                "budget": int(form.get("budget") or flux.DEFAULT_BUDGET),
                "concept_type": form.get("concept") or "identity", "description": form.get("description") or ""}))
            continue
        out.append(("h3", form.get("model"), {
            "name": name, "mode": "encode" if form.get("mode") == "encode" else "training",
            "concept_type": form.get("concept") or "generic",
            "image_paths": images, "video_paths": videos, "audio_path": audio[0] if audio else None,
            "remove_background_images_ref": 1 if form.get("remove_background") else 0,
            "ref_resolution": int(form.get("ref_resolution") or 1024),
            "enc_resolution": int(form.get("enc_resolution") or core.ENC_MAX_EDGE),
            "pool_h": int(form.get("pool_h") or 16), "pool_w": int(form.get("pool_w") or 16),
            "latent_frames": 90, "identity": int(form.get("identity") if form.get("identity") is not None else 500),
            "multiplier": max(1, int(form.get("multiplier") or 1)),
            "max_tokens": int(form.get("max_tokens") if form.get("max_tokens") is not None else 65536),
            "description": form.get("description") or "", "save": bool(form.get("save", True)),
            "use_clip_audio": bool(form.get("use_clip_audio")), "video_trims": trims,
            "video_as_pictures": bool(form.get("video_as_pictures")),
            "pictures_per_second": float(form.get("pictures_per_second") or 1.0),
            "merge": bool(form.get("merge")) and form.get("mode") != "encode",
            "audio_seconds": max(MIN_AUDIO_SECONDS, audio_seconds),
            "order": order, "clean_audio": bool(form.get("clean_audio")),
        }))
    return out


# -- cutting audio out of a source (the trim editor's Use audio) -------------------------

def cut_audio(token, start, end):
    """The kept range of an audio or video file as a new WAV upload."""
    path = lib.upload_path(token)
    if not path:
        raise FileNotFoundError(token)
    start, end = max(0.0, float(start or 0)), float(end or 0)
    if end - start < MIN_AUDIO_SECONDS - 0.05:
        raise ValueError(f"keep at least {MIN_AUDIO_SECONDS:g} seconds; H3 refuses shorter audio")
    stem = os.path.splitext(os.path.basename(path).split("_", 1)[-1])[0]
    out = os.path.join(lib.uploads_dir(), f"{os.urandom(4).hex()}_{stem}_{start:.1f}-{end:.1f}s.wav")
    try:
        import soundfile as sf
        info = sf.info(path)
        data, rate = sf.read(path, start=int(start * info.samplerate), stop=int(end * info.samplerate), always_2d=True)
        sf.write(out, data, rate)
    except Exception:                                                  # noqa: BLE001
        waveform = storage.extract_audio_from_video(path, max_seconds=end - start, start_seconds=start)
        if waveform is None:
            raise ValueError("no sound could be read from that file")
        storage.save_wav(waveform[0] if waveform.dim() == 3 else waveform, out)
    return probe(os.path.basename(out))


# -- picture and video tools --------------------------------------------------------

def _new_upload(path, suffix, ext):
    stem = os.path.splitext(os.path.basename(path).split("_", 1)[-1])[0]
    return os.path.join(lib.uploads_dir(), f"{os.urandom(4).hex()}_{stem}_{suffix}{ext}")


def picture_tool(token, op, amount=None):
    """"subject": crop to the person or object, with a little room around it. "blur": blur everything behind
    them. Both find the subject with Wan2GP's background removal and save a new upload; the original stays."""
    from PIL import Image, ImageFilter
    path = lib.upload_path(token)
    if not path:
        raise FileNotFoundError(token)
    with Image.open(path) as im:
        img = im.convert("RGB")
    mask = storage.subject_mask(img)
    box = mask.point(lambda v: 255 if v > 128 else 0).getbbox()
    if not box:
        raise ValueError("no person or object stood out from the background")
    if op == "subject":
        pad = max(8, int(0.08 * max(box[2] - box[0], box[3] - box[1])))
        box = (max(0, box[0] - pad), max(0, box[1] - pad), min(img.width, box[2] + pad), min(img.height, box[3] + pad))
        out = img.crop(box)
        target = _new_upload(path, "subject", ".png")
    elif op == "blur":
        radius = float(amount or 0) or max(4.0, max(img.size) / 60)
        back = img.filter(ImageFilter.GaussianBlur(radius))
        out = Image.composite(img, back, mask.filter(ImageFilter.GaussianBlur(2)))
        target = _new_upload(path, "blurred", ".png")
    else:
        raise ValueError(f"unknown picture tool {op!r}")
    out.save(target)
    return probe(os.path.basename(target))


def process_video(token, ops, crop):
    """A turned, mirrored and/or cropped copy of a video, made with ffmpeg; the sound is kept. ops are applied in
    order: "r" a quarter turn clockwise, "m" a left-right flip. crop is {x, y, w, h} in pixels of the turned frame."""
    import subprocess
    path = lib.upload_path(token)
    if not path:
        raise FileNotFoundError(token)
    filters = [{"r": "transpose=1", "m": "hflip"}[o] for o in (ops or []) if o in ("r", "m")]
    if crop:
        even = lambda v: max(2, int(float(v)) // 2 * 2)                  # noqa: E731  (yuv420 needs even sizes)
        w, h = even(crop.get("w")), even(crop.get("h"))
        x, y = max(0, int(float(crop.get("x") or 0))), max(0, int(float(crop.get("y") or 0)))
        filters.append(f"crop={w}:{h}:{x}:{y}")
    if not filters:
        return probe(token)
    target = _new_upload(path, "edited", ".mp4")
    command = ["ffmpeg", "-y", "-v", "error", "-i", path, "-vf", ",".join(filters), "-c:v", "libx264",
               "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", target]
    result = subprocess.run(command, capture_output=True, text=True, timeout=900)
    if result.returncode != 0 or not os.path.exists(target):
        raise ValueError("ffmpeg couldn't edit the video: " + (result.stderr or "").strip()[-300:])
    return probe(os.path.basename(target))
