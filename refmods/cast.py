"""
1.9: the armed mods' cast, written as the prompt's subject_definitions, summary and retention_analysis.

A mod's cast is saved with it (the Cast tab): what it is (Character, Location, Prop or Style), the character's
details, what each mod provides and whether it's a reference sheet. An armed pack is one subject; a loose mod is its
own. The lines are written when they're asked for, from those details and the labels the mods get right then
(after the Generator form's own references, in arming order, Auto or picked), in the H3 guide's wording, by the same
code the Prompt Builder uses. Speaker IDs are left out: they follow who speaks first, which changes per prompt.
"""

from __future__ import annotations

import json
import threading
import time

MEDIA_KEYS = ("image_start", "image_end", "image_refs", "video_source", "video_guide", "video_guide2",
              "video_guide3", "audio_guide", "audio_guide2", "audio_guide3", "image_prompt_type",
              "video_prompt_type", "audio_prompt_type")
SECTIONS = ("subject_definitions", "summary", "retention_analysis")

# The last cast worked out for a session (the Arm page's), for Deepy, which has no session of its own.
_LAST = {"sections": None, "at": 0.0}
_LOCK = threading.Lock()


def _core():
    from ..builder import studio_core
    return studio_core


def _wgp():
    from .patches import _wgp_modules
    modules = _wgp_modules()
    return modules[0] if modules else None


def _model(state):
    """(the form's settings, the model as the Prompt Builder describes it) for this session."""
    from .patches import is_minimax_h3_ref2va
    wgp = _wgp()
    if wgp is None or not isinstance(state, dict):
        return {}, {"ref2va": True, "h3": True, "image_cap": 0}
    try:
        model_type = wgp.get_state_model_type(state)
    except Exception:                                  # noqa: BLE001
        model_type = ""
    settings = (state.get("all_settings") or {}).get(model_type) or {}
    base = getattr(wgp, "get_base_model_type", None)
    try:
        ref2va = bool(is_minimax_h3_ref2va(model_type, base))
    except Exception:                                  # noqa: BLE001
        ref2va = "ref2va" in str(model_type).lower()
    return settings, {"model_type": model_type, "h3": True, "ref2va": ref2va, "image_cap": 0}


def _subjects(core, media):
    """The armed mods' subjects in arming order: a character pack is one, a loose mod is one (with its own cast)."""
    mods = [m for m in media if m.source == "mod"]
    subjects = core.subjects_from_media(mods, [])
    order = {m.key: i for i, m in enumerate(mods)}

    def first(subject):
        keys = [l["key"] for l in subject.get("look") or []] + [subject.get("voice") or ""]
        return min((order[k] for k in keys if k in order), default=len(order))
    return sorted(subjects, key=first)


def _summary(core, form, media):
    """The task tags, then who each subject is and what it comes from. The rest of the summary is the user's."""
    by_key = core.media_by_key(media)
    bits = []
    for n, subject in enumerate(form["subjects"], 1):
        looks, voice = core.subject_media(subject, by_key)
        sources = [core.join_labels(labels) for labels, *_ in looks]
        name = core._s(subject.get("name")) or f"subject {n}"
        text = f"<Subject {n}> is {name}"
        if sources:
            text += ", from " + core.join_and(sources)
        if voice:
            text += f", voiced from {voice}"
        bits.append(text)
    prefix = core.task_prefix(media, form)
    return (prefix + " " + "; ".join(bits) + ".") if bits else prefix


def sections_for(payload, packs=None, settings=None, model=None, state=None) -> dict | None:
    """{"subject_definitions", "summary", "retention_analysis", "subjects": n} for an h3_refmod_state payload, or
    None when nothing armed becomes a subject. ``settings`` are the form's (for its own references)."""
    from .plugin import ARMED_PACKS_KEY, builder_mod_entries
    from .patches import STASH_KEY
    core = _core()
    fake = dict(state) if isinstance(state, dict) else {}
    fake[STASH_KEY] = payload if isinstance(payload, str) else json.dumps(payload or {})
    if packs is not None:
        fake[ARMED_PACKS_KEY] = packs
    entries = builder_mod_entries(fake)
    if not entries:
        return None
    inputs = {k: (settings or {}).get(k) for k in MEDIA_KEYS}
    media = core.detect_media(inputs, model or {"ref2va": True, "h3": True, "image_cap": 0}, entries)
    subjects = _subjects(core, media)
    if not subjects:
        return None
    form = core.clean_form({"mode": "Reference", "subjects": subjects})
    return {"subject_definitions": core.subject_definitions(form, media),
            "summary": _summary(core, form, media),
            "retention_analysis": core.retention_lines(form, media),
            "subjects": len(subjects)}


def sections(state) -> dict | None:
    """The armed mods' cast for this session, from what the Refmods panel holds."""
    from .patches import STASH_KEY
    from .plugin import ARMED_PACKS_KEY
    if not isinstance(state, dict) or not state.get(STASH_KEY):
        return None
    settings, model = _model(state)
    out = sections_for(state.get(STASH_KEY), state.get(ARMED_PACKS_KEY) or [], settings, model, state)
    with _LOCK:
        _LAST["sections"], _LAST["at"] = out, time.time()
    return out


def text(parts: dict | None) -> str:
    """The sections in the official Ref2VA form: each under its plain heading (no tags, no closing line), no blank
    lines."""
    if not parts:
        return ""
    return "\n".join(f"{name}:\n{(parts.get(name) or 'N/A').strip()}" for name in SECTIONS)


def last() -> dict | None:
    with _LOCK:
        return dict(_LAST["sections"]) if _LAST["sections"] else None
