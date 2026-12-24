"""refmods_studio_api: a small, stable way for other plugins in the same WanGP process to use Refmods Studio.

Studio registers this module as ``refmods_studio_api`` in sys.modules when it loads (its folder name has hyphens,
so it can't be imported by path):

    import refmods_studio_api as rs
    rs.version                    # int, bumped whenever anything below changes shape
    rs.list_mods()                # [{id, model, name, folder, leaf, kind, length, has_audio, description, concept,
                                  #   packs, usable, ...}]  ids are "h3:<name>" or "flux:<name>"
    rs.thumb(mod_id, big=False)   # JPEG bytes of the mod's preview, or None
    rs.state_rows(picks)          # the value for custom_settings["h3_refmod_state"] (a JSON string), or None

picks is a list of {"id": mod_id, "strength": float, "on": bool, ...} with any of the per-mod options the Arm page
has (see PICK_OPTIONS). Only H3 mods go into h3_refmod_state; Flux ids are skipped. Unknown keys are ignored, so
callers never need to know the row layout.
"""

from __future__ import annotations

import json

version = 1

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
