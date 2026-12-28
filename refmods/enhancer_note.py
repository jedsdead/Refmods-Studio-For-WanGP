"""
1.8.3: tells WanGP's Prompt Enhancer about the armed mods.

The enhancer is given what the Generator form holds (the prompt, its pictures, the reference settings). Armed mods
aren't on the form: they only become references inside the generation, so the enhancer couldn't know they exist or
which <Picture N> / <Video N> / <Audio N> they get. This adds a short note to the enhancer's instructions listing
each armed mod's label, name and saved description, numbered after the form's own references, the way the
generation numbers them.

Two WanGP functions are wrapped. exec_prompt_enhancer_engine is handed the session, so it can read the armed mods;
it keeps the note for the length of the call. resolve_prompt_enhancer_settings picks the instructions the enhancer
runs with; while a note is kept, it is added to them. Only MiniMax H3 models that take mods get a note, and the
Prompt Builder's own Enhance and Write (which list the labels themselves) don't.
"""

from __future__ import annotations

import contextvars
import json

_NOTE = contextvars.ContextVar("refmods_enhancer_note", default=None)
_MARKER = "_refmods_enhancer_note"
BUILDER_MARK = "_minimax_h3_promptgen_briefs"   # the Prompt Builder's own enhancer calls carry this in model_def
MAX_MODS = 20
MAX_DESCRIPTION = 200


def _tag(word, first, last):
    return f"<{word} {first}>" if first == last else f"<{word} {first}> to <{word} {last}>"


def note_for(state) -> str | None:
    """The note for this session's armed mods, or None when none are armed."""
    from . import storage
    from .patches import STASH_KEY
    from .plugin import _label_entries, _own_ref_counts
    if not isinstance(state, dict) or not state.get(STASH_KEY):
        return None
    try:
        payload = json.loads(state[STASH_KEY]) if isinstance(state[STASH_KEY], str) else dict(state[STASH_KEY])
    except Exception:                                  # noqa: BLE001
        return None
    rows = [r for r in payload.get("rows") or [] if isinstance(r, dict) and r.get("mod") and r.get("on", True) is not False]
    if not rows:
        return None
    tuples = [(r["mod"], r.get("strength", 1.0), r.get("send_as") or ("video" if r.get("as_video") else "pictures"),
               r.get("use_audio", True), r.get("label"), r.get("audio_label")) for r in rows]
    own = _own_ref_counts(state)
    entries = _label_entries(tuples, own)
    if not entries:
        return None
    lines = []
    for entry in entries[:MAX_MODS]:
        mod = str(entry["mod"])
        soundtrack = mod.endswith(" (soundtrack)")
        name = mod[: -len(" (soundtrack)")] if soundtrack else mod
        try:
            meta = storage.read_refmod_meta(storage.mod_path(name)) or {}
        except Exception:                              # noqa: BLE001
            meta = {}
        shown = name.split("/")[-1].replace("_", " ")
        concept = str(meta.get("concept_type") or "")
        description = " ".join(str(meta.get("description") or "").split())[:MAX_DESCRIPTION]
        tag = _tag(entry["word"], entry["first"], entry["last"])
        if soundtrack:
            text = f"the sound saved with the {shown} mod (a voice or sound reference)"
        else:
            text = shown + (f" ({concept})" if concept and concept != "generic" else "")
            if entry["first"] != entry["last"]:
                text += f", {entry['last'] - entry['first'] + 1} pictures of the same subject"
            if description:
                text += f": {description}"
        lines.append(f"- {tag}: {text}")
    yours = [_tag(word, 1, n) for word, n in (("Picture", own.get("Picture", 0)), ("Video", own.get("Video", 0)),
                                               ("Audio", own.get("Audio", 0))) if n]
    head = ("REFERENCE MODS: this generation also sends these stored references (RefMods). You can't see them; "
            "use their labels exactly as listed and describe each only from its note here.")
    if yours:
        head += " The generation's own references come first and keep their labels: " + ", ".join(yours) + "."
    note = head + "\n" + "\n".join(lines)
    # 1.9: the armed mods' cast (the Cast tab), already written with these labels in the guide's wording.
    try:
        from . import cast
        parts = cast.sections(state)
    except Exception:                                  # noqa: BLE001
        parts = None
    if parts:
        note += ("\nTheir cast, written with those labels. Use these subject_definitions and retention_analysis lines "
                 "as they are (add any other subjects after them, numbered on), and start the summary with this one's "
                 "task tags:\n" + cast.text(parts))
    return note


def install(orig_exec, orig_resolve, set_global, is_capable) -> str | None:
    """Wrap the two functions. Returns an error sentence, or None."""
    if getattr(orig_exec, _MARKER, False):
        return None

    def exec_prompt_enhancer_engine(state, model_type, model_def, *args, **kwargs):
        note = None
        try:
            if (isinstance(model_def, dict) and BUILDER_MARK not in model_def and model_type
                    and is_capable(model_type)):
                note = note_for(state)
        except Exception as exc:                       # noqa: BLE001
            print(f"[Refmods] could not tell the prompt enhancer about the armed mods: {exc!r}")
        token = _NOTE.set(note)
        try:
            return orig_exec(state, model_type, model_def, *args, **kwargs)
        finally:
            _NOTE.reset(token)

    def resolve_prompt_enhancer_settings(*args, **kwargs):
        instructions, max_tokens = orig_resolve(*args, **kwargs)
        note = _NOTE.get()
        if note and isinstance(instructions, str) and instructions.strip() and note not in instructions:
            instructions = instructions.rstrip() + "\n\n" + note
        return instructions, max_tokens

    for fn, orig in ((exec_prompt_enhancer_engine, orig_exec), (resolve_prompt_enhancer_settings, orig_resolve)):
        setattr(fn, _MARKER, True)
        fn.__wrapped__ = orig
    try:
        set_global("exec_prompt_enhancer_engine", exec_prompt_enhancer_engine)
        set_global("resolve_prompt_enhancer_settings", resolve_prompt_enhancer_settings)
    except Exception as exc:                           # noqa: BLE001
        return f"could not hook the prompt enhancer ({exc!r}); it won't know about armed mods"
    print("[Refmods] the prompt enhancer is told which labels the armed mods get")
    return None
