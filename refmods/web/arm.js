/* Refmods Studio: the Arm page (1.2). Shows and edits what the Generator page's Refmods panel has armed.
   The panel keeps the armed list in the session; it writes a copy into a hidden box on the page (#rs-arm-state)
   every time it changes, and takes commands from another (#rs-arm-bridge). This page, in Studio and in compact
   form inside the panel itself, reads the one and writes the other, so every copy shows the same list. */
(function () {
  "use strict";
  const RS = window.RS, $ = RS.$, esc = RS.esc, enc = RS.enc, api = RS.api, toast = RS.toast;
  // 1.2.2: the page arms MiniMax H3 mods (the Refmods: MiniMax H3 panel) or Flux mods (the Refmods: Flux panel).
  const MODELS = {
    h3: { state: "rs-arm-state", bridge: "rs-arm-bridge", panel: "Refmods: MiniMax H3", needs: "a MiniMax H3 model" },
    flux: { state: "rs-flux-state", bridge: "rs-flux-bridge", panel: "Refmods: Flux", needs: "a Flux 2 or Flux 3 Klein model", label: "Flux", max: 2 },
    // 2.0: MAGI-2 Full mods (the Refmods: MAGI-2 panel). Armed like Flux mods: a simple list of up to 8.
    magi2: { state: "rs-magi-state", bridge: "rs-magi-bridge", panel: "Refmods: MAGI-2", needs: "a MAGI-2 Full model", label: "MAGI-2", max: 1 },
  };
  const urlModel = new URLSearchParams(location.search).get("model");
  const savedModel = !RS.compact ? RS.store("refmods.armModel") : "";
  const S = { model: MODELS[urlModel] ? urlModel : (MODELS[savedModel] ? savedModel : "h3"), all: [],
              raw: null, mirror: null, rows: [], packs: [], items: [], byName: {}, packList: [],
              lastEdit: 0, timer: null, open: {}, pick: null, options: false, asked: false };
  const SEND_AS = [["pictures", "separate pictures"], ["sheet", "contact sheet"], ["video", "one video"], ["group", "one label, full size"]];
  const OPTIONS = [
    ["fit_to_output", "Fit mods to the output size", [[true, "on"], [false, "off"]]],
    ["shrink_method", "Shrink method", [["reencode", "re-encode"], ["fast", "fast"]]],
    ["phase1_mods", "Mods in phase 1 (two-phase)", [["fit", "fit to phase 1"], ["full", "full size"]]],
    ["phase2_mods", "Mods in phase 2 (two-phase)", [["full", "full"], ["tile", "fit to tile"], ["off", "off"]]],
    ["window_mode", "Video mods on sliding windows 2, 3…", [["still", "first frame as a still"], ["full", "whole clip"], ["first", "first window only"]]],
    ["compress", "Compress mods (up to x2 faster; Step Skipping off)", [["off", "off"], ["on", "on"], ["strong", "strong"]]],
  ];

  // ---------------------------------------------------------------- the bridge to the panel
  function pdoc() { try { return window.parent !== window ? window.parent.document : null; } catch (_) { return null; } }
  function box(id) { const d = pdoc(); return d && (d.querySelector(`#${id} textarea`) || d.querySelector(`#${id} input`)); }
  function write(id, value) {
    const b = box(id);
    if (!b) return false;
    const W = b.ownerDocument.defaultView;
    const proto = b.tagName === "TEXTAREA" ? W.HTMLTextAreaElement.prototype : W.HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, "value").set.call(b, value);
    b.dispatchEvent(new W.Event("input", { bubbles: true }));
    b.dispatchEvent(new W.Event("change", { bubbles: true }));
    return true;
  }
  function send(cmd) {
    if (write(MODELS[S.model].bridge, JSON.stringify(Object.assign({}, cmd, { at: Date.now() })))) return true;
    toast(`The Generator page's ${MODELS[S.model].panel} panel isn't on this page. Open WanGP's Generator page with ${MODELS[S.model].needs} once.`, true);
    return false;
  }
  const cleanRows = () => S.rows.map((r) => { const o = Object.assign({}, r); delete o._key; return o; });
  function commit(now) {
    S.lastEdit = Date.now();
    clearTimeout(S.timer);
    S.timer = setTimeout(() => send({ op: "set", rows: cleanRows() }), now ? 0 : 350);
  }
  function edit(fn, now) { fn(); render(); commit(now); }

  function poll() {
    const b = box(MODELS[S.model].state);
    if (!b) { $("aSync").textContent = `Not connected: open WanGP's Generator page with ${MODELS[S.model].needs}`; return; }
    $("aSync").textContent = RS.compact ? "" : `● In sync with the Generator page's ${MODELS[S.model].panel} panel`;
    if (!b.value) { if (!S.asked) { S.asked = true; send({ op: "refresh" }); } return; }
    if (b.value === S.raw || Date.now() - S.lastEdit < 1500) return;
    S.raw = b.value;
    try { S.mirror = JSON.parse(b.value); } catch (_) { return; }
    S.rows = (S.mirror.rows || []).map((r) => Object.assign({}, r));
    S.packs = S.mirror.packs || [];
    if (RS.current === "arm" || RS.compact) render();
  }

  // ---------------------------------------------------------------- data
  async function loadItems() {
    try {
      const r = await api("mods");
      S.all = r.items || [];
      useItems();
    } catch (_) { /* shown as names only */ }
    try {
      const p = await api("packs");
      S.packList = (p.packs || []).map((x) => x.name);
      RS.options($("aPack"), [["", "packs"]].concat(S.packList), $("aPack").value);
    } catch (_) { /* none */ }
  }
  function useItems() {
    S.items = S.all.filter((i) => i.model === S.model && i.usable !== false);
    S.byName = {}; S.items.forEach((i) => { S.byName[i.name] = i; });
  }
  // Flux and MAGI-2 mods are armed the same simple way (a list with a strength each, no packs).
  const flux = () => S.model !== "h3";
  const mlabel = () => MODELS[S.model].label || "H3";
  function setModel(model) {
    if (model === S.model) return;
    S.model = model; if (!RS.compact) RS.store("refmods.armModel", model);
    S.raw = null; S.mirror = null; S.rows = []; S.packs = []; S.asked = false; S.open = {};
    useItems(); closePicker(); syncBar(); poll(); render();
  }
  function syncBar() {
    document.querySelectorAll("#aModel button").forEach((b) => b.classList.toggle("on", b.dataset.model === S.model));
    ["aPack", "aPackAdd", "aPackReplace", "aPackName", "aSave"].forEach((id) => { const el = $(id); if (el) el.hidden = flux(); });
  }
  // How a label reads: <Picture 2>, <Video 1–2>, or Flux's +1 / +2–+4 (counted after the generation's own references).
  const spanOf = (l) => l.word === "+" ? (l.first === l.last ? `+${l.first}` : `+${l.first}–+${l.last}`)
    : l.first === l.last ? `<${l.word} ${l.first}>` : `<${l.word} ${l.first}–${l.last}>`;
  const thumb = (it) => it && it.thumb ? `api/thumb?id=${enc(it.id)}&v=${Math.round(it.mtime)}${it.custom_preview ? "c" : ""}` : "";
  const pictures = (it) => (it && it.kind === "image" ? (parseInt(it.length, 10) || 1) : 1);
  const isAudio = (it) => it && it.kind === "audio";
  // ---------------------------------------------------------------- label order
  // H3 numbers each kind's references by position, so a label is a place in that kind's order. Picking one
  // (or dragging) moves the mod there and pins every mod of that kind to its new number, so it holds.
  const SOUND = / \(soundtrack\)$/;
  function order() {
    const g = { Picture: [], Video: [], Audio: [], "+": [] };
    for (const l of (S.mirror && S.mirror.labels) || []) {
      const st = SOUND.test(l.mod);
      g[l.word].push({ mod: st ? l.mod.replace(SOUND, "") : l.mod, st, count: l.last - l.first + 1 });
    }
    return g;
  }
  function entryOf(mod, st) {
    const g = order();
    for (const word of Object.keys(g)) { const i = g[word].findIndex((e) => e.mod === mod && e.st === st); if (i >= 0) return { word, i, list: g[word], g }; }
    return null;
  }
  function pin(g) {
    const labels = [];
    for (const word of ["Picture", "Video", "Audio", "+"]) {
      let pos = 1 + ownOf(word);
      for (const e of g[word]) {
        const r = S.rows.find((x) => x.mod === e.mod);
        if (r && word !== "+") { if (e.st) r.audio_label = pos; else r.label = pos; }
        labels.push({ mod: e.st ? e.mod + " (soundtrack)" : e.mod, word, first: pos, last: pos + e.count - 1 });
        pos += e.count;
      }
    }
    if (S.mirror) S.mirror.labels = labels;   // shown at once; the panel's own copy follows
  }
  function moveTo(mod, st, index) {
    const at = entryOf(mod, st);
    if (!at) return false;
    const [e] = at.list.splice(at.i, 1);
    at.list.splice(Math.max(0, Math.min(index, at.list.length)), 0, e);
    pin(at.g);
    if (flux()) {   // 2.1: only the rows in that list change places (a MAGI-2 voice list leaves mods without one alone)
      const pos = (r) => at.list.findIndex((e) => e.mod === r.mod);
      const slots = S.rows.map((r, k) => (pos(r) >= 0 ? k : -1)).filter((k) => k >= 0);
      const moved = slots.map((k) => S.rows[k]).sort((a, b) => pos(a) - pos(b));
      slots.forEach((k, j) => { S.rows[k] = moved[j]; });
    }
    return true;
  }
  // 1.6.8: how many labels of a kind the Generator form's own references take (they come first), and how far
  // each kind's tags count.
  const ownOf = (word) => +(((S.mirror && S.mirror.own) || {})[word] || 0);
  const TAG_MAX = { Picture: 20, Video: 9, Audio: 9 };   // as Classic controls
  // The tag a mod (or its soundtrack) asks for: Auto, or any <Picture N> / <Video N> / <Audio N>.
  function tagSelect(row, st) {
    const name = st ? row.mod + " (soundtrack)" : row.mod;
    const l = ((S.mirror && S.mirror.labels) || []).find((x) => x.mod === name);
    if (!l || l.word === "+") return `<select disabled><option>${row.on === false ? "switched off" : "Auto"}</option></select>`;
    const count = l.last - l.first + 1, own = ownOf(l.word), pinned = st ? row.audio_label : row.label;
    const tag = (n) => count > 1 ? `<${l.word} ${n}–${n + count - 1}>` : `<${l.word} ${n}>`;
    const opts = [`<option value="auto"${pinned ? "" : " selected"}>Auto${pinned ? "" : ` (${esc(spanOf(l))})`}</option>`];
    // 1.6.9: every tag, as in Classic controls (Picture 1–20, Video 1–9, Audio 1–9); none greyed out.
    for (let n = 1; n <= Math.max(TAG_MAX[l.word], pinned || 0); n++) {
      opts.push(`<option value="${n}"${pinned === n ? " selected" : ""}>${esc(tag(n))}${n <= own ? " · your own reference" : ""}</option>`);
    }
    const tip = own ? `Your own ${l.word.toLowerCase()} reference${own === 1 ? " takes" : "s take"} the first ${own === 1 ? "number" : own + " numbers"}; mods follow them.` : "Auto numbers mods in card order.";
    return `<select data-k="tag" data-st="${st ? 1 : ""}" title="${esc(tip)}" aria-label="${st ? "Sound tag" : "Tag"}">${opts.join("")}</select>`;
  }
  // Recount the labels at once after a tag changes, by the generation's rules (picked tags where asked, Auto mods
  // filling the numbers between them, all after your own references), until the panel's own copy comes back.
  function relabel() {
    if (!S.mirror) return;
    const out = [];
    for (const word of ["Picture", "Video", "Audio", "+"]) {
      const items = (S.mirror.labels || []).filter((l) => l.word === word).map((l) => {
        const st = SOUND.test(l.mod), r = S.rows.find((x) => x.mod === l.mod.replace(SOUND, ""));
        return { mod: l.mod, count: l.last - l.first + 1, want: word === "+" || !r ? 0 : +((st ? r.audio_label : r.label) || 0) };
      });
      const explicit = items.filter((e) => e.want).sort((x, y) => x.want - y.want), auto = items.filter((e) => !e.want);
      let pos = 1 + ownOf(word);
      while (explicit.length || auto.length) {
        const e = explicit.length && (explicit[0].want <= pos || !auto.length) ? explicit.shift() : auto.shift();
        out.push({ mod: e.mod, word, first: pos, last: pos + e.count - 1 });
        pos += e.count;
      }
    }
    S.mirror.labels = out;
  }
  function labelsFor(name) {
    const out = [];
    for (const l of (S.mirror && S.mirror.labels) || []) {
      if (l.mod === name || l.mod === name + " (soundtrack)") {
        out.push([spanOf(l), l.word === "Audio", l.mod !== name]);
      }
    }
    return out;
  }

  // ---------------------------------------------------------------- rendering
  function fluxCard(row, i) {
    const it = S.byName[row.mod];
    const voice = S.model === "magi2" && it && it.has_audio, sent = row.use_audio !== false;   // 2.1
    const sub = it ? [mlabel(), it.length, it.tokens ? it.tokens.toLocaleString() + " tokens" : ""].filter(Boolean).join(" · ") : `not in your ${mlabel()} mods folder`;
    const chips = labelsFor(row.mod).map(([t]) => `<span class="lchip">${esc(t)}</span>`).join("");
    return `<div class="acard" data-i="${i}" draggable="true" title="Drag onto another card to swap their places. Right-click for more.">
      <div class="top">${thumb(it) ? `<img class="thumb" src="${thumb(it)}" alt="">` : `<span class="thumb"></span>`}
        <div style="flex:1;min-width:0"><div class="nm" title="${esc(row.mod)}">${esc(row.mod.split("/").pop())}</div><div class="sub">${esc(sub)}</div></div></div>
      ${it && it.kind === "audio" ? "" : `<div class="dial"><span>Strength</span><input type="range" min="0" max="${MODELS[S.model].max || 2}" step="0.05" value="${row.strength}" data-k="strength" aria-label="Strength"><b>${Number(row.strength).toFixed(2)}</b></div>`}
      ${voice ? `<div class="asnd"><span title="The voice saved with this mod">♪ Its voice</span><select data-k="use_audio" aria-label="Its voice"><option value="1"${sent ? " selected" : ""}>sent</option><option value="0"${sent ? "" : " selected"}>left out</option></select></div>` : ""}
      <div class="chips">${chips}<span class="grow"></span><button class="small" data-k="remove">Remove</button></div>
    </div>`;
  }
  // 1.5.2: the sound sent without its background music and noise (voices kept), for generations only.
  const cleanBox = (row) => `<label class="inline small" title="Takes out background music and noise, keeping voices. Done once per sound when a generation runs; the mod itself doesn't change."><input type="checkbox" data-k="clean"${row.clean ? " checked" : ""}> Remove background</label>`;
  function card(row, i) {
    if (flux()) return fluxCard(row, i);
    const it = S.byName[row.mod], on = row.on !== false, audio = isAudio(it);
    const multi = it && it.kind === "image" && pictures(it) > 1;
    const sendAs = row.send_as === "sheet" || row.send_as === "group" ? row.send_as : row.as_video ? "video" : "pictures";
    const sound = !!(it && it.has_audio && !audio), sent = row.use_audio !== false;   // 1.5.2: a picture/video mod's saved soundtrack
    const inf = row.influence_pct == null ? 100 : row.influence_pct;
    const sub = it ? [it.concept && it.concept !== "generic" ? RS.label(it.concept) : "", it.kind, it.length].filter(Boolean).join(" · ") : "not in your mods folder";
    const open = S.open[row.mod];
    return `<div class="acard${on ? "" : " off"}" data-i="${i}" draggable="true" title="Drag onto another card to swap their places in the reference order. Right-click for more.">
      <div class="top">${thumb(it) ? `<img class="thumb" src="${thumb(it)}" alt="">` : `<span class="thumb"></span>`}
        <div style="flex:1;min-width:0"><div class="nm" title="${esc(row.mod)}">${esc(row.mod.split("/").pop())}</div><div class="sub">${esc(sub)}</div></div>
        <label class="inline small"><input type="checkbox" data-k="on"${on ? " checked" : ""} aria-label="${esc(row.mod)} on"> ${on ? "On" : "Off"}</label></div>
      <div class="dial"><span>Strength</span><input type="range" min="0" max="2" step="0.05" value="${row.strength}" data-k="strength" aria-label="Strength"><b>${Number(row.strength).toFixed(2)}</b></div>
      ${audio ? `<div class="asnd">${cleanBox(row)}</div>`
              : `<div class="dial"><span>Influence</span><input type="range" min="0" max="100" step="5" value="${inf}" data-k="influence_pct" aria-label="Influence"><b>${inf}</b></div>`}
      ${sound ? `<div class="asnd"><span title="The soundtrack saved with this mod">♪ Its sound</span><select data-k="use_audio" aria-label="Its sound"><option value="1"${sent ? " selected" : ""}>sent</option><option value="0"${sent ? "" : " selected"}>left out</option></select>${sent ? cleanBox(row) : ""}</div>` : ""}
      <div class="chips">${on ? `<label class="tag">Tag${tagSelect(row, false)}</label>${sound && sent ? `<label class="tag">Sound tag${tagSelect(row, true)}</label>` : ""}`
                              : `<span class="small muted">off: kept here, not sent</span>`}<span class="grow"></span><button class="small" data-k="more">${open ? "Less ▴" : "More ▾"}</button></div>
      ${open ? `<div class="amore">
        ${multi ? `<label class="fld">Send as<select data-k="send_as">${SEND_AS.map(([v, l]) => `<option value="${v}"${v === sendAs ? " selected" : ""}>${l}</option>`).join("")}</select></label>` : ""}
        <div style="grid-column:1/3" class="row"><button class="small" data-k="savedef" title="Arm this mod with these settings from now on: Send as, strength, Influence, its sound and Remove background">Save as this mod's default</button>${it && it.defaults ? `<button class="small" data-k="cleardef" title="Arm it with the usual settings again">Forget its default</button>` : ""}<span class="grow"></span><button class="small" data-k="remove">Remove from armed</button></div></div>` : ""}
    </div>`;
  }
  function groupHtml(title, sub, indexes, pack) {
    const allOn = indexes.every((i) => S.rows[i].on !== false);
    const inf = pack ? (pack.influence == null ? 100 : pack.influence) : 100;
    const head = pack
      ? `<div class="ahead"><strong>${esc(title)}</strong><span class="small muted">${esc(sub)}</span><span class="grow"></span>
          <label class="gi" title="Multiplies the members' own Influence">Pack influence <input type="range" min="0" max="100" step="5" value="${inf}" data-pack="${esc(pack.name)}" aria-label="Influence for the ${esc(title)} pack"> <b>${inf}</b></label>
          <label class="gi"><input type="checkbox" data-packon="${esc(pack.name)}"${allOn ? " checked" : ""} aria-label="${esc(title)} pack on"> On</label></div>`
      : `<div class="ahead"><strong>${esc(title)}</strong><span class="small muted">${esc(sub)}</span></div>`;
    return `<div class="agroup${pack ? " pack" : ""}">${head}<div class="acards">${indexes.map((i) => card(S.rows[i], i)).join("")}
      ${pack ? "" : `<button class="aslot" data-act="pick">+ Arm a mod<br><span class="small">pick from the library, or right-click</span></button>`}</div></div>`;
  }
  function render() {
    const inPack = {};
    const groups = [];
    for (const pack of S.packs) {
      const idx = S.rows.map((r, i) => (pack.members || []).includes(r.mod) && !(r.mod in inPack) ? i : -1).filter((i) => i >= 0);
      if (!idx.length) continue;
      idx.forEach((i) => { inPack[S.rows[i].mod] = pack.name; });
      groups.push(groupHtml(pack.name, `${pack.kind || "mixed"} pack · ${idx.length} mod${idx.length === 1 ? "" : "s"}`, idx, pack));
    }
    const loose = S.rows.map((r, i) => (r.mod in inPack ? -1 : i)).filter((i) => i >= 0);
    groups.push(groupHtml(flux() ? `${mlabel()} mods` : "Individual mods", S.rows.length ? (flux() ? `up to 8 · ${S.rows.length} armed` : "not in a pack") : "nothing armed yet", loose, null));
    $("aGroups").innerHTML = groups.join("");
    renderSide();
    if (S.pick) renderPicker();
    fitFrame();
  }
  function renderSide() {
    if (flux()) return renderFluxSide();
    const m = S.mirror || {}, c = m.counts || {};
    const labels = m.labels || [];
    const tokens = S.rows.filter((r) => r.on !== false).reduce((n, r) => n + ((S.byName[r.mod] || {}).tokens || 0), 0);
    const meter = (name, value, cap, text) => `<div class="meter${value > cap ? " over" : ""}">${name} <b>${text}</b><i><span style="width:${Math.min(100, (value / cap) * 100)}%"></span></i></div>`;
    const ctl = m.controls || {};
    const optText = OPTIONS.map(([k, , ch]) => (ch.find(([v]) => String(v) === String(ctl[k])) || ch[0])[1]).join(" · ");
    $("aSide").innerHTML = `
      <div class="sidebox"><div class="row"><span class="cap">Reference order</span><span class="grow"></span><button class="small" data-act="copy">Copy</button></div>
        <span class="small muted">What the model reads, in order, and the label to write. ${esc(ownText()) || "A start image or references of your own come first and move these up."}</span>
        ${labels.length ? labels.map((l) => { const base = l.mod.replace(/ \(soundtrack\)$/, ""), it = S.byName[base];
          const span = spanOf(l);
          return `<div class="aref" draggable="true" data-mod="${esc(base)}" data-st="${SOUND.test(l.mod) ? 1 : ""}" data-word="${l.word}" title="Drag to change the order">${thumb(it) ? `<img src="${thumb(it)}" alt="">` : `<span class="ph"></span>`}<div><span class="lchip${l.word === "Audio" ? " au" : ""}">${esc(span)}</span> ${esc(l.mod.split("/").pop())}</div></div>`; }).join("")
          : `<span class="small muted">Nothing armed.</span>`}</div>
      <div class="sidebox"><div class="row"><span class="cap">Cast</span><span class="grow"></span><button class="small" data-act="castview" title="Set up who each mod or pack is">Cast tab</button></div>
        <span class="small muted">${m.cast ? "Writes subject_definitions, the summary's task line and retention_analysis for the armed mods, from their cast. A pack is one subject." : "Nothing armed has a subject yet: arm a character pack, or give mods a cast on the Cast tab."}</span>
        <div class="row"><button class="small primary" data-act="castins"${m.cast ? "" : " disabled"} title="Replace those three sections in the prompt box (or fill it when it's empty), keeping the rest">Insert</button><button class="small" data-act="castwin"${m.cast ? "" : " disabled"} title="Add them as the next sliding window">Append window</button><button class="small" data-act="castcopy"${m.cast ? "" : " disabled"}>Copy</button></div></div>
      <div class="sidebox"><span class="cap">Limits</span>
        ${meter("Pictures", c.images || 0, 9, `${c.images || 0} / 9`)}
        ${meter("Video", c.video_seconds || 0, 15, `${(c.video_seconds || 0).toFixed(1)} / 15 s`)}
        ${meter("Audio", c.audio_seconds || 0, 15, `${(c.audio_seconds || 0).toFixed(1)} / 15 s`)}
        <span class="small muted">${tokens.toLocaleString()} tokens from mods · MiniMax's documented budget; more can work</span></div>
      <div class="sidebox"><span class="cap">Options</span>
        ${S.options ? OPTIONS.map(([k, label, ch]) => `<label class="fld">${esc(label)}<select data-opt="${k}">${ch.map(([v, l]) => `<option value="${v}"${String(ctl[k]) === String(v) ? " selected" : ""}>${l}</option>`).join("")}</select></label>`).join("") + `<div class="row"><button class="small primary" data-act="optsave">Apply</button><button class="small" data-act="opts">Cancel</button></div>`
          : `<span class="small muted">${esc(optText)}</span><button class="small" data-act="opts" style="align-self:flex-start">Change…</button>`}
        <label class="inline small"><input type="checkbox" data-act="share"${m.share ? " checked" : ""}> Also use for Showrunner, Deepy and API tasks</label></div>`;
  }

  // 1.9: the Generator page's prompt box (as the Prompt Builder finds it), and writing the cast into it.
  function promptBox() {
    try {
      const doc = window.parent.document;
      for (const id of ["wangp-prompt-advanced", "wangp-prompt-wizard"]) {
        const el = doc.querySelector(`#${id} textarea`);
        if (el && el.offsetParent !== null) return el;
      }
      return doc.querySelector("#wangp-prompt-advanced textarea") || doc.querySelector("#wangp-prompt-wizard textarea");
    } catch (_) { return null; }
  }
  function setPrompt(el, text) {
    el.value = text;
    el.dispatchEvent(new ((el.ownerDocument.defaultView || window).Event)("input", { bubbles: true }));
  }
  // The six sections, as the official Ref2VA guide writes them: a plain heading with its colon on its own line (or
  // with its text after it), no closing line. Older prompts wrapped them in <name> ... </name> tags; those are read too.
  const HEADS = ["subject_definitions", "summary", "retention_analysis", "detailed_description", "overall_soundscape", "non_diegetic_music"];
  const CAST_SECTIONS = HEADS.slice(0, 3);
  const HEAD_RE = new RegExp(`^\\s*(${HEADS.join("|")})\\s*:`), OPEN_RE = new RegExp(`^\\s*<(${HEADS.join("|")})>\\s*$`),
        CLOSE_RE = new RegExp(`^\\s*</(${HEADS.join("|")})>\\s*$`);
  function sectionsOf(win) {
    const segs = [];
    let cur = { name: null, lines: [] };
    for (const line of win.split("\n")) {
      const m = line.match(HEAD_RE) || line.match(OPEN_RE), end = line.match(CLOSE_RE);
      if (m) { segs.push(cur); cur = { name: m[1], lines: [line] }; }
      else if (end) { cur.lines.push(line); segs.push(cur); cur = { name: null, lines: [] }; }
      else cur.lines.push(line);
    }
    segs.push(cur);
    return segs.filter((s) => s.lines.length);
  }
  // Insert: in every window that has any of the three sections, they're replaced by the cast's (the rest of the
  // window is kept); when none has them, they go at the top of the first window, after its [/...] command line.
  function placeCast(current, block) {
    if (!current.trim()) return block;
    const windows = current.split(/\n[ \t]*\n/);
    let placed = false;
    const out = windows.map((w) => {
      const segs = sectionsOf(w);
      if (!segs.some((s) => CAST_SECTIONS.includes(s.name))) return w;
      placed = true;
      const lines = [];
      let done = false;
      for (const s of segs) {
        if (CAST_SECTIONS.includes(s.name)) { if (!done) { lines.push(block); done = true; } continue; }
        lines.push(...s.lines);
      }
      return lines.join("\n");
    });
    if (!placed) {
      const lines = out[0].split("\n");
      let head = 0;
      while (head < lines.length && /^\s*\[\//.test(lines[head])) head++;
      out[0] = lines.slice(0, head).concat([block], lines.slice(head)).join("\n");
    }
    return out.join("\n\n");
  }

  // 1.6.8: the Generator form's own references, which take the first numbers.
  function ownText() {
    const own = (S.mirror && S.mirror.own) || {}, parts = [];
    for (const w of ["Picture", "Video", "Audio"]) { const n = +(own[w] || 0); if (n) parts.push(n === 1 ? `<${w} 1>` : `<${w} 1–${n}>`); }
    return parts.length ? `Your own references come first: ${parts.join(", ")}.` : "";
  }
  function refRows(labels) {
    return labels.length ? labels.map((l) => { const base = l.mod.replace(SOUND, ""), it = S.byName[base];
      return `<div class="aref" draggable="true" data-mod="${esc(base)}" data-st="${SOUND.test(l.mod) ? 1 : ""}" data-word="${esc(l.word)}" title="Drag to change the order">${thumb(it) ? `<img src="${thumb(it)}" alt="">` : `<span class="ph"></span>`}<div><span class="lchip${l.word === "Audio" ? " au" : ""}">${esc(spanOf(l))}</span> ${esc(l.mod.split("/").pop().replace(SOUND, S.model === "magi2" ? " (voice)" : " (soundtrack)"))}</div></div>`; }).join("")
      : `<span class="small muted">Nothing armed.</span>`;
  }
  function renderFluxSide() {
    const m = S.mirror || {}, c = m.counts || {};
    if (S.model === "magi2") {
      $("aSide").innerHTML = `
      <div class="sidebox"><div class="row"><span class="cap">Reference order</span><span class="grow"></span><button class="small" data-act="copy">Copy</button></div>
        <span class="small muted">Your own references come first, then each mod's pictures, and its voice after your own audio. Write <b>&lt;name&gt;</b> in the prompt for all of a mod's pictures and its voice, or the labels shown (MAGI-2's ref_N works too).</span>
        ${refRows(m.labels || [])}</div>
      <div class="sidebox"><span class="cap">Size</span>
        <span class="small">${c.images || 0} of 50 reference pictures${c.voices ? ` · ${c.voices} voice${c.voices === 1 ? "" : "s"}, ${c.voice_seconds}s of MAGI-2's 60` : ""} · ${(c.tokens || 0).toLocaleString()} tokens</span>
        <span class="small muted">Strength below 1 softens a mod's pictures, for a looser likeness.</span></div>`;
      return;
    }
    $("aSide").innerHTML = `
      <div class="sidebox"><div class="row"><span class="cap">Reference order</span><span class="grow"></span><button class="small" data-act="copy">Copy</button></div>
        <span class="small muted">Flux mods come after the generation's own references: +1 is the first reference after yours. The console logs each mod's exact label.</span>
        ${refRows(m.labels || [])}</div>
      <div class="sidebox"><span class="cap">Size</span>
        <span class="small">${c.images || 0} reference picture${c.images === 1 ? "" : "s"} · ${(c.tokens || 0).toLocaleString()} tokens</span>
        <span class="small muted">The token budget is set on the Generator page's Flux panel.</span></div>`;
  }

  // ---------------------------------------------------------------- the picker
  function openPicker() { S.pick = { tab: "mods", q: "", kind: "", folder: "", sel: new Set() }; $("aPicker").hidden = false; renderPicker(); fitFrame(); }
  function closePicker() { S.pick = null; $("aPicker").hidden = true; fitFrame(); }
  function renderPicker() {
    const p = S.pick, armed = new Set(S.rows.map((r) => r.mod));
    const oldBody = $("aPicker").querySelector(".pbody"), keepTop = oldBody ? oldBody.scrollTop : 0;
    const q = p.q.toLowerCase();
    const list = S.items.filter((it) => (!p.kind || it.kind === p.kind) && (!p.folder || it.folder === p.folder || it.folder.startsWith(p.folder + "/"))
      && (!q || (it.name + " " + (it.description || "") + " " + (it.concept || "")).toLowerCase().includes(q)));
    const recent = q || p.kind || p.folder ? [] : [...S.items].sort((a, b) => b.mtime - a.mtime).slice(0, 6);
    // 1.6.4: a mod shows once: under Recent, or in the list below, not both (two cards of one mod looked like two mods)
    const rest = recent.length ? list.filter((it) => !recent.includes(it)) : list;
    const folders = [...new Set(S.items.map((i) => i.folder).filter(Boolean))].sort();
    const pc = (it) => { const a = armed.has(it.name), on = p.sel.has(it.name);
      return `<label class="pcard${on ? " on" : ""}${a ? " armed" : ""}"${a ? "" : ` draggable="true" data-drag="${esc(it.name)}"`}><input type="checkbox" data-pick="${esc(it.name)}"${on ? " checked" : ""}${a ? " disabled" : ""} aria-label="${esc(it.name)}">
        ${thumb(it) ? `<img src="${thumb(it)}" alt="">` : `<span class="ph"></span>`}<span class="t">${esc(it.leaf)}<span>${a ? "✓ Armed" : esc([it.kind, it.length].join(" · "))}</span></span></label>`; };
    const sel = [...p.sel].map((n) => S.byName[n]).filter(Boolean);
    const addTok = sel.reduce((n, it) => n + (it.tokens || 0), 0);
    $("aPicker").innerHTML = `<header><strong>Arm ${flux() ? mlabel() + " " : ""}mods</strong><span class="small muted">${flux() ? "right-click one to arm it now" : "into Individual mods · right-click one to arm it now"}</span><span class="grow"></span><button class="small" data-act="pclose" aria-label="Close">✕</button></header>
      <div class="pbody">
        ${flux() ? "" : `<div class="seg"><button class="small${p.tab === "mods" ? " on" : ""}" data-ptab="mods">Mods</button><button class="small${p.tab === "packs" ? " on" : ""}" data-ptab="packs">Packs</button></div>`}
        ${p.tab === "mods" ? `
        <input type="search" id="aPickQ" placeholder="Search name, folder or description" value="${esc(p.q)}">
        <div class="row">${flux() ? "" : `<div class="seg">${[["", "All"], ["image", "Image"], ["video", "Video"], ["audio", "Audio"]].map(([k, l]) => `<button class="small${p.kind === k ? " on" : ""}" data-pkind="${k}">${l}</button>`).join("")}</div>`}
          <select class="small" id="aPickF" aria-label="Folder"><option value="">All folders</option>${folders.map((f) => `<option${f === p.folder ? " selected" : ""}>${esc(f)}</option>`).join("")}</select></div>
        ${recent.length ? `<span class="cap">Recent</span><div class="pgrid">${recent.map(pc).join("")}</div>` : ""}
        <span class="cap">${q || p.kind || p.folder ? "Found" : recent.length ? "Other mods" : "All mods"} · ${rest.length}</span><div class="pgrid">${rest.map(pc).join("")}</div>`
        : (S.packList.length ? S.packList.map((n) => `<div class="prow"><strong class="grow">${esc(n)}</strong><button class="small" data-padd="${esc(n)}">Add</button><button class="small" data-prep="${esc(n)}">Replace all</button></div>`).join("") : `<span class="small muted">No packs yet.</span>`)}
      </div>
      ${p.tab === "mods" ? `<footer><span class="small muted">${sel.length} selected${sel.length ? ` · +${addTok.toLocaleString()} tokens` : ""}</span><span class="grow"></span>
        <span class="small muted">or drag one onto the page</span><button class="small" data-act="psel0">Clear selection</button><button class="primary" data-act="parm"${sel.length ? "" : " disabled"}>Arm ${sel.length || ""}</button></footer>` : ""}`;
    const body = $("aPicker").querySelector(".pbody");
    if (body) body.scrollTop = keepTop;
  }
  function packBridge(name, replace) {
    if (!write("rs-pack-bridge", JSON.stringify({ name, replace: !!replace, at: Date.now() }))) {
      toast("The Generator page's Refmods panel isn't on this page.", true); return;
    }
    toast(replace ? `Replacing the armed mods with ${name}…` : `Adding ${name}…`);
    S.lastEdit = 0;
  }

  // ---------------------------------------------------------------- arming from elsewhere (Library, drops, menus)
  function arm(names, model) {
    if (model && model !== S.model) setModel(model);
    const b = box(MODELS[S.model].state);
    if (!b) { send({ op: "refresh" }); return 0; }
    if (!b.value) { send({ op: "refresh" }); toast("Connecting to the Generator page's panel… try again in a moment."); return 0; }
    if (Date.now() - S.lastEdit >= 1500) poll();
    const add = names.filter((n) => S.byName[n] && !S.rows.some((r) => r.mod === n));
    if (!add.length) { toast(names.some((n) => S.byName[n]) ? "Already armed." : "That mod can't be armed here."); return 0; }
    if (flux() && S.rows.length + add.length > 8) { toast(`The ${mlabel()} panel takes up to 8 mods.`, true); return 0; }
    edit(() => add.forEach((n) => S.rows.push(flux() ? { mod: n, strength: 1 } : withDefaults(n, { mod: n, strength: 1, as_video: false, use_audio: true }))), true);
    toast(`Armed ${add.length} mod${add.length === 1 ? "" : "s"}.`);
    return add.length;
  }
  // 1.6.4: mods deleted in the Library come out of the armed rows too (a row left behind pointed at whatever mod
  // later took the same name). `names` are mod names or folders (everything under a folder goes).
  // 1.9: a mod's own saved settings (Save as this mod's default) when it's armed.
  function withDefaults(name, row) {
    const d = (S.byName[name] || {}).defaults;
    if (!d) return row;
    if (d.strength != null) row.strength = d.strength;
    if (d.send_as === "video") row.as_video = true;
    else if (d.send_as === "sheet" || d.send_as === "group") row.send_as = d.send_as;
    if (d.influence_pct != null && d.influence_pct < 100) row.influence_pct = d.influence_pct;
    if (d.use_audio === false) row.use_audio = false;
    if (d.clean) row.clean = true;
    return row;
  }
  function currentSettings(r) {
    return { send_as: r.send_as === "sheet" || r.send_as === "group" ? r.send_as : r.as_video ? "video" : "pictures",
             strength: r.strength, influence_pct: r.influence_pct == null ? 100 : r.influence_pct,
             use_audio: r.use_audio !== false, clean: !!r.clean };
  }
  function drop(names, model) {
    model = MODELS[model] ? model : "h3";
    const st = box(MODELS[model].state);
    if (!st || !st.value) return 0;
    let rows;
    try { rows = JSON.parse(st.value).rows || []; } catch (_) { return 0; }
    const gone = (mod) => names.some((n) => mod === n || mod.startsWith(n + "/"));
    const keep = rows.filter((r) => !gone(r.mod));
    if (keep.length === rows.length) return 0;
    write(MODELS[model].bridge, JSON.stringify({ op: "set", rows: keep, at: Date.now() }));
    if (model === S.model) { S.rows = keep.map((r) => Object.assign({}, r)); S.lastEdit = Date.now(); render(); }
    return rows.length - keep.length;
  }
  function disarm(name) { const i = S.rows.findIndex((r) => r.mod === name); if (i >= 0) edit(() => S.rows.splice(i, 1), true); }
  RS.arm = { arm, disarm, drop, has: (name, model) => (!model || model === S.model) && S.rows.some((r) => r.mod === name), model: () => S.model };

  // A right-click menu: items are [label, fn] pairs, "-" for a line, or [label] for a heading.
  RS.menu = function (e, items) {
    e.preventDefault();
    let m = document.getElementById("rsMenu");
    if (!m) {
      m = document.createElement("div"); m.id = "rsMenu"; m.className = "ctxmenu"; m.setAttribute("role", "menu");
      document.body.appendChild(m);
      const close = () => { m.hidden = true; };
      document.addEventListener("click", close); document.addEventListener("scroll", close, true);
      window.addEventListener("blur", close); document.addEventListener("keydown", (k) => { if (k.key === "Escape") close(); });
      m.addEventListener("click", (k) => { const b = k.target.closest("button"); if (b && m._fns[b.dataset.n]) m._fns[b.dataset.n](); });
    }
    m._fns = [];
    m.innerHTML = items.filter(Boolean).map((it) => it === "-" ? `<hr>` : it.length === 1 ? `<span class="cap">${esc(it[0])}</span>`
      : `<button role="menuitem" data-n="${m._fns.push(it[1]) - 1}"${it[2] ? " disabled" : ""}>${esc(it[0])}</button>`).join("");
    m.hidden = false;
    // Studio's page zoom scales position:fixed boxes, so work in its units.
    const z = RS.pageZoom ? RS.pageZoom() : 1, w = m.offsetWidth, h = m.offsetHeight, W = innerWidth / z, H = innerHeight / z;
    m.style.left = Math.max(4, Math.min(e.clientX / z, W - w - 4)) + "px";
    m.style.top = Math.max(4, Math.min(e.clientY / z, H - h - 4)) + "px";
  };
  function addMenuItems() {
    return [["Arm a mod…", openPicker]].concat(!flux() && S.packList.length ? ["-", ["Add a pack"]] : [],
      flux() ? [] : S.packList.map((n) => [n, () => packBridge(n, false)]));
  }
  function cardMenu(e, i) {
    const r = S.rows[i], at = entryOf(r.mod, false), on = r.on !== false;
    const front = at ? (at.word === "+" ? "+1" : at.word + " " + (1 + ownOf(at.word))) : "";
    RS.menu(e, [
      [r.mod.split("/").pop()],
      at && at.i > 0 ? ["Move to the front (" + front + ")", () => edit(() => moveTo(r.mod, false, 0), true)] : null,
      at && at.i > 0 ? ["Move earlier", () => edit(() => moveTo(r.mod, false, at.i - 1), true)] : null,
      at && at.i < at.list.length - 1 ? ["Move later", () => edit(() => moveTo(r.mod, false, at.i + 1), true)] : null,
      flux() ? null : [on ? "Turn off" : "Turn on", () => edit(() => { if (on) r.on = false; else delete r.on; }, true)],
      ["Remove", () => edit(() => S.rows.splice(i, 1), true)],
      "-",
    ].concat(addMenuItems()));
  }
  // Drag and drop: a card onto a card swaps their places in the reference order (and on the page); a row of the
  // reference order onto another moves it there; a mod from the picker, or from the Library onto the Arm tab, arms it.
  function swapOrder(i, j) {
    const a = S.rows[i], b = S.rows[j];
    const ea = entryOf(a.mod, false), eb = entryOf(b.mod, false);
    if (ea && eb && ea.word === eb.word) {
      [ea.list[ea.i], ea.list[eb.i]] = [ea.list[eb.i], ea.list[ea.i]];
      pin(ea.g);
    } else if (ea && eb) toast(`Only mods of one kind share an order: ${ea.word} and ${eb.word} labels are counted separately.`);
    S.rows[i] = b; S.rows[j] = a;
  }
  function wireDrag() {
    let from = null, downOn = null;
    const view = $("view-arm");
    view.addEventListener("mousedown", (e) => { downOn = e.target; }, true);
    view.addEventListener("dragstart", (e) => {
      if (downOn && downOn.closest("input[type=range], select, button, input[type=search]")) { e.preventDefault(); return; }
      const c = e.target.closest(".acard"), ref = e.target.closest(".aref"), pc = e.target.closest("[data-drag]");
      if (c) from = { card: +c.dataset.i };
      else if (ref) from = { ref: ref.dataset.mod, st: !!ref.dataset.st, word: ref.dataset.word };
      else if (pc) from = { pick: pc.dataset.drag };
      else return;
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setData("text/x-rs-arm", "1");
      (c || ref || pc).classList.add("dragging");
    });
    view.addEventListener("dragend", () => { from = null; view.querySelectorAll(".dragging,.dropon").forEach((x) => x.classList.remove("dragging", "dropon")); });
    const target = (e) => {
      if (!from) return null;
      if (from.card != null) return e.target.closest(".acard");
      if (from.ref) { const t = e.target.closest(".aref"); return t && t.dataset.word === from.word ? t : null; }
      if (from.pick) return e.target.closest("#aGroups");
      return null;
    };
    view.addEventListener("dragover", (e) => {
      const t = target(e);
      view.querySelectorAll(".dropon").forEach((x) => { if (x !== t) x.classList.remove("dropon"); });
      if (t) { e.preventDefault(); t.classList.add("dropon"); }
    });
    view.addEventListener("drop", (e) => {
      const t = target(e); if (!t) return;
      e.preventDefault();
      if (from.card != null) { const j = +t.dataset.i; if (j !== from.card) edit(() => swapOrder(from.card, j), true); }
      else if (from.ref) { const to = entryOf(t.dataset.mod, !!t.dataset.st); if (to) edit(() => moveTo(from.ref, from.st, to.i), true); }
      else if (from.pick) { arm([from.pick]); if (S.pick) renderPicker(); }
    });
    // Library cards dropped on the Arm tab button
    const tab = document.querySelector('[data-view="arm"]');
    if (tab) {
      tab.addEventListener("dragover", (e) => { if (e.dataTransfer.types.includes("text/plain")) { e.preventDefault(); tab.classList.add("dropon"); } });
      tab.addEventListener("dragleave", () => tab.classList.remove("dropon"));
      tab.addEventListener("drop", (e) => {
        tab.classList.remove("dropon");
        let ids = [];
        try { ids = JSON.parse(e.dataTransfer.getData("text/plain")); } catch (_) { return; }
        if (!Array.isArray(ids)) return;
        e.preventDefault();
        arm(ids.filter((id) => String(id).startsWith("h3:")).map((id) => String(id).slice(3)));
      });
    }
  }

  // ---------------------------------------------------------------- events
  function rowOf(el) { const c = el.closest(".acard"); return c ? +c.dataset.i : -1; }
  function wire() {
    const groups = $("aGroups");
    groups.addEventListener("input", (e) => {
      const k = e.target.dataset.k, i = rowOf(e.target);
      if ((k === "strength" || k === "influence_pct") && i >= 0) {
        e.target.nextElementSibling.textContent = k === "strength" ? Number(e.target.value).toFixed(2) : e.target.value;
        S.lastEdit = Date.now();
      }
      if (e.target.dataset.pack) { e.target.nextElementSibling.textContent = e.target.value; S.lastEdit = Date.now(); }
    });
    groups.addEventListener("change", (e) => {
      const t = e.target, k = t.dataset.k, i = rowOf(t);
      if (t.dataset.pack) {
        const pack = S.packs.find((p) => p.name === t.dataset.pack);
        if (pack) pack.influence = +t.value;
        S.lastEdit = Date.now();
        send({ op: "pack", name: t.dataset.pack, influence: +t.value });
        return;
      }
      if (t.dataset.packon) {
        const pack = S.packs.find((p) => p.name === t.dataset.packon);
        edit(() => S.rows.forEach((r) => { if (pack && (pack.members || []).includes(r.mod)) { if (t.checked) delete r.on; else r.on = false; } }), true);
        return;
      }
      if (i < 0) return;
      const r = S.rows[i];
      if (k === "clean") { edit(() => { if (t.checked) r.clean = true; else delete r.clean; }, true); return; }
      edit(() => {
        if (k === "on") { if (t.checked) delete r.on; else r.on = false; }
        else if (k === "strength") r.strength = +t.value;
        else if (k === "influence_pct") { if (+t.value >= 100) delete r.influence_pct; else r.influence_pct = +t.value; }
        else if (k === "send_as") { r.as_video = t.value === "video"; if (t.value === "sheet" || t.value === "group") r.send_as = t.value; else delete r.send_as; delete r.label; }
        else if (k === "tag") {
          const st = !!t.dataset.st, labels = (S.mirror && S.mirror.labels) || [];
          const me = labels.find((l) => l.mod === (st ? r.mod + " (soundtrack)" : r.mod));
          if (t.value === "auto") { if (st) delete r.audio_label; else delete r.label; }
          else {
            const n = +t.value;
            // A mod already pinned to that tag swaps to this one's place.
            for (const l of labels) {
              if (!me || l === me || l.word !== me.word) continue;
              const ost = SOUND.test(l.mod), o = S.rows.find((x) => x.mod === l.mod.replace(SOUND, ""));
              if (o && (ost ? o.audio_label : o.label) === n) { if (ost) o.audio_label = me.first; else o.label = me.first; }
            }
            if (st) r.audio_label = n; else r.label = n;
          }
          relabel();
        }
        else if (k === "use_audio") { r.use_audio = t.value === "1"; if (!r.use_audio) delete r.audio_label; }
      }, k === "on" || k === "tag");
    });
    groups.addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.act === "pick") { openPicker(); return; }
      const i = rowOf(b); if (i < 0) return;
      if (b.dataset.k === "more") { S.open[S.rows[i].mod] = !S.open[S.rows[i].mod]; render(); }
      if (b.dataset.k === "remove") edit(() => S.rows.splice(i, 1), true);
      if (b.dataset.k === "savedef" || b.dataset.k === "cleardef") {
        const r = S.rows[i], it = S.byName[r.mod];
        if (!it) return toast("That mod isn't in your mods folder.", true);
        b.disabled = true;
        RS.act(api("mod_defaults", { id: it.id, defaults: b.dataset.k === "savedef" ? currentSettings(r) : null }),
               async () => { await loadItems(); render(); });
      }
    });
    $("aSide").addEventListener("click", async (e) => {
      const b = e.target.closest("button"); if (!b) return;
      const act = b.dataset.act;
      if (act === "copy") {
        const text = ((S.mirror && S.mirror.labels) || []).map((l) => `${l.word === "+" ? spanOf(l) : l.first === l.last ? `<${l.word} ${l.first}>` : `<${l.word} ${l.first}>–<${l.word} ${l.last}>`} ${l.mod.split("/").pop()}`).join("\n");
        try { await navigator.clipboard.writeText(text); toast("Copied the reference order."); } catch (_) { toast("Couldn't reach the clipboard.", true); }
      }
      if (act === "opts") { S.options = !S.options; renderSide(); fitFrame(); }
      if (act === "castview") { if (RS.compact) openStudio("cast"); else RS.show("cast"); }
      if (act === "castcopy" && S.mirror && S.mirror.cast) {
        try { await navigator.clipboard.writeText(S.mirror.cast); toast("Copied the cast sections."); } catch (_) { toast("Couldn't reach the clipboard.", true); }
      }
      if ((act === "castins" || act === "castwin") && S.mirror && S.mirror.cast) {
        const boxEl = promptBox();
        if (!boxEl) return toast("Couldn't reach the Generator page's prompt box.", true);
        const now = boxEl.value || "", block = S.mirror.cast;
        setPrompt(boxEl, act === "castins" ? placeCast(now, block) : (now.trim() ? now.replace(/\s+$/, "") + "\n\n" + block : block));
        toast(act === "castins" ? "Cast written into the prompt." : "Cast added as the next window.");
      }
      if (act === "optsave") {
        const ctl = Object.assign({}, (S.mirror && S.mirror.controls) || {});
        $("aSide").querySelectorAll("[data-opt]").forEach((sel) => { ctl[sel.dataset.opt] = sel.value === "true" ? true : sel.value === "false" ? false : sel.value; });
        S.options = false; S.lastEdit = Date.now();
        send({ op: "set", rows: cleanRows(), controls: ctl }); renderSide();
      }
    });
    $("aSide").addEventListener("change", (e) => { if (e.target.dataset.act === "share") send({ op: "share", on: e.target.checked }); });
    const pk = $("aPicker");
    pk.addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      const p = S.pick; if (!p) return;
      if (b.dataset.act === "pclose") return closePicker();
      if (b.dataset.ptab) { p.tab = b.dataset.ptab; renderPicker(); }
      if (b.dataset.pkind != null) { p.kind = b.dataset.pkind; renderPicker(); }
      if (b.dataset.act === "psel0") { p.sel.clear(); renderPicker(); }
      if (b.dataset.padd) { packBridge(b.dataset.padd, false); closePicker(); }
      if (b.dataset.prep) { packBridge(b.dataset.prep, true); closePicker(); }
      if (b.dataset.act === "parm") {
        if (arm([...p.sel])) { p.sel.clear(); renderPicker(); }
      }
    });
    pk.addEventListener("change", (e) => {
      const p = S.pick; if (!p) return;
      if (e.target.dataset.pick) { if (e.target.checked) p.sel.add(e.target.dataset.pick); else p.sel.delete(e.target.dataset.pick); renderPicker(); }
      if (e.target.id === "aPickF") { p.folder = e.target.value; renderPicker(); }
    });
    pk.addEventListener("input", (e) => {
      if (e.target.id === "aPickQ") { S.pick.q = e.target.value; const pos = e.target.selectionStart; renderPicker(); const q = $("aPickQ"); q.focus(); q.setSelectionRange(pos, pos); }
    });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && S.pick) { closePicker(); e.preventDefault(); } });
    $("view-arm").addEventListener("contextmenu", (e) => {
      if (e.target.closest("select, textarea, input[type=search], input:not([type]), input[type=text]")) return;
      const pc = e.target.closest("#aPicker .pcard");
      if (pc) {
        const name = pc.querySelector("[data-pick]").dataset.pick, armed = S.rows.some((r) => r.mod === name), p = S.pick;
        RS.menu(e, [[name.split("/").pop()],
          armed ? ["Disarm", () => { disarm(name); if (S.pick) renderPicker(); }] : ["Arm now", () => { arm([name]); if (S.pick) renderPicker(); }],
          armed ? null : [p && p.sel.has(name) ? "Unselect" : "Select", () => { if (p.sel.has(name)) p.sel.delete(name); else p.sel.add(name); renderPicker(); }]]);
        return;
      }
      if (e.target.closest("#aPicker")) return;
      const c = e.target.closest(".acard");
      if (c) cardMenu(e, +c.dataset.i);
      else RS.menu(e, addMenuItems());
    });
    wireDrag();
    $("aAdd").addEventListener("click", openPicker);
    $("aPackAdd").addEventListener("click", () => { const n = $("aPack").value; if (n) packBridge(n, false); else toast("Pick a pack first."); });
    $("aPackReplace").addEventListener("click", () => { const n = $("aPack").value; if (n) packBridge(n, true); else toast("Pick a pack first."); });
    $("aSave").addEventListener("click", () => {
      const n = $("aPackName").value.trim() || $("aPack").value;
      if (!n) { toast("Type a name for the pack first.", true); $("aPackName").focus(); return; }
      if (send({ op: "save_pack", name: n })) { toast(`Saving the armed mods as ${n}…`); setTimeout(loadItems, 1500); }
    });
    $("aRefresh").addEventListener("click", async () => {
      const b = $("aRefresh"); b.disabled = true;
      await loadItems();
      S.raw = null; S.lastEdit = 0;
      if (box(MODELS[S.model].state)) send({ op: "refresh" });
      render(); if (S.pick) renderPicker();
      b.disabled = false;
      toast(`Mod list refreshed: ${S.items.length} ${mlabel()} mod${S.items.length === 1 ? "" : "s"}.`);
    });
    // 1.6.8: references loaded on the Generator form move the mods' numbers, so moving the pointer onto the panel
    // re-reads them (at most every few seconds, never in the middle of an edit).
    document.documentElement.addEventListener("pointerenter", () => {
      if (Date.now() - S.lastEdit < 2000 || Date.now() - (S.lastAsk || 0) < 4000 || !(box(MODELS[S.model].state) || {}).value) return;
      S.lastAsk = Date.now();
      send({ op: "refresh" });
    });
    // Coming back to the page (another tab, Create, the Library) picks up new mods quietly.
    document.addEventListener("visibilitychange", () => { if (!document.hidden) loadItems().then(() => { render(); if (S.pick) renderPicker(); }); });
    RS.armed($("aClear"), () => edit(() => { S.rows = []; }, true));
    $("aStudio").addEventListener("click", () => openStudio("arm"));
  }
  // The Generator page's panel has no tabs of its own: its Studio buttons open Refmods Studio's tab on a page.
  function openStudio(view) {
    {
      try {
        RS.store("refmods.armModel", S.model);
        RS.store("refmods.view", view);
        RS.store("refmods.goto", view + "|" + Date.now());
        const d = window.parent.document;
        const tab = [...d.querySelectorAll("button[role=tab]")].find((t) => t.textContent.trim() === "Refmods Studio");
        if (!tab) { toast("Couldn't find the Refmods Studio tab.", true); return; }
        tab.click();
        setTimeout(() => { const sub = [...d.querySelectorAll(".rs-studio-tabs button[role=tab]")].find((t) => t.textContent.trim() === "Refmods"); if (sub) sub.click(); }, 150);
      } catch (_) { toast("Couldn't reach WanGP's tabs.", true); }
    }
  }

  // In the Generator page's panel the page is as tall as its content, so WanGP's own page scrolls, not this one.
  function fitFrame() {
    if (!RS.compact) return;
    try { const f = window.frameElement; if (f) f.style.height = Math.max(S.pick ? 640 : 160, document.getElementById("app").scrollHeight + 8) + "px"; } catch (_) { /* on its own */ }
  }

  RS.views.arm = {
    async init() {
      wire();
      await loadItems();
      if (RS.compact) { $("aStudio").hidden = false; $("aModel").hidden = true; }
      $("aModel").addEventListener("click", (e) => { const b = e.target.closest("[data-model]"); if (b) setModel(b.dataset.model); });
      syncBar();
      if (!RS.compact) window.addEventListener("storage", (e) => { if (e.key === "refmods.armModel" && MODELS[e.newValue]) setModel(e.newValue); });
      poll();
      setInterval(poll, 700);
      if (window.ResizeObserver) new ResizeObserver(fitFrame).observe(document.getElementById("app"));
    },
    show() { S.raw = null; poll(); render(); },
    refresh() { loadItems().then(render); },
  };
})();
