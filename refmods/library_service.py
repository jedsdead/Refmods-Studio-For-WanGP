"""
The Refmods Library web app's work: listing H3 and Flux mods, what each one
holds, previews, editing, copying, folders, and the jobs that need the model's
VAEs (decompile, strength preview, encoder frames, soundtracks, clean audio,
convert to Flux). The page (refmods/web) only draws; everything happens here.

A mod is named by an id, "h3:<name>" or "flux:<name>", where name is the
folder-relative path the storage modules use ("characters/tanya").
"""

from __future__ import annotations

import gc
import io
import json
import os
import shutil
import threading
import time
import traceback
import uuid

from PIL import Image

from . import core, flux, magi2, storage

AUDIO_LATENTS_PER_SECOND = 40
FPS = 24
THUMB_EDGE = 360
PREVIEW_EDGE = 768
MAX_UPLOAD = 400 * 1024 * 1024


# -- ids and paths ---------------------------------------------------------------

def split_id(mod_id):
    model, _, name = str(mod_id or "").partition(":")
    if model not in ("h3", "flux", "magi2") or not name:
        raise ValueError(f"not a mod id: {mod_id!r}")
    return model, name


def make_id(model, name):
    return f"{model}:{name}"


def mod_file(model, name):
    if model == "magi2":
        return magi2.mod_path(name)
    return flux.mod_path(name) if model == "flux" else storage.mod_path(name) + ".safetensors"


def plugin_root():
    return os.path.dirname(storage.refmods_dir())       # loras/refmods_plugin


def previews_dir(model):
    return os.path.join(plugin_root(), "previews", model)


def preview_file(model, name):
    return os.path.join(previews_dir(model), *name.split("/")) + ".jpg"


def uploads_dir():
    d = os.path.join(plugin_root(), "uploads")
    os.makedirs(d, exist_ok=True)
    return d


def strength_dir(name, create=False):
    d = os.path.join(storage.decompile_dir(name, create=create), "strength")
    if create:
        os.makedirs(d, exist_ok=True)
    return d


def _within(path, root):
    path, root = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(root))
    return path == root or path.startswith(root + os.sep)


# -- reading ---------------------------------------------------------------------

def _h3_header(name):
    """(meta, tensor keys) without loading the tensors."""
    from safetensors import safe_open
    with safe_open(storage.mod_path(name) + ".safetensors", framework="numpy") as f:
        raw = f.metadata() or {}
        keys = list(f.keys())
    return json.loads(raw.get(core.META_KEY) or "null"), keys


def _enc_jpeg(name, index):
    from safetensors import safe_open
    with safe_open(storage.mod_path(name) + ".safetensors", framework="numpy") as f:
        key = f"enc_{int(index)}"
        if key not in f.keys():
            return None
        return bytes(f.get_tensor(key).tobytes())


def _packs_by_mod():
    out = {}
    for pack_name in storage.list_packs():
        pack = storage.read_pack(pack_name) or {}
        for member in pack.get("members") or []:
            out.setdefault(member.get("mod"), []).append(pack_name)
    return out


