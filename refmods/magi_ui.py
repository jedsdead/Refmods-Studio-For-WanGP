"""
magi_ui.py -- the Refmods: MAGI-2 panel on the Generator page (Refmods Studio 2.0), built like the Flux panel: the
Arm page (compact) in sync with Studio's Arm tab, and classic rows of mod and strength below. The mechanism is in
magi2.py.
"""

from __future__ import annotations

import json
import time

import gradio as gr

from . import magi2

NONE_CHOICE = "(none)"


def _choices():
    return [NONE_CHOICE] + magi2.list_mods()


STRIDE = 3   # mod, strength, voice


def _row(name, strength, voice=True):
    row = {"mod": name, "strength": min(1.0, float(strength if strength is not None else 1.0))}
    if voice is False:
        row["use_audio"] = False
    return row


def _rows_payload(vals):
    rows = []
    for i in range(0, len(vals), STRIDE):
        name, strength, voice = vals[i], vals[i + 1], vals[i + 2]
        if name and name != NONE_CHOICE:
            rows.append(_row(name, strength, bool(voice)))
    return rows


def _form(state) -> dict:
    try:
        from .patches import _wgp_modules
        wgp = _wgp_modules()[0]
        return (state.get("all_settings") or {}).get(wgp.get_state_model_type(state)) or {}
    except Exception:
        return {}


def _own_pictures(state) -> int:
    """How many reference pictures of its own the Generator form sends (they come before the mods)."""
    settings = _form(state) if isinstance(state, dict) else {}
    if "I" not in str(settings.get("video_prompt_type") or ""):
        return 0
    refs = settings.get("image_refs")
    return len(refs) if isinstance(refs, (list, tuple)) else (1 if refs else 0)


def _own_audio(state) -> int:
    """How many audio references of its own the Generator form sends (the voices come after them)."""
    settings = _form(state) if isinstance(state, dict) else {}
    kind = str(settings.get("audio_prompt_type") or "")
    return 0 if "K" in kind else sum(1 for letter in "ABD" if letter in kind)


def _voice(row) -> float:
    if row.get("use_audio") is False:
        return 0.0
    return float((magi2.read_meta(row["mod"]) or {}).get("voice_seconds") or 0.0)


def _readout(rows, own=0, own_audio=0):
    if not rows:
        return "*No MAGI-2 RefMods selected.*"
    lines, n, a = [], own, own_audio
    for row in rows:
        meta = magi2.read_meta(row["mod"]) or {}
        pictures = int(meta.get("pictures") or 0)
        parts = []
        if pictures:
            parts.append(f"<Picture {n + 1}>" + (f" to <Picture {n + pictures}>" if pictures > 1 else "")
                         + f" ({int(meta.get('tokens') or 0):,} tokens)")
        seconds = _voice(row)
        if seconds:
            a += 1
            parts.append(f"voice <Audio {a}> ({seconds:.1f}s)")
        lines.append(f"**{row['mod']}**: " + (", ".join(parts) or "nothing to send"))
        n += pictures
    return ("  \n".join(lines) + "  \n*Write `<name>` in the prompt for all of a mod's pictures and its voice, or "
            "the labels shown (MAGI-2's `ref_N` works too). Your own references come first.*")


def mirror(rows, own=0, own_audio=0):
    """What the Arm page shows for this panel, as JSON in a hidden box (#rs-magi-state)."""
    labels, n, a, tokens, seconds = [], own, own_audio, 0, 0.0
    for row in rows:
        meta = magi2.read_meta(row["mod"]) or {}
        pictures = int(meta.get("pictures") or 0)
        tokens += int(meta.get("tokens") or 0)
        if pictures:
            labels.append({"mod": row["mod"], "word": "Picture", "first": n + 1, "last": n + pictures})
        voice = _voice(row)
        if voice:
            a += 1
            seconds += voice
            tokens += int(meta.get("voice_tokens") or 0)
            labels.append({"mod": row["mod"] + " (soundtrack)", "word": "Audio", "first": a, "last": a})
        n += pictures
    return json.dumps({"rows": rows, "packs": [], "labels": labels, "own": {"Picture": own, "Audio": own_audio},
                       "counts": {"images": n, "tokens": tokens, "voices": a - own_audio, "voice_seconds": round(seconds, 1)},
                       "at": time.time()})


