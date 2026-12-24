"""
1.7.1: the Prompt Builder's "Send to Video Editor": hands the prompt, the armed mods and the Generator page's own
reference pictures and audio to the Video Editor plugin (wan2gp-video-editor), which adds them to its timeline as a
block (a planned shot). Nothing is generated here. Works only while the editor is loaded (import video_editor_inbox).
"""

from __future__ import annotations

import importlib
import json
import os
import shutil
import sys
import time
import uuid

from .studio_service import data_dir

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")


def inbox():
    """The Video Editor's inbox module, or None when the editor isn't loaded."""
    module = sys.modules.get("video_editor_inbox")
    if module is not None:
        return module
    try:
        return importlib.import_module("video_editor_inbox")
    except Exception:                                  # noqa: BLE001
        return None


def available() -> dict:
    module = inbox()
    return {"available": module is not None and callable(getattr(module, "send_block", None)),
            "refmods": module is not None and callable(getattr(module, "send_refmods", None))}


def _items(value):
    if value is None or value == "":
        return []
    return list(value) if isinstance(value, (list, tuple)) else [value]


def _keep(item, folder, kind):
    """A file that stays: anything in a temporary folder (Gradio's uploads) is copied into the builder's own data
    folder; an image held in memory is saved there. Returns the path, or None."""
    if isinstance(item, dict):
        item = item.get("path") or item.get("name") or item.get("image")
    try:
        if hasattr(item, "save") and not isinstance(item, (str, bytes, os.PathLike)):   # a PIL image
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, f"{kind}_{uuid.uuid4().hex[:8]}.png")
            item.convert("RGB").save(path)
            return path
        path = os.fspath(item) if item is not None else ""
    except Exception:                                  # noqa: BLE001
        return None
    if not path or not os.path.isfile(path):
        return None
    import tempfile
    temp = os.path.normcase(os.path.abspath(tempfile.gettempdir()))
    full = os.path.normcase(os.path.abspath(path))
    if not (full.startswith(temp + os.sep) or "gradio" in full.replace("\\", "/").split("/")):
        return os.path.abspath(path)
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, f"{kind}_{uuid.uuid4().hex[:6]}_{os.path.basename(path)}")
    shutil.copy2(path, target)
    return target


def _sources(settings):
    """The Generator page's own reference pictures and audio references, as lasting file paths."""
    folder = str(data_dir() / "editor_sends" / time.strftime("%Y%m%d-%H%M%S"))
    vpt = str(settings.get("video_prompt_type") or "")
    apt = str(settings.get("audio_prompt_type") or "")
    pictures = []
    if "I" in vpt:
        pictures = [p for p in (_keep(x, folder, "ref") for x in _items(settings.get("image_refs"))) if p]
    audio = []
    if "S" not in apt:   # a kept soundtrack isn't a voice / audio reference
        for letter, key in (("A", "audio_guide"), ("B", "audio_guide2"), ("D", "audio_guide3")):
            if letter in apt:
                audio += [p for p in (_keep(x, folder, "audio") for x in _items(settings.get(key))) if p]
    return pictures, audio[:3]


def _armed(host):
    """The armed mods as an h3_refmod_state value (what the Refmods panel keeps), or None."""
    with host._lock:
        state = host.state
    raw = (state or {}).get("_h3refmod_selection") if isinstance(state, dict) else None
    if not raw:
        return None
    try:
        payload = json.loads(raw) if isinstance(raw, str) else dict(raw)
    except Exception:                                  # noqa: BLE001
        return None
    payload["rows"] = [r for r in payload.get("rows") or [] if isinstance(r, dict) and r.get("mod") and r.get("on", True) is not False]
    return json.dumps(payload) if payload["rows"] else None


def send(host, prompt, seconds=None, name=None, mods_only=False) -> dict:
    module = inbox()
    if module is None:
        return {"ok": False, "message": "The Video Editor isn't loaded."}
    refmods = _armed(host)
    if mods_only:
        if refmods is None:
            return {"ok": False, "message": "No mods are armed."}
        try:
            ok = bool(module.send_refmods(refmods))
        except Exception as exc:                       # noqa: BLE001
            return {"ok": False, "message": f"The Video Editor didn't take the mods: {exc}"}
        count = len(json.loads(refmods)["rows"])
        return {"ok": ok, "message": (f"Sent {count} armed mod{'s' if count != 1 else ''} to the Video Editor's "
                                      "Generate page." if ok else "The Video Editor didn't take the mods.")}
    prompt = str(prompt or "").strip()
    if not prompt:
        return {"ok": False, "message": "There's no prompt to send yet."}
    with host._lock:
        settings = dict(host.settings)
    pictures, audio = _sources(settings)
    try:
        ok = bool(module.send_block(prompt, seconds=seconds or None, name=(name or None), refmods=refmods,
                                    references=pictures, audio=audio))
    except Exception as exc:                           # noqa: BLE001
        return {"ok": False, "message": f"The Video Editor didn't take the block: {exc}"}
    if not ok:
        return {"ok": False, "message": "The Video Editor didn't take the block."}
    bits = []
    if refmods:
        n = len(json.loads(refmods)["rows"])
        bits.append(f"{n} mod{'s' if n != 1 else ''}")
    if pictures:
        bits.append(f"{len(pictures)} picture{'s' if len(pictures) != 1 else ''}")
    if audio:
        bits.append(f"{len(audio)} audio")
    return {"ok": True, "message": "Sent to the Video Editor as a block" + (f" with {', '.join(bits)}" if bits else "")
                                   + ". Generate it there."}
