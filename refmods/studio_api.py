"""refmods_studio_api: a small, stable way for other plugins in the same WanGP process to use Refmods Studio.

Studio registers this module as ``refmods_studio_api`` in sys.modules when it loads (its folder name has hyphens,
so it can't be imported by path):

    import refmods_studio_api as rs
    rs.version                    # int, bumped whenever anything below changes shape
    rs.list_mods()                # [{id, model, name, folder, leaf, kind, length, has_audio, description, concept,
                                  #   packs, usable, ...}]  ids are "h3:<name>" or "flux:<name>"
    rs.thumb(mod_id, big=False)   # JPEG bytes of the mod's preview, or None
    rs.state_rows(picks)          # the value for custom_settings["h3_refmod_state"] (a JSON string), or None
    rs.cast(state_value)          # version 2: the armed mods' cast as {"subject_definitions", "summary",
                                  #   "retention_analysis", "subjects", "text"}, or None
    rs.packs()                    # version 3: the saved packs, each one subject (see packs())

picks is a list of {"id": mod_id, "strength": float, "on": bool, ...} with any of the per-mod options the Arm page
has (see PICK_OPTIONS). Only H3 mods go into h3_refmod_state; Flux ids are skipped. Unknown keys are ignored, so
callers never need to know the row layout. A pick that leaves an option out gets the mod's own saved setting
(version 2), then the usual one. list_mods() items carry "cast" and "defaults" (version 2).
"""

from __future__ import annotations

import json

version = 3   # 2 (1.9): cast(), and each mod's saved settings (defaults) used by state_rows; 3 (1.9.1): packs()

# Per-mod options a pick may carry, as the Arm page names them.
#   send_as        "pictures" | "sheet" | "video" | "group"   (pictures mods with several pictures)
#   use_audio      bool    send the soundtrack saved with a picture / video mod (default True)
#   label          int     the <Picture N> / <Video N> / <Audio N> asked for (None = Auto)
#   audio_label    int     the soundtrack's <Audio N> (None = Auto)
#   influence_pct  0..100  how strongly the reference is held (default 100)
#   clean          bool    take background music and noise out of the mod's sound
PICK_OPTIONS = ("send_as", "use_audio", "label", "audio_label", "influence_pct", "clean")
SEND_AS = ("pictures", "sheet", "video", "group")


def _library():
    from . import library_service
    return library_service


def list_mods():
    """Every H3 and Flux mod in the library, as the Library page lists them."""
    return [dict(item) for item in _library().list_items() or [] if isinstance(item, dict)]


def thumb(mod_id, big=False):
    """JPEG bytes of a mod's preview (big: the larger one), or None when it has none."""
    try:
        return _library().thumb(str(mod_id), bool(big))
    except Exception:                                  # noqa: BLE001
        return None


def _number(value, low, high):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return None
    return value if low <= value <= high else None


def _row(pick):
    """One Refmods row from a pick, or None when it isn't an H3 mod that would be sent."""
    if not isinstance(pick, dict):
        return None
    if pick.get("mod"):                                # already a row: accepted as it is
        model, name = "h3", str(pick["mod"])
    else:
        model, _, name = str(pick.get("id") or "").partition(":")
        if not name:
            model, name = "h3", model                  # a bare name
    if model != "h3" or not name or pick.get("on") is False:
        return None
    pick = dict(_saved_defaults(name), **{k: v for k, v in pick.items() if v is not None})
    try:
        strength = max(0.0, min(2.0, float(pick.get("strength", 1.0))))
    except (TypeError, ValueError):
        strength = 1.0
    if strength <= 0:
        return None
    send_as = pick.get("send_as") if pick.get("send_as") in SEND_AS else ("video" if pick.get("as_video") else "pictures")
    row = {"mod": name, "strength": strength, "as_video": send_as == "video",
           "use_audio": pick.get("use_audio", True) is not False}
    if send_as in ("sheet", "group"):
        row["send_as"] = send_as
    label = _number(pick.get("label"), 1, 20)
    if label:
        row["label"] = label
    audio_label = _number(pick.get("audio_label"), 1, 9)
    if audio_label and row["use_audio"]:
        row["audio_label"] = audio_label
    try:
        influence = max(0, min(100, round(float(pick["influence_pct"]))))
    except (KeyError, TypeError, ValueError):
        influence = None
    if influence is not None and influence < 100:
        row["influence_pct"] = influence
    if pick.get("clean"):
        row["clean"] = True
    return row


def _saved_defaults(name):
    """The settings saved with a mod (the Cast tab, or Save as this mod's default), as pick options."""
    try:
        from . import storage
        meta = storage.read_refmod_meta(storage.mod_path(name)) or {}
    except Exception:                                  # noqa: BLE001
        return {}
    saved = meta.get("defaults") if isinstance(meta.get("defaults"), dict) else {}
    return {k: v for k, v in saved.items() if k in PICK_OPTIONS or k == "strength"}