def build_inline(plugin):
    """The MAGI-2 panel under LoRAs on the Generator page, shown for MAGI-2 Full models."""
    target = getattr(plugin, "model_choice_target", None) or getattr(plugin, "wangp_model_choice_target", None)
    get_base_mt = getattr(plugin, "get_base_model_type", None)
    with gr.Accordion("Refmods: MAGI-2", open=False) as accordion:   # shown or hidden by the model, as the Flux panel
        gr.Markdown("Works with **MAGI-2 Full** (and its Q2 / Q1.5 models). Make mods in **Refmods Studio** "
                    "(Create, MAGI-2), or copy ComfyUI MAGI-2 RefMods into the MAGI-2 mods folder.")
        lib = getattr(plugin, "_library_path", None)
        arm_src = f"{lib}/?compact=1&embedded=1&model=magi2#arm" if lib else ""
        gr.HTML("<style>#rs-magi-state, #rs-magi-bridge { display: none !important; }</style>", padding=False)
        if arm_src:
            gr.HTML(f'<iframe src="{arm_src}" class="rs-arm-frame" title="Armed MAGI-2 RefMods" '
                    'style="width:100%;height:360px;border:0;display:block;background:transparent"></iframe>',
                    padding=False, elem_classes="rs-arm-host")
        magi_state = gr.Textbox(value="", elem_id="rs-magi-state", show_label=False, container=False, interactive=False)
        magi_bridge = gr.Textbox(value="", elem_id="rs-magi-bridge", show_label=False, container=False, interactive=True)
        with gr.Accordion("Classic controls", open=not bool(arm_src), elem_classes="rs-classic"):
            with gr.Row():
                refresh_btn = gr.Button("🔄 Refresh mod list", size="sm", scale=0)
                clear_btn = gr.Button("Clear", size="sm", scale=0)
            readout = gr.Markdown(_readout([]))
            dropdowns, rows_ui, widgets = [], [], []
            for i in range(magi2.MAX_ROWS):
                with gr.Row(visible=i == 0) as row_ui:
                    mdd = gr.Dropdown(choices=_choices(), value=NONE_CHOICE, label=f"MAGI-2 mod {i + 1}", scale=3)
                    strength = gr.Slider(0.0, 1.0, value=1.0, step=0.05, label="Strength", scale=2,
                                         info="1 = the pictures as they are; lower fades the likeness")
                    voice = gr.Checkbox(value=True, label="Voice", scale=0, min_width=80,
                                        info="send its voice, if it has one")
                dropdowns.append(mdd)
                rows_ui.append(row_ui)
                widgets += [mdd, strength, voice]
            with gr.Row():
                add_btn = gr.Button("➕ Add", size="sm", scale=0)
                remove_btn = gr.Button("➖ Remove", size="sm", scale=0)
        shown = gr.State(1)

    def apply(state, *vals):
        rows = _rows_payload(vals)
        own, own_audio = _own_pictures(state), _own_audio(state)
        if isinstance(state, dict):
            if rows:
                state[magi2.MAGI_STASH_KEY] = json.dumps({"rows": rows})
            else:
                state.pop(magi2.MAGI_STASH_KEY, None)
        return state, _readout(rows, own, own_audio), mirror(rows, own, own_audio)

    gr.on(triggers=[w.change for w in widgets], fn=apply, inputs=[plugin.state] + widgets,
          outputs=[plugin.state, readout, magi_state], queue=False)

    # Commands from the Arm page: "set" refills the rows (their change events arm them), "refresh" sends the list back.
    def bridge(state, raw, *vals):
        try:
            cmd = json.loads(raw or "{}")
        except Exception:
            cmd = {}
        cmd = cmd if isinstance(cmd, dict) else {}
        own, own_audio = _own_pictures(state), _own_audio(state)
        keep = [gr.update()] * (2 + len(rows_ui) + len(widgets))
        if cmd.get("op") == "refresh":
            return keep + [mirror(_rows_payload(vals), own, own_audio)]
        if cmd.get("op") != "set" or not isinstance(cmd.get("rows"), list):
            return keep + [gr.update()]
        available = set(magi2.list_mods())
        rows = [r for r in cmd["rows"] if isinstance(r, dict) and r.get("mod") in available][:magi2.MAX_ROWS]
        n = max(1, len(rows))
        values = []
        for i in range(magi2.MAX_ROWS):
            if i < len(rows):
                values += [gr.update(choices=_choices(), value=rows[i]["mod"]),
                           gr.update(value=min(1.0, float(rows[i].get("strength", 1.0) or 0.0))),
                           gr.update(value=rows[i].get("use_audio", True) is not False)]
            else:
                values += [gr.update(value=NONE_CHOICE), gr.update(value=1.0), gr.update(value=True)]
        clean = [_row(r["mod"], r.get("strength", 1.0) or 0.0, r.get("use_audio", True)) for r in rows]
        return ([_readout(clean, own, own_audio), n] + [gr.update(visible=i < n) for i in range(magi2.MAX_ROWS)]
                + values + [mirror(clean, own, own_audio)])

    magi_bridge.change(fn=bridge, inputs=[plugin.state, magi_bridge] + widgets,
                       outputs=[readout, shown] + rows_ui + widgets + [magi_state], queue=False)

    def add(n):
        n = min(magi2.MAX_ROWS, int(n) + 1)
        return [n] + [gr.update(visible=i < n) for i in range(magi2.MAX_ROWS)]

    def remove(n):
        n = max(1, int(n) - 1)
        updates = [n] + [gr.update(visible=i < n) for i in range(magi2.MAX_ROWS)]
        cleared = []
        for i in range(magi2.MAX_ROWS):
            cleared += ([gr.update(value=NONE_CHOICE), gr.update(value=1.0), gr.update(value=True)] if i >= n
                        else [gr.update()] * STRIDE)
        return updates + cleared

    add_btn.click(fn=add, inputs=[shown], outputs=[shown] + rows_ui, queue=False)
    remove_btn.click(fn=remove, inputs=[shown], outputs=[shown] + rows_ui + widgets, queue=False)

    def clear(state):
        if isinstance(state, dict):
            state.pop(magi2.MAGI_STASH_KEY, None)
        resets = []
        for _ in range(magi2.MAX_ROWS):
            resets += [gr.update(value=NONE_CHOICE), gr.update(value=1.0), gr.update(value=True)]
        return [state, _readout([]), 1] + [gr.update(visible=i == 0) for i in range(magi2.MAX_ROWS)] + resets

    clear_btn.click(fn=clear, inputs=[plugin.state], outputs=[plugin.state, readout, shown] + rows_ui + widgets,
                    queue=False)

    def refresh(*current):
        choices = _choices()
        return [gr.update(choices=choices, value=v if v in choices else NONE_CHOICE) for v in current]

    refresh_btn.click(fn=refresh, inputs=dropdowns, outputs=dropdowns, queue=False)

    if target is not None:
        def visibility(target_value):
            model_type = str(target_value or "").split("|", 1)[0].strip()
            return gr.update(visible=magi2.is_magi2_capable(model_type, get_base_mt))
        target.change(fn=visibility, inputs=[target], outputs=[accordion], queue=False)
    return accordion