def _h3_item(name, packs):
    meta, keys = _h3_header(name)
    if meta is None:
        return None
    kind = meta.get("kind", "image")
    latent_h, latent_w = int(meta.get("latent_h", 0)), int(meta.get("latent_w", 0))
    latent_t = int(meta.get("latent_t", 1))
    if kind == "video" and core.is_still_stack("video", latent_t, meta.get("tags"), meta.get("source", "")):
        kind = "image"
    frames = len([k for k in keys if k.startswith("enc_")])
    has_audio = kind == "audio" or bool(meta.get("has_audio")) or core.AUDIO_LATENT_KEY in keys
    if kind == "audio":
        tokens = latent_t * 2
        length = f"{latent_t / AUDIO_LATENTS_PER_SECOND:.1f}s"
    else:
        tokens = (latent_h // 2) * (latent_w // 2) * latent_t + int(meta.get("audio_t", 0)) * 2
        length = (f"{latent_t} picture{'s' if latent_t != 1 else ''}" if kind == "image"
                  else f"{((latent_t - 1) * 4 + 1) / FPS:.1f}s")
    path = storage.mod_path(name) + ".safetensors"
    folder, leaf = (name.rpartition("/")[0], name.rpartition("/")[2])
    return {
        "id": make_id("h3", name), "model": "h3", "name": name, "folder": folder, "leaf": leaf,
        "kind": kind, "mode": meta.get("mode", "?"), "tokens": tokens, "length": length,
        "size_mb": round(os.path.getsize(path) / (1024 * 1024), 2), "mtime": os.path.getmtime(path),
        "concept": meta.get("concept_type") or "generic", "description": meta.get("description") or "",
        "has_audio": has_audio, "frames": frames, "packs": packs.get(name, []),
        "custom_preview": os.path.isfile(preview_file("h3", name)), "usable": True,
        "thumb": bool(frames) or os.path.isfile(preview_file("h3", name)),
        # 1.9: what the Cast tab saved for it, and the settings it's armed with
        "cast": meta.get("cast") if isinstance(meta.get("cast"), dict) else None,
        "defaults": meta.get("defaults") if isinstance(meta.get("defaults"), dict) else None,
    }


def _flux_item(name):
    meta = flux.read_meta(name)
    if meta is None:
        return None
    path = flux.mod_path(name)
    folder, leaf = (name.rpartition("/")[0], name.rpartition("/")[2])
    pictures = int(meta.get("pictures") or 1)
    return {
        "id": make_id("flux", name), "model": "flux", "name": name, "folder": folder, "leaf": leaf,
        "kind": "image", "mode": meta.get("mode", "encode"), "tokens": meta.get("tokens", 0),
        "length": f"{pictures} picture{'s' if pictures != 1 else ''}",
        "size_mb": meta.get("size_mb", 0), "mtime": os.path.getmtime(path),
        "concept": meta.get("concept_type") or "generic", "description": meta.get("description") or "",
        "has_audio": False, "frames": int(meta.get("preview_count") or 0), "packs": [],
        "custom_preview": os.path.isfile(preview_file("flux", name)),
        "usable": bool(meta.get("usable", True)),
        # Older mods without stored previews get one worked out from the latent (see _flux_auto_preview).
        "thumb": bool(meta.get("usable", True)) or os.path.isfile(preview_file("flux", name)),
    }


def _magi2_item(name):
    """2.0: a MAGI-2 mod as the Library lists it."""
    meta = magi2.read_meta(name)
    if meta is None:
        return None
    path = magi2.mod_path(name)
    folder, leaf = (name.rpartition("/")[0], name.rpartition("/")[2])
    pictures = int(meta.get("pictures") or 0)
    voice = float(meta.get("voice_seconds") or 0.0)
    length = [f"{pictures} picture{'s' if pictures != 1 else ''}"] if pictures else []
    length += [f"{voice:.1f}s voice"] if voice else []
    return {
        "id": make_id("magi2", name), "model": "magi2", "name": name, "folder": folder, "leaf": leaf,
        "kind": "image" if pictures else "audio",
        "mode": f"compressed to {meta['size']} px" if meta.get("size") else "full",
        "tokens": int(meta.get("tokens") or 0) + int(meta.get("voice_tokens") or 0),
        "length": " + ".join(length) or "empty", "voice_seconds": voice,
        "size_mb": round(os.path.getsize(path) / (1024 * 1024), 2), "mtime": os.path.getmtime(path),
        "concept": meta.get("concept_type") or "identity", "description": meta.get("description") or "",
        "has_audio": voice > 0, "frames": pictures, "packs": [], "custom_preview": os.path.isfile(preview_file("magi2", name)),
        "usable": bool(meta.get("usable", True)), "thumb": pictures > 0, "cast": None, "defaults": None,
    }


def list_items():
    packs = _packs_by_mod()
    items = []
    for name in storage.list_refmods(recursive=True):
        try:
            item = _h3_item(name, packs)
            if item:
                items.append(item)
        except Exception as exc:                                    # noqa: BLE001
            print(f"[Refmods] Library could not read {name}: {exc!r}")
    for name in flux.list_mods():
        try:
            item = _flux_item(name)
            if item:
                items.append(item)
        except Exception as exc:                                    # noqa: BLE001
            print(f"[Refmods] Library could not read Flux/{name}: {exc!r}")
    for name in magi2.list_mods():
        try:
            item = _magi2_item(name)
            if item:
                items.append(item)
        except Exception as exc:                                    # noqa: BLE001
            print(f"[Refmods] Library could not read MAGI-2/{name}: {exc!r}")
    return items


def folders():
    return {"h3": storage.list_mod_folders(), "flux": flux.list_folders(), "magi2": magi2.list_folders()}


def details(mod_id):
    model, name = split_id(mod_id)
    if model == "magi2":
        meta = magi2.read_meta(name)
        if meta is None:
            raise FileNotFoundError(name)
        item = _magi2_item(name)
        sizes = meta.get("sizes") or []
        facts = [("Model", "MAGI-2 Full"), ("Pictures", str(meta.get("pictures", "?"))),
                 ("Tokens", f"{int(meta.get('tokens') or 0):,}")]
        if meta.get("pictures"):
            facts.append(("Mode", f"compressed, longest side {meta['size']} px" if meta.get("size") else "full reference"))
        if meta.get("voice_seconds"):
            facts.append(("Voice", f"{meta['voice_seconds']:.1f}s, {int(meta.get('voice_tokens') or 0):,} audio tokens "
                                   "(only Refmods Studio reads it, not ComfyUI)"))
        facts.append(("Size", f"{item['size_mb']} MB"))
        if sizes:
            facts.append(("Picture sizes", ", ".join(f"{w}x{h}" for w, h in sizes[:6]) + (" …" if len(sizes) > 6 else "")))
        if meta.get("converted_from"):
            facts.append(("Converted from", f"H3 · {meta['converted_from']}"))
        frames = [{"index": i, "label": f"picture {i + 1}"} for i in range(item["frames"])]
        return {"item": item, "facts": facts, "frames": frames, "tags": [], "outputs": _outputs(model, name),
                "strength": [], "pictures": 0, "audio_seconds": 0}
    if model == "flux":
        meta = flux.read_meta(name)
        if meta is None:
            raise FileNotFoundError(name)
        item = _flux_item(name)
        facts = [("Model", "Flux 2"), ("Pictures", str(meta.get("pictures", "?"))),
                 ("Tokens", f"{int(meta.get('tokens') or 0):,}"), ("Mode", meta.get("mode", "encode")),
                 ("Size", f"{item['size_mb']} MB")]
        if meta.get("converted_from"):
            facts.append(("Converted from", f"H3 · {meta['converted_from']}"))
        if not item["usable"]:
            facts.append(("Warning", "not a Flux 2 latent, so it won't load"))
        facts.append(("Previews", f"{item['frames']} stored, one per source picture" if item["frames"] else
                      "not stored (made before they were), so the Library shows a rough one worked out from the "
                      "latent. Replace preview sets a proper one."))
        frames = [{"index": i, "label": f"picture {i + 1}"} for i in range(item["frames"])]
        return {"item": item, "facts": facts, "frames": frames, "tags": [], "outputs": _outputs(model, name),
                "strength": [], "pictures": 0, "audio_seconds": 0}
    meta, keys = _h3_header(name)
    if meta is None:
        raise FileNotFoundError(name)
    item = _h3_item(name, _packs_by_mod())
    kind = item["kind"]
    latent_h, latent_w = int(meta.get("latent_h", 0)), int(meta.get("latent_w", 0))
    latent_t = int(meta.get("latent_t", 1))
    facts = [("Model", "MiniMax H3"), ("Kind", kind), ("Tokens", f"{item['tokens']:,}")]
    counts = next((c for c in (core.parse_source_counts(t) for t in meta.get("tags") or []) if c), None)
    if counts:
        made = [f"{counts[0]} picture{'s' if counts[0] != 1 else ''}"] if counts[0] else []
        made += [f"{counts[1]} video{'s' if counts[1] != 1 else ''}"] if counts[1] else []
        if made:
            facts.append(("Made from", " and ".join(made)))
    if kind == "audio":
        facts.append(("Audio", item["length"]))
    else:
        px = f"{latent_w * 16}x{latent_h * 16}px"
        mode = core.normalize_mode(meta.get("mode", "training"))
        facts.append(("Mode", f"encode, full detail at {px}" if mode == "encode"
                      else f"training, pooled to {latent_h}x{latent_w} (soft at {px})"))
        facts.append(("Pictures" if kind == "image" else "Video",
                      item["length"] + (" (one merged picture)" if meta.get("source") == "merge" else "")
                      if kind == "image" else f"{latent_t} latent frames, {item['length']}"))
        if meta.get("audio_t"):
            facts.append(("Soundtrack", f"{int(meta['audio_t']) / AUDIO_LATENTS_PER_SECOND:.1f}s"))
        if item["frames"]:
            layout = "one per picture" if meta.get("enc_layout") == core.ENC_LAYOUT_STILLS else "from the clip"
            facts.append(("Encoder frames", f"{item['frames']} stored, {layout}, "
                                            f"long edge {meta.get('enc_max_edge', 512)}px"))
        else:
            facts.append(("Encoder frames", "not stored, so they're decoded every session"))
    facts.append(("Size", f"{item['size_mb']} MB"))
    if meta.get("source"):
        facts.append(("Source", str(meta["source"])))
    times = meta.get("enc_times") or []
    frames = [{"index": i, "label": (f"picture {i + 1}" if meta.get("enc_layout") == core.ENC_LAYOUT_STILLS
                                     else f"{float(times[i]):.1f}s" if i < len(times) else str(i + 1))}
              for i in range(item["frames"])]
    tags = [t for t in meta.get("tags") or [] if core.parse_source_counts(t) is None]
    editable = (kind == "image" and latent_t > 1 and meta.get("source") != "merge")
    audio_t = latent_t if kind == "audio" else int(meta.get("audio_t") or 0)
    return {"item": item, "facts": facts, "frames": frames, "tags": tags, "outputs": _outputs(model, name),
            "strength": _strength_outputs(name), "pictures": latent_t if editable else 0,
            "audio_seconds": round(audio_t / AUDIO_LATENTS_PER_SECOND, 2) if audio_t else 0}


def _outputs(model, name):
    if model != "h3":
        return {"pictures": [], "videos": [], "audios": []}
    pictures, videos, audios = storage.list_decompiled(name)
    rel = lambda p: os.path.basename(p)
    return {"pictures": [rel(p) for p in pictures], "videos": [rel(p) for p in videos],
            "audios": [rel(p) for p in audios]}


def _strength_outputs(name):
    d = strength_dir(name)
    if not os.path.isdir(d):
        return []
    out = []
    for f in sorted(os.listdir(d)):
        if f.startswith("strength_") and f.endswith(".png"):
            out.append({"file": f, "strength": f[len("strength_"):-4]})
    return out


def output_path(mod_id, filename, strength=False):
    model, name = split_id(mod_id)
    base = strength_dir(name) if strength else storage.decompile_dir(name)
    path = os.path.join(base, os.path.basename(filename))
    return path if _within(path, base) and os.path.isfile(path) else None


# -- pictures ------------------------------------------------------------------------

_thumbs = {}
_thumbs_lock = threading.Lock()


def _jpeg(image, edge, quality=88):
    image = image.convert("RGB")
    image.thumbnail((edge, edge), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def _flux_auto_preview(name):
    """A rough preview for a Flux mod made before previews were stored: its first latent turned into RGB without
    the VAE, cached beside the custom previews and redone when the mod changes. The mod file isn't touched."""
    mod = flux.mod_path(name)
    cache = preview_file("flux_auto", name)
    if os.path.isfile(cache) and os.path.getmtime(cache) >= os.path.getmtime(mod):
        return cache
    latents = flux.load_latents(name)
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    flux.latent_preview(latents[0]).save(cache, format="JPEG", quality=90)
    return cache


def thumb(mod_id, big=False):
    model, name = split_id(mod_id)
    custom = preview_file(model, name)
    source = custom if os.path.isfile(custom) else (mod_file(model, name) if model in ("h3", "flux", "magi2") else None)
    if source and model == "flux" and source != custom and os.path.isfile(source):
        if flux.read_preview(name, 0) is None:
            try:
                source = custom = _flux_auto_preview(name)   # read below like a custom preview
            except Exception as exc:                                 # noqa: BLE001
                print(f"[Refmods] no preview for Flux/{name}: {exc!r}")
                return None
    if not source or not os.path.isfile(source):
        return None
    key = (source, os.path.getmtime(source), big)
    with _thumbs_lock:
        if key in _thumbs:
            return _thumbs[key]
    if source == custom:
        data = _jpeg(Image.open(custom), PREVIEW_EDGE if big else THUMB_EDGE)
    else:
        raw = (flux.read_preview(name, 0) if model == "flux" else magi2.read_preview(name, 0) if model == "magi2"
               else _enc_jpeg(name, 0))
        if raw is None:
            return None
        data = (_jpeg(Image.open(io.BytesIO(raw)), PREVIEW_EDGE if big else THUMB_EDGE) if model == "magi2"
                else raw if big else _jpeg(Image.open(io.BytesIO(raw)), THUMB_EDGE))
    with _thumbs_lock:
        if len(_thumbs) > 600:
            _thumbs.clear()
        _thumbs[key] = data
    return data


def voice(mod_id):
    """2.1: a MAGI-2 mod's voice as WAV bytes."""
    model, name = split_id(mod_id)
    return magi2.read_sound(name) if model == "magi2" else None


def frame(mod_id, index):
    model, name = split_id(mod_id)
    if model == "magi2":
        raw = magi2.read_preview(name, index)
        return _jpeg(Image.open(io.BytesIO(raw)), PREVIEW_EDGE) if raw else None
    return _enc_jpeg(name, index) if model == "h3" else flux.read_preview(name, index)


def set_preview(mod_id, data):
    model, name = split_id(mod_id)
    image = Image.open(io.BytesIO(data))
    image.load()
    path = preview_file(model, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(_jpeg(image, PREVIEW_EDGE, 92))
    return {"ok": True, "message": "Preview replaced. The mod itself is unchanged."}


def set_preview_from_output(mod_id, filename, strength=False):
    path = output_path(mod_id, filename, strength)
    if not path:
        raise FileNotFoundError(filename)
    with open(path, "rb") as handle:
        return set_preview(mod_id, handle.read())


def clear_preview(mod_id):
    model, name = split_id(mod_id)
    path = preview_file(model, name)
    if os.path.isfile(path):
        os.remove(path)
    return {"ok": True, "message": "Back to the mod's own first frame."}


# -- editing ---------------------------------------------------------------------------

def _rewrite_h3(name, updates):
    """Change an H3 mod's metadata in place; the latents are copied untouched."""
    from safetensors import safe_open
    from safetensors.torch import load_file, save_file
    path = storage.mod_path(name) + ".safetensors"
    with safe_open(path, framework="numpy") as f:
        raw = dict(f.metadata() or {})
    meta = json.loads(raw.get(core.META_KEY) or "{}")
    meta.update(updates)
    raw[core.META_KEY] = json.dumps(meta)
    loaded = load_file(path, device="cpu")
    tensors = {k: v.clone() for k, v in loaded.items()}
    del loaded
    gc.collect()
    tmp = path + ".tmp"
    save_file(tensors, tmp, metadata=raw)
    os.replace(tmp, path)


def _follow(model, old, new, copy=False):
    """A renamed or copied mod keeps its preview; a renamed one stays in its packs."""
    old_preview, new_preview = preview_file(model, old), preview_file(model, new)
    if os.path.isfile(old_preview):
        os.makedirs(os.path.dirname(new_preview), exist_ok=True)
        (shutil.copy2 if copy else shutil.move)(old_preview, new_preview)
    if copy or model != "h3" or old == new:
        return
    for pack_name in storage.list_packs():
        pack = storage.read_pack(pack_name) or {}
        members = pack.get("members") or []
        if any(m.get("mod") == old for m in members):
            for m in members:
                if m.get("mod") == old:
                    m["mod"] = new
            storage.write_pack(pack)


def save(mod_id, new_name=None, description=None, concept=None):
    model, name = split_id(mod_id)
    typed = str(new_name or "").strip().replace("\\", "/")
    final = name
    if model == "magi2":
        final = magi2.rename_and_update(name, new_name=("/" + typed.lstrip("/")) if typed and typed != name else None,
                                        description=description, concept=concept)
    elif model == "flux":
        if typed and typed != name:
            final = flux.rename_and_update(name, new_name="/" + typed.lstrip("/"), description=description)
        elif description is not None:
            final = flux.rename_and_update(name, description=description)
        if concept:
            flux._rewrite(final, final, {"concept_type": concept})
    else:
        typed = typed.strip("/")
        if typed and typed != name:
            folder, _, leaf = typed.rpartition("/")
            if folder:
                storage.create_mod_folder(folder)
            final = storage.rename_and_update_mod(name, new_name=leaf, new_description=description,
                                                  new_folder=folder)
        elif description is not None:
            final = storage.rename_and_update_mod(name, new_description=description)
        if concept:
            _rewrite_h3(final, {"concept_type": concept})
    _follow(model, name, final)
    return {"ok": True, "id": make_id(model, final),
            "message": f"Saved as '{final}'." if final != name else "Saved."}


def copy(mod_id):
    model, name = split_id(mod_id)
    if model == "magi2":
        target = magi2.copy_mod(name)
    elif model == "flux":
        target = flux.free_name(name)
        shutil.copy2(flux.mod_path(name), flux.mod_path(target))
        flux._rewrite(target, target, {"name": target.split("/")[-1]})
    else:
        target = storage.free_mod_name(name, "_copy")
        shutil.copy2(storage.mod_path(name) + ".safetensors", storage.mod_path(target) + ".safetensors")
        _rewrite_h3(target, {"name": target.split("/")[-1]})
    _follow(model, name, target, copy=True)
    return {"ok": True, "id": make_id(model, target), "message": f"Copied to '{target}'."}


def delete(ids):
    gone, missing = [], []
    for mod_id in ids:
        model, name = split_id(mod_id)
        ok = (flux.delete_mod(name) if model == "flux" else magi2.delete_mod(name) if model == "magi2"
              else storage.delete_refmod(name))
        (gone if ok else missing).append(name)
        for preview in (preview_file(model, name), preview_file("flux_auto", name) if model == "flux" else ""):
            if ok and preview and os.path.isfile(preview):
                os.remove(preview)
    message = f"Deleted {len(gone)} mod(s)." if gone else "Nothing deleted."
    if missing:
        message += " Not found: " + ", ".join(missing)
    return {"ok": bool(gone), "message": message}


def move(ids, destination):
    model, _, sub = str(destination or "h3").partition("/")
    model = model if model in ("flux", "magi2") else "h3"
    same = [split_id(i)[1] for i in ids if split_id(i)[0] == model]
    other = [split_id(i)[1] for i in ids if split_id(i)[0] != model]
    moved, skipped = (flux.move_mods(same, sub) if model == "flux" else magi2.move_mods(same, sub) if model == "magi2"
                      else storage.move_mods(same, sub))
    for entry in moved:
        old, new = (entry if isinstance(entry, (list, tuple)) else (entry, None))
        if new:
            _follow(model, old, new)
    where = {"flux": "Flux", "magi2": "MAGI-2"}.get(model, "H3") + (f"/{sub}" if sub else "")
    parts = [f"Moved {len(moved)} mod(s) to {where}."] if moved else []
    if other:
        parts.append("H3, Flux and MAGI-2 mods stay in their own folders: " + ", ".join(other) + ".")
    if skipped:
        parts.append("Skipped: " + "; ".join(f"{n} ({why})" for n, why in skipped))
    return {"ok": bool(moved), "message": " ".join(parts) or "Nothing to do."}


def create_folder(model, path):
    made = (flux.create_folder(path) if model == "flux" else magi2.create_folder(path) if model == "magi2"
            else storage.create_mod_folder(path))
    return {"ok": True, "message": f"Created {({'flux': 'Flux', 'magi2': 'MAGI-2'}).get(model, 'H3')}/{made}."}


def delete_folder(model, path):
    gone = (flux.delete_folder(path) if model == "flux" else magi2.delete_folder(path) if model == "magi2"
            else storage.delete_mod_folder(path))
    return {"ok": bool(gone), "message": f"Deleted the folder {path}." if gone else "Nothing to do."}


def reclassify():
    fixed, checked = storage.reclassify_all_mods()
    return {"ok": True, "message": f"Checked {checked} mod(s), fixed {fixed}." if fixed
            else f"Checked {checked} mod(s); all were already right."}


def prompt_hint(ids):
    metas = []
    for mod_id in ids:
        model, name = split_id(mod_id)
        meta = (flux.read_meta(name) if model == "flux" else magi2.read_meta(name) if model == "magi2"
                else storage.read_refmod_meta(storage.mod_path(name)))
        if meta:
            metas.append(meta)
    return {"text": core.build_prompt_hint(metas) or ""}


def save_upload(filename, data):
    if len(data) > MAX_UPLOAD:
        raise ValueError("the file is too large")
    safe = "".join(c for c in os.path.basename(str(filename or "file")) if c.isalnum() or c in "._- ")[-80:] or "file"
    path = os.path.join(uploads_dir(), f"{uuid.uuid4().hex[:8]}_{safe}")
    with open(path, "wb") as handle:
        handle.write(data)
    return path


def upload_path(token):
    path = os.path.join(uploads_dir(), os.path.basename(str(token or "")))
    return path if os.path.isfile(path) else None


# -- packs ---------------------------------------------------------------------------------

PACK_FIELDS = ("mod", "role", "strength", "on", "as_video", "send_as", "use_audio", "label", "audio_label",
               "parts", "sheet", "influence_pct", "clean")
CHARACTER_FIELDS = ("kind", "name", "gender", "age", "ethnicity", "height", "build", "hairstyle", "haircolor",
                    "eyecolor", "clothing", "details", "accent")


# -- 1.9: a mod's cast and its own settings, kept in the mod's file -------------------------------------------

CAST_KINDS = ("Character", "Location", "Prop", "Style")
CAST_PARTS = ("face", "hair", "skin", "body type", "clothing", "movement")
DEFAULT_FIELDS = ("send_as", "strength", "influence_pct", "use_audio", "clean")


def clean_cast(cast):
    """A cast as it's saved: the kind, the character's details, what the mod provides, a reference sheet or not."""
    cast = dict(cast or {})
    out = {k: str(cast.get(k) or "").strip() for k in CHARACTER_FIELDS if k != "kind" and str(cast.get(k) or "").strip()}
    out["kind"] = cast.get("kind") if cast.get("kind") in CAST_KINDS else "Character"
    parts = [p for p in cast.get("parts") or [] if p in CAST_PARTS]
    if parts:
        out["parts"] = parts
    out["sheet"] = bool(cast.get("sheet"))
    return out


def save_cast(mod_id, cast):
    model, name = split_id(mod_id)
    if model != "h3":
        raise ValueError("a cast goes on MiniMax H3 mods")
    if not os.path.isfile(mod_file(model, name)):
        raise FileNotFoundError(name)
    value = clean_cast(cast) if cast else None
    _rewrite_h3(name, {"cast": value})
    return {"ok": True, "id": mod_id, "cast": value,
            "message": f"Saved the cast for {name}." if value else f"Cleared the cast for {name}."}


def clean_defaults(values):
    """The settings a mod is armed with: Send as, strength, Influence, its sound, Remove background."""
    values = dict(values or {})
    out = {}
    if values.get("send_as") in ("pictures", "sheet", "video", "group"):
        out["send_as"] = values["send_as"]
    try:
        out["strength"] = round(max(0.0, min(2.0, float(values["strength"]))), 2)
    except (KeyError, TypeError, ValueError):
        pass
    try:
        influence = round(max(0.0, min(100.0, float(values["influence_pct"]))))
        if influence < 100:
            out["influence_pct"] = influence
    except (KeyError, TypeError, ValueError):
        pass
    if "use_audio" in values:
        out["use_audio"] = values.get("use_audio") is not False
    if values.get("clean"):
        out["clean"] = True
    return out


def save_defaults(mod_id, values):
    model, name = split_id(mod_id)
    if model != "h3":
        raise ValueError("saved settings are for MiniMax H3 mods")
    if not os.path.isfile(mod_file(model, name)):
        raise FileNotFoundError(name)
    value = clean_defaults(values) if values else None
    _rewrite_h3(name, {"defaults": value or None})
    return {"ok": True, "id": mod_id, "defaults": value or None,
            "message": (f"{name} now arms with these settings." if value else f"{name} arms with the usual settings again.")}


def cast_preview(payload):
    """The lines a subject writes, numbered as if it were the only thing armed: for a pack (as edited, saved or not)
    or for one mod with a cast (as edited)."""
    from . import cast as cast_mod
    payload = dict(payload or {})
    if isinstance(payload.get("pack"), dict):
        pack = payload["pack"]
        members = [m for m in pack.get("members") or [] if isinstance(m, dict) and m.get("mod") and m.get("on", True) is not False]
        rows = [dict(_clean_member(m), strength=float(m.get("strength", 1.0) or 1.0)) for m in members]
        armed = [{"name": pack.get("name") or "pack", "kind": pack.get("kind") or "mixed", "influence": 100, "_live": True,
                  "subject": pack.get("subject_name") or "", "meta": pack.get("subject") if isinstance(pack.get("subject"), dict) else {},
                  "members": [{"mod": m["mod"], "role": m.get("role") or "generic", "parts": m.get("parts"),
                               "sheet": m.get("sheet")} for m in members]}]
        parts = cast_mod.sections_for({"rows": rows}, armed)
    else:
        model, name = split_id(payload.get("id") or "")
        if model != "h3":
            return {"ok": False, "message": "Pick a MiniMax H3 mod."}
        row = {"mod": name, "strength": 1.0, "_cast": clean_cast(payload.get("cast") or {})}
        row.update(clean_defaults(payload.get("defaults") or {}))
        row["as_video"] = row.get("send_as") == "video"
        parts = cast_mod.sections_for({"rows": [row]}, [])
    if not parts:
        return {"ok": True, "text": "", "message": "Nothing here becomes a subject yet."}
    return {"ok": True, "text": cast_mod.text(parts)}


def packs():
    out = []
    for name in storage.list_packs():
        pack = storage.read_pack(name)
        if pack:
            out.append(pack)
    return {"packs": out, "roles": list(storage.PACK_ROLES), "kinds": list(storage.PACK_KINDS)}


def _clean_member(m):
    m = {k: v for k, v in dict(m).items() if k in PACK_FIELDS}
    m["mod"] = str(m.get("mod") or "").strip()
    try:
        m["strength"] = max(0.0, min(2.0, float(m.get("strength", 1.0))))
    except (TypeError, ValueError):
        m["strength"] = 1.0
    send_as = m.pop("send_as", None) or ("video" if m.get("as_video") else "pictures")
    m["as_video"] = send_as == "video"
    if send_as in ("sheet", "group"):
        m["send_as"] = send_as
    m["use_audio"] = m.get("use_audio", True) is not False
    try:   # 1.1: Influence, 0..100; 100 (the model's default) isn't stored
        influence = round(max(0.0, min(100.0, float(m.get("influence_pct", 100)))))
    except (TypeError, ValueError):
        influence = 100
    m.pop("influence_pct", None)
    if influence < 100:
        m["influence_pct"] = influence
    if m.get("on", True) is not False:
        m.pop("on", None)
    else:
        m["on"] = False
    if m.get("role") not in storage.PACK_ROLES:
        m.pop("role", None)
    return m


def save_pack(pack, old_name=None):
    pack = dict(pack or {})
    name = str(pack.get("name") or "").strip()
    if not name:
        raise ValueError("give the pack a name")
    storage._pack_file(name)                       # refuses a name that sanitizes to nothing
    members = [_clean_member(m) for m in pack.get("members") or [] if str(m.get("mod") or "").strip()]
    if old_name and old_name != name and storage.read_pack(name):
        raise ValueError(f"a pack called '{name}' already exists")
    old = storage.read_pack(old_name or name) or {}
    data = {**old, "name": name, "kind": pack.get("kind") if pack.get("kind") in storage.PACK_KINDS else "mixed",
            "subject_name": str(pack.get("subject_name") or "").strip(),
            "description": str(pack.get("description") or "").strip(), "members": members}
    if isinstance(pack.get("subject"), dict):
        character = {k: str(v).strip() for k, v in pack["subject"].items() if k in CHARACTER_FIELDS and str(v or "").strip()}
        if character:
            data["subject"] = character
        else:
            data.pop("subject", None)
    data.pop("from_preset", None)
    storage.write_pack(data)
    if old_name and old_name != name:
        storage.delete_pack(old_name)
    return {"ok": True, "name": name, "message": f"Saved the pack '{name}' ({len(members)} mod(s))."}


def delete_pack(name):
    ok = storage.delete_pack(name)
    return {"ok": ok, "message": f"Deleted the pack '{name}'." if ok else "No such pack."}


def add_to_pack(name, ids, new=False, kind="mixed"):
    name = str(name or "").strip()
    if not name:
        raise ValueError("give the pack a name")
    mods = [split_id(i)[1] for i in ids if split_id(i)[0] == "h3"]
    if not mods:
        raise ValueError("packs hold MiniMax H3 mods; pick at least one")
    pack = storage.read_pack(name)
    if new and pack:
        raise ValueError(f"a pack called '{name}' already exists")
    pack = pack or {"name": name, "kind": kind, "members": []}
    have = {m.get("mod") for m in pack["members"]}
    added = [m for m in mods if m not in have]
    pack["members"] = list(pack["members"]) + [{"mod": m, "strength": 1.0, "role": storage.mod_concept(m)}
                                               for m in added]
    storage.write_pack(pack)
    return {"ok": True, "name": name,
            "message": f"Added {len(added)} mod(s) to the pack '{name}'." if added else "They're already in it."}


# -- edits that need no model: they cut the stored latents ------------------------------------

def _save_mod(mod, name):
    gc.collect()
    final = storage.mod_path(name)
    tmp = final + "__saving"
    mod.save(tmp)
    os.replace(tmp + ".safetensors", final + ".safetensors")


def _edit_target(name, as_copy, suffix):
    if not as_copy:
        return name
    return storage.free_mod_name(name, suffix)


def edit_pictures(mod_id, keep, as_copy=True):
    """Keep some of a picture mod's pictures, in a new order. Each picture is its own
    latent frame, so nothing is encoded again."""
    model, name = split_id(mod_id)
    if model != "h3":
        raise ValueError("only MiniMax H3 mods can be edited here")
    mod = storage.load_refmod(name)
    total = int(mod.latent.shape[2])
    if mod.kind == "audio" or not (mod.kind == "image" or mod.still_stack()) or total < 2:
        raise ValueError("this mod has no separate pictures to edit")
    keep = [int(i) for i in keep or [] if 0 <= int(i) < total]
    if not keep:
        raise ValueError("keep at least one picture")
    if keep == list(range(total)):
        return {"ok": True, "id": mod_id, "message": "Nothing changed."}
    mod.latent = mod.latent[:, :, keep].contiguous()
    mod.latent_t = len(keep)
    note = ""
    if mod.enc_frames is not None and int(mod.enc_frames.shape[0]) == total:
        mod.enc_frames = mod.enc_frames[keep].contiguous()
        mod.enc_times = [float(i) for i in range(len(keep))]
    elif mod.enc_frames is not None:
        mod.enc_frames, mod.enc_times = None, []
        note = " Its encoder frames didn't match the pictures, so they were left out; store them again."
    mod.tags = [t for t in mod.tags or [] if core.parse_source_counts(t) is None] + ["edited pictures"]
    target = _edit_target(name, as_copy, "_edit")
    if target != name:
        mod.name = target.split("/")[-1]
    _save_mod(mod, target)
    if target != name:
        _follow("h3", name, target, copy=True)
    return {"ok": True, "id": make_id("h3", target),
            "message": f"Kept {len(keep)} of {total} pictures" + (f", saved as '{target}'." if target != name else ".") + note}


def trim_audio(mod_id, start, end, as_copy=True, remove=False):
    """Trim a voice or soundtrack, or remove a soundtrack. The audio latent is cut, not re-encoded."""
    model, name = split_id(mod_id)
    if model != "h3":
        raise ValueError("only MiniMax H3 mods have sound")
    mod = storage.load_refmod(name)
    latent = mod.latent if mod.kind == "audio" else mod.audio_latent
    if latent is None:
        raise ValueError("this mod has no sound")
    target = _edit_target(name, as_copy, "_edit")
    if remove:
        if mod.kind == "audio":
            raise ValueError("an audio mod is all sound; delete it instead")
        mod.audio_latent, mod.audio_t = None, 0
        message = "Soundtrack removed"
    else:
        total = int(latent.shape[-1])
        a = max(0, int(round(float(start or 0) * AUDIO_LATENTS_PER_SECOND)))
        b = min(total, int(round(float(end if end is not None else total / AUDIO_LATENTS_PER_SECOND)
                                 * AUDIO_LATENTS_PER_SECOND)))
        if b - a < 2 * AUDIO_LATENTS_PER_SECOND:
            raise ValueError("keep at least 2 seconds; H3 refuses shorter audio")
        if a == 0 and b == total:
            return {"ok": True, "id": mod_id, "message": "Nothing changed."}
        cut = latent[..., a:b].contiguous()
        if mod.kind == "audio":
            mod.latent, mod.latent_t = cut, int(cut.shape[-1])
        else:
            mod.audio_latent, mod.audio_t = cut, int(cut.shape[-1])
        message = f"Kept {a / AUDIO_LATENTS_PER_SECOND:.1f}s to {b / AUDIO_LATENTS_PER_SECOND:.1f}s"
    if target != name:
        mod.name = target.split("/")[-1]
    _save_mod(mod, target)
    if target != name:
        _follow("h3", name, target, copy=True)
    else:
        for f in ("audio.wav", "soundtrack.wav"):            # the old decode no longer matches
            path = os.path.join(storage.decompile_dir(name), f)
            if os.path.isfile(path):
                os.remove(path)
    return {"ok": True, "id": make_id("h3", target),
            "message": message + (f", saved as '{target}'." if target != name else ".")}


# -- jobs (they need the model's VAEs, so they run as WanGP tasks) ----------------------

class Jobs:
    def __init__(self, plugin):
        self.plugin = plugin
        self.jobs = {}
        self.lock = threading.Lock()
        self.queue_lock = threading.Lock()     # one at a time: each loads a model

    def session(self):
        return getattr(self.plugin, "_wangp_session", None)

    def start(self, op, payload):
        job_id = uuid.uuid4().hex[:10]
        record = {"id": job_id, "op": op, "state": "waiting", "lines": [], "message": "",
                  "started": time.time(), "ids": list(payload.get("ids") or [])}
        with self.lock:
            self.jobs[job_id] = record
            for old in [k for k, v in self.jobs.items() if v["state"] in ("done", "error")
                        and time.time() - v["started"] > 3600]:
                self.jobs.pop(old, None)
        threading.Thread(target=self._run, args=(record, op, dict(payload)), daemon=True).start()
        return job_id

    def status(self, job_id):
        with self.lock:
            record = self.jobs.get(job_id)
            return dict(record, lines=list(record["lines"][-30:])) if record else {"state": "missing"}

    def active(self):
        with self.lock:
            return [dict(r, lines=list(r["lines"][-3:])) for r in self.jobs.values()
                    if r["state"] in ("waiting", "running") or time.time() - r["started"] < 20]

    def _say(self, record, line):
        with self.lock:
            record["lines"].append(str(line))
            record["message"] = str(line)

    def _task(self, record, model_type, spec):
        from .patches import EXTRACT_WRAPPER_KEY, SETTING_GENERATE
        session = self.session()
        if session is None:
            raise RuntimeError("open the Refmods tab once first, so WanGP hands the plugin its session")
        if not model_type:
            raise RuntimeError("pick a MiniMax H3 model at the top first")
        job = self

        class Callbacks:
            def on_status(self, message):
                if message:
                    job._say(record, message)

            def on_error(self, message):
                job._say(record, f"error: {message}")

            def on_progress(self, update):
                pass

        self.plugin._submit(session, model_type,
                            {"video_length": 107,
                             "custom_settings": {SETTING_GENERATE: json.dumps({EXTRACT_WRAPPER_KEY: spec})}},
                            Callbacks())

    def _run(self, record, op, payload):
        with self.queue_lock:
            with self.lock:
                record["state"] = "running"
            try:
                names = [split_id(i)[1] for i in payload.get("ids") or [] if split_id(i)[0] == "h3"]
                model_type = payload.get("model")
                if op == "decompile":
                    for name in names:
                        self._task(record, model_type, {"op": "decompile", "name": name})
                elif op == "strength":
                    strengths = [max(0.05, min(2.0, float(s))) for s in payload.get("strengths") or [0.5, 1.0, 1.5]]
                    for name in names:
                        self._task(record, model_type, {"op": "strength_preview", "name": name,
                                                        "strengths": strengths})
                elif op == "store_frames":
                    self._task(record, model_type, {"op": "store_frames", "names": names,
                                                    "all_missing": bool(payload.get("all_missing")),
                                                    "refresh": bool(payload.get("refresh"))})
                elif op == "soundtrack":
                    remove = bool(payload.get("remove"))
                    path = None if remove else upload_path(payload.get("upload"))
                    if not remove and not path:
                        raise RuntimeError("upload an audio or video file first")
                    self._task(record, model_type, {"op": "attach_audio", "names": names, "audio_path": path,
                                                    "seconds": float(payload.get("seconds") or 6.0),
                                                    "remove": remove,
                                                    "clean": bool(payload.get("clean")) and not remove})
                elif op == "clean_audio":
                    self._task(record, model_type, {"op": "clean_audio", "names": names,
                                                    "as_copy": bool(payload.get("as_copy", True))})
                elif op == "convert":
                    self._convert(record, model_type, names, payload)
                elif op == "to_magi2":   # 2.0
                    try:
                        self._to_magi2(record, model_type, names, payload)
                    finally:
                        magi2.release_encoder()
                elif op == "create":
                    self._create(record, payload)
                else:
                    raise RuntimeError(f"unknown job {op!r}")
                with self.lock:
                    record["state"] = "done"
                    if not record["message"]:
                        record["message"] = "Finished."
            except Exception as exc:                                  # noqa: BLE001
                traceback.print_exc()
                with self.lock:
                    record["state"] = "error"
                    record["message"] = f"Failed: {exc}"
                    record["lines"].append(record["message"])

    def _create(self, record, payload):
        """Create page: one extraction task per mod to make."""
        from . import create_service, flux_ui
        made, failed = [], []
        for family, model, spec in create_service.plan(payload.get("form") or {}, payload.get("sources") or []):
            if family == "magi2":   # 2.0: only the Wan 2.2 VAE (2.1: and MAGI-2's audio codec), no WanGP task
                try:
                    made.append("magi2:" + self._magi2_create(record, spec))
                except Exception as exc:                          # noqa: BLE001
                    traceback.print_exc()
                    self._say(record, f"'{spec['name']}': {exc}")
                    failed.append(f"magi2:{spec['name']}")
                finally:
                    magi2.release_encoder()
                continue
            if not model:
                raise RuntimeError("pick a " + ("Flux" if family == "flux" else "MiniMax H3") + " model first")
            if family == "flux":
                ok, message = flux_ui.submit_extract(self.plugin, self.session(), model, spec)
                self._say(record, message)
                (made if ok else failed).append(f"flux:{spec['name']}")
                continue
            before = len(record["lines"])
            self._task(record, model, spec)
            lines = record["lines"][before:]
            refused = [l for l in lines if "refused" in l.lower()]
            if refused:
                failed.append(f"h3:{spec['name']}")
                self._say(record, refused[-1])
            elif spec.get("save", True):
                made.append(f"h3:{spec['name']}")
        with self.lock:
            record["made"] = made
        names = ", ".join(m.split(":", 1)[1] for m in made)
        if made:
            self._say(record, f"Made {len(made)} mod(s): {names}." + (f" {len(failed)} failed." if failed else ""))
        elif payload.get("form", {}).get("save", True) is False:
            self._say(record, "Test run finished; nothing was saved.")
        else:
            raise RuntimeError(record["message"] or "nothing was made; see the console")

    def _magi2_create(self, record, spec):
        """2.0: a MAGI-2 mod from the Create page's pictures and videos (a video gives pictures at its rate);
        2.1: and a voice, from an audio file or a video's own sound."""
        from .order_ui import apply_order
        images = [p for p in spec.get("images") or [] if p and os.path.isfile(p)]
        videos = [p for p in spec.get("videos") or [] if p and os.path.isfile(p)]
        pictures = []
        for kind, path in apply_order(spec.get("order"), images, videos):
            if kind == "img":
                with Image.open(path) as picture:
                    pictures.append(picture.convert("RGB"))
            else:
                pictures += flux._video_pictures(path, spec.get("pictures_per_second") or 1.0,
                                                 lambda message: self._say(record, message))
        voice = None
        if spec.get("voice_path"):
            voice = (spec["voice_path"], float(spec.get("voice_start") or 0.0), float(spec.get("voice_seconds") or 0.0))
        return magi2.create(spec["name"], pictures, int(spec.get("size") or 0), spec.get("description") or "",
                            spec.get("concept_type") or "identity", status=lambda message: self._say(record, message),
                            voice=voice)

    def _to_magi2(self, record, model_type, names, payload):
        """2.0, Convert to MAGI-2: an H3 mod's pictures (its stored encoder frames, or decoded with the H3 model when
        it has none) encoded with the Wan 2.2 VAE. 2.1: its soundtrack, or an audio mod's sound, comes too, decoded
        with the H3 model and encoded with MAGI-2's audio codec (the first 30 seconds). The H3 mod stays."""
        size = int(payload.get("size") or 0)
        with_voice = payload.get("voice", True) is not False
        for name in names:
            meta = storage.read_refmod_meta(storage.mod_path(name)) or {}
            item = _h3_item(name, {}) or {}
            visual, sound = item.get("kind") != "audio", with_voice and bool(item.get("has_audio") or item.get("kind") == "audio")
            pictures = []
            for i in range(int(item.get("frames") or 0) if visual else 0):
                raw = _enc_jpeg(name, i)
                if raw:
                    pictures.append(Image.open(io.BytesIO(raw)).convert("RGB"))
            decoded = None
            if (visual and not pictures) or sound:
                if not model_type:
                    self._say(record, f"'{name}': pick a MiniMax H3 model to decode it")
                    continue
                self._task(record, model_type, {"op": "decompile", "name": name})
                decoded = storage.list_decompiled(name)
            if visual and not pictures:
                for path in decoded[0]:
                    with Image.open(path) as picture:
                        pictures.append(picture.convert("RGB"))
            voice = (decoded[2][0], 0.0, 0.0) if sound and decoded and decoded[2] else None
            if sound and not voice:
                self._say(record, f"'{name}': could not decode its sound, so it's converted without a voice")
            if not pictures and not voice:
                self._say(record, f"'{name}': could not get its pictures")
                continue
            try:
                target = magi2.create(name, pictures, size, meta.get("description") or "",
                                      meta.get("concept_type") or "identity", converted_from=name,
                                      status=lambda message: self._say(record, message), voice=voice)
            except ValueError as exc:
                if not (voice and pictures):
                    raise
                self._say(record, f"'{name}': its sound can't be a voice ({exc}), so it's converted without one")
                target = magi2.create(name, pictures, size, meta.get("description") or "",
                                      meta.get("concept_type") or "identity", converted_from=name,
                                      status=lambda message: self._say(record, message))
            self._say(record, f"'{name}' -> MAGI-2/{target}")

    def _convert(self, record, model_type, names, payload):
        from . import flux_ui
        flux_model = payload.get("flux_model")
        if not flux_model:
            raise RuntimeError("pick a Flux model for Convert")
        decoded = []
        for name in names:                       # every decode first, so each model loads once
            self._task(record, model_type, {"op": "decompile", "name": name})
            pictures = storage.list_decompiled(name)[0]
            if pictures:
                decoded.append((name, pictures))
            else:
                self._say(record, f"'{name}': could not decode it")
        for name, pictures in decoded:
            meta = storage.read_refmod_meta(storage.mod_path(name)) or {}
            target = flux.free_name(name)
            ok, message = flux_ui.submit_extract(
                self.plugin, self.session(), flux_model,
                {"name": target, "images": pictures, "budget": int(payload.get("budget") or flux.DEFAULT_BUDGET),
                 "layout": payload.get("layout") or flux.LAYOUT_SEPARATE,
                 "concept_type": meta.get("concept_type") or "identity",
                 "description": meta.get("description") or "", "converted_from": name})
            self._say(record, f"'{name}' -> Flux/{target}: {message}" if ok else f"'{name}': {message}")