def cast(state_value, settings=None):
    """The cast for an h3_refmod_state value (or its rows): subject_definitions, summary and retention_analysis written
    with the labels the mods get, numbered after the form's own references when ``settings`` (the generation's
    settings: image_refs, video_prompt_type...) are given. A pack is one subject; it uses the pack's cast, saved on
    Refmods' Cast and Packs tabs. None when nothing becomes a subject."""
    from . import cast as cast_mod
    value = state_value
    if isinstance(value, list):
        value = {"rows": value}
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return None
    if not isinstance(value, dict):
        return None
    parts = cast_mod.sections_for(value, packs=_packs_of(value.get("rows") or []), settings=settings or {})
    if not parts:
        return None
    return dict(parts, text=cast_mod.text(parts))


def packs():
    """Every saved pack (version 3), for importing a pack as one cast member:
    [{"name", "kind": "character"|"location"|"prop"|"style"|"mixed", "subject_name", "description",
      "subject": the character's details as list_mods()' "cast" holds them (kind, name, gender, ... no parts/sheet),
      "members": [{"id": "h3:<mod>", "mod", "role", "on": bool, "parts": [...] or None, "sheet": bool or None,
                   "strength", "send_as", "influence_pct", "use_audio", "clean", "label", "audio_label"}],
      "voice": the id of the member that is its voice, or None,
      "state_value": the h3_refmod_state value for its switched-on members (as state_rows gives it), or None}]
    A pack that isn't "mixed" is one subject; a mixed pack is a set of mods, each its own subject."""
    from . import storage
    out = []
    for pack_name in storage.list_packs():
        pack = storage.read_pack(pack_name) or {}
        if not pack:
            continue
        members = []
        for m in pack.get("members") or []:
            if not isinstance(m, dict) or not m.get("mod"):
                continue
            send_as = m.get("send_as") if m.get("send_as") in SEND_AS else ("video" if m.get("as_video") else "pictures")
            members.append({"id": f"h3:{m['mod']}", "mod": m["mod"], "role": m.get("role") or "generic",
                            "on": m.get("on", True) is not False, "parts": m.get("parts"),
                            "sheet": m.get("sheet") if isinstance(m.get("sheet"), bool) else None,
                            "strength": m.get("strength", 1.0), "send_as": send_as,
                            "influence_pct": m.get("influence_pct", 100), "use_audio": m.get("use_audio", True) is not False,
                            "clean": bool(m.get("clean")), "label": m.get("label"), "audio_label": m.get("audio_label")})
        voice = next((m["id"] for m in members if m["on"] and m["role"] == "voice"), None)
        subject = pack.get("subject") if isinstance(pack.get("subject"), dict) else {}
        out.append({"name": pack_name, "kind": pack.get("kind") or "mixed",
                    "subject_name": pack.get("subject_name") or "", "description": pack.get("description") or "",
                    "subject": dict(subject), "members": members, "voice": voice,
                    "state_value": state_rows([dict(m) for m in members if m["on"]])})
    return out


def _packs_of(rows):
    """The saved packs every one of whose (switched-on) mods is in these rows, as the panel records armed packs."""
    try:
        from . import storage
        names = {str(r.get("mod")) for r in rows if isinstance(r, dict)}
        out = []
        for pack_name in storage.list_packs():
            pack = storage.read_pack(pack_name) or {}
            members = [m for m in pack.get("members") or [] if m.get("mod") and m.get("on", True) is not False]
            if members and pack.get("kind") != "mixed" and all(m["mod"] in names for m in members):
                out.append({"name": pack_name, "kind": pack.get("kind", "mixed"), "influence": 100,
                            "subject": pack.get("subject_name") or "", "meta": pack.get("subject") or {},
                            "members": [{"mod": m["mod"], "role": m.get("role") or "generic", "parts": m.get("parts"),
                                         "sheet": m.get("sheet")} for m in members]})
        return out
    except Exception:                                  # noqa: BLE001
        return []


def _panel_defaults():
    """The panel-wide options a payload carries (contact-sheet size, sizing, sliding windows...), at their defaults."""
    try:
        from .plugin import _stack_payload
        return _stack_payload("all", None)
    except Exception:                                  # noqa: BLE001
        return {}


def state_rows(picks):
    """The value for custom_settings["h3_refmod_state"] for these picks: a JSON string with the rows and the panel's
    default options, the same shape the Refmods panel writes. None when no pick is an H3 mod that would be sent."""
    rows = [row for row in (_row(p) for p in picks or []) if row]
    if not rows:
        return None
    payload = {"rows": rows, "retention": 1.0, "scramble_seed": -1, "curve": None, **_panel_defaults()}
    return json.dumps(payload)


def state_from_rows(rows, options=None):
    """Studio's own use: rows as the Refmods panel keeps them, plus its options, as an h3_refmod_state value."""
    picks = [dict(r) for r in rows or [] if isinstance(r, dict)]
    value = state_rows(picks)
    if value is None or not isinstance(options, dict):
        return value
    payload = json.loads(value)
    payload.update({k: v for k, v in options.items() if k != "rows"})
    return json.dumps(payload)


def register():
    """Make this module importable as refmods_studio_api (replacing an older copy on a plugin reload)."""
    import sys
    sys.modules["refmods_studio_api"] = sys.modules[__name__]
