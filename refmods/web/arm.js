/* Refmods Studio: the Arm page (1.2). Shows and edits what the Generator page's Refmods panel has armed.
   The panel keeps the armed list in the session; it writes a copy into a hidden box on the page (#rs-arm-state)
   every time it changes, and takes commands from another (#rs-arm-bridge). This page, in Studio and in compact
   form inside the panel itself, reads the one and writes the other, so every copy shows the same list. */
(function () {
  "use strict";
  const RS = window.RS, $ = RS.$, esc = RS.esc, enc = RS.enc, api = RS.api, toast = RS.toast;
  const S = { raw: null, mirror: null, rows: [], packs: [], items: [], byName: {}, packList: [],
              lastEdit: 0, timer: null, open: {}, pick: null, options: false, asked: false };
  const SEND_AS = [["pictures", "separate pictures"], ["sheet", "contact sheet"], ["video", "one video"]];
  const OPTIONS = [
    ["fit_to_output", "Fit mods to the output size", [[true, "on"], [false, "off"]]],
    ["shrink_method", "Shrink method", [["reencode", "re-encode"], ["fast", "fast"]]],
    ["phase1_mods", "Mods in phase 1 (two-phase)", [["fit", "fit to phase 1"], ["full", "full size"]]],
    ["phase2_mods", "Mods in phase 2 (two-phase)", [["full", "full"], ["tile", "fit to tile"], ["off", "off"]]],
    ["window_mode", "Video mods on sliding windows 2, 3…", [["still", "first frame as a still"], ["full", "whole clip"], ["first", "first window only"]]],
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
    if (write("rs-arm-bridge", JSON.stringify(Object.assign({}, cmd, { at: Date.now() })))) return true;
    toast("The Generator page's Refmods panel isn't on this page. Open WanGP's Generator page with a MiniMax H3 model once.", true);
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
    const b = box("rs-arm-state");
    if (!b) { $("aSync").textContent = "Not connected: open WanGP's Generator page with a MiniMax H3 model"; return; }
    $("aSync").textContent = RS.compact ? "" : "● In sync with the Generator page's Refmods panel";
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
      S.items = (r.items || []).filter((i) => i.model === "h3");
      S.byName = {}; S.items.forEach((i) => { S.byName[i.name] = i; });
    } catch (_) { /* shown as names only */ }
    try {
      const p = await api("packs");
      S.packList = (p.packs || []).map((x) => x.name);
      RS.options($("aPack"), [["", "packs"]].concat(S.packList), $("aPack").value);
    } catch (_) { /* none */ }
  }
  const thumb = (it) => it && it.thumb ? `api/thumb?id=${enc(it.id)}&v=${Math.round(it.mtime)}${it.custom_preview ? "c" : ""}` : "";
  const pictures = (it) => (it && it.kind === "image" ? (parseInt(it.length, 10) || 1) : 1);
  const isAudio = (it) => it && it.kind === "audio";
  function labelsFor(name) {
    const out = [];
    for (const l of (S.mirror && S.mirror.labels) || []) {
      if (l.mod === name || l.mod === name + " (soundtrack)") {
        const span = l.first === l.last ? `<${l.word} ${l.first}>` : `<${l.word} ${l.first}–${l.last}>`;
        out.push([span, l.word === "Audio", l.mod !== name]);
      }
    }
    return out;
  }

  // ---------------------------------------------------------------- rendering
  function card(row, i) {
    const it = S.byName[row.mod], on = row.on !== false, audio = isAudio(it);
    const multi = it && it.kind === "image" && pictures(it) > 1;
    const sendAs = row.send_as === "sheet" ? "sheet" : row.as_video ? "video" : "pictures";
    const inf = row.influence_pct == null ? 100 : row.influence_pct;
    const sub = it ? [it.concept && it.concept !== "generic" ? RS.label(it.concept) : "", it.kind, it.length].filter(Boolean).join(" · ") : "not in your mods folder";
    const chips = labelsFor(row.mod).map(([t, au, st]) => `<span class="lchip${au ? " au" : ""}" title="${st ? "its soundtrack" : ""}">${esc(t)}${st ? " voice" : ""}</span>`).join("");
    const open = S.open[row.mod];
    const labelMax = 12;
    return `<div class="acard${on ? "" : " off"}" data-i="${i}">
      <div class="top">${thumb(it) ? `<img class="thumb" src="${thumb(it)}" alt="">` : `<span class="thumb"></span>`}
        <div style="flex:1;min-width:0"><div class="nm" title="${esc(row.mod)}">${esc(row.mod.split("/").pop())}</div><div class="sub">${esc(sub)}</div></div>
        <label class="inline small"><input type="checkbox" data-k="on"${on ? " checked" : ""} aria-label="${esc(row.mod)} on"> ${on ? "On" : "Off"}</label></div>
      <div class="dial"><span>Strength</span><input type="range" min="0" max="2" step="0.05" value="${row.strength}" data-k="strength" aria-label="Strength"><b>${Number(row.strength).toFixed(2)}</b></div>
      ${audio ? `<div class="small muted" style="min-height:20px">Influence doesn't apply to sound</div>`
              : `<div class="dial"><span>Influence</span><input type="range" min="0" max="100" step="5" value="${inf}" data-k="influence_pct" aria-label="Influence"><b>${inf}</b></div>`}
      <div class="chips">${on ? chips : `<span class="small muted">off: kept here, not sent</span>`}<span class="grow"></span><button class="small" data-k="more">${open ? "Less ▴" : "More ▾"}</button></div>
      ${open ? `<div class="amore">
        ${multi ? `<label class="fld">Send as<select data-k="send_as">${SEND_AS.map(([v, l]) => `<option value="${v}"${v === sendAs ? " selected" : ""}>${l}</option>`).join("")}</select></label>` : ""}
        <label class="fld">Label<select data-k="label"><option value="">Auto</option>${Array.from({ length: labelMax }, (_, n) => `<option value="${n + 1}"${row.label === n + 1 ? " selected" : ""}>${audio ? "Audio" : sendAs === "video" || (it && it.kind === "video") ? "Video" : "Picture"} ${n + 1}</option>`).join("")}</select></label>
        ${it && it.has_audio && !audio ? `<label class="fld">Its sound<select data-k="use_audio"><option value="1"${row.use_audio !== false ? " selected" : ""}>sent</option><option value="0"${row.use_audio === false ? " selected" : ""}>left out</option></select></label>
          <label class="fld">Sound label<select data-k="audio_label"><option value="">Auto</option>${[1, 2, 3, 4].map((n) => `<option value="${n}"${row.audio_label === n ? " selected" : ""}>Audio ${n}</option>`).join("")}</select></label>` : ""}
        <div style="grid-column:1/3"><button class="small" data-k="remove">Remove from armed</button></div></div>` : ""}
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
      ${pack ? "" : `<button class="aslot" data-act="pick">+ Arm a mod<br><span class="small">pick from the library</span></button>`}</div></div>`;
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
    groups.push(groupHtml("Individual mods", S.rows.length ? "not in a pack" : "nothing armed yet", loose, null));
    $("aGroups").innerHTML = groups.join("");
    renderSide();
    if (S.pick) renderPicker();
    fitFrame();
  }
  function renderSide() {
    const m = S.mirror || {}, c = m.counts || {};
    const labels = m.labels || [];
    const tokens = S.rows.filter((r) => r.on !== false).reduce((n, r) => n + ((S.byName[r.mod] || {}).tokens || 0), 0);
    const meter = (name, value, cap, text) => `<div class="meter${value > cap ? " over" : ""}">${name} <b>${text}</b><i><span style="width:${Math.min(100, (value / cap) * 100)}%"></span></i></div>`;
    const ctl = m.controls || {};
    const optText = OPTIONS.map(([k, , ch]) => (ch.find(([v]) => String(v) === String(ctl[k])) || ch[0])[1]).join(" · ");
    $("aSide").innerHTML = `
      <div class="sidebox"><div class="row"><span class="cap">Reference order</span><span class="grow"></span><button class="small" data-act="copy">Copy</button></div>
        <span class="small muted">What the model reads, in order, and the label to write. A start image or references of the generation's own come first and move these up.</span>
        ${labels.length ? labels.map((l) => { const base = l.mod.replace(/ \(soundtrack\)$/, ""), it = S.byName[base];
          const span = l.first === l.last ? `<${l.word} ${l.first}>` : `<${l.word} ${l.first}–${l.last}>`;
          return `<div class="aref">${thumb(it) ? `<img src="${thumb(it)}" alt="">` : `<span class="ph"></span>`}<div><span class="lchip${l.word === "Audio" ? " au" : ""}">${esc(span)}</span> ${esc(l.mod.split("/").pop())}</div></div>`; }).join("")
          : `<span class="small muted">Nothing armed.</span>`}</div>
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

  // ---------------------------------------------------------------- the picker
  function openPicker() { S.pick = { tab: "mods", q: "", kind: "", folder: "", sel: new Set() }; $("aPicker").hidden = false; renderPicker(); }
  function closePicker() { S.pick = null; $("aPicker").hidden = true; }
  function renderPicker() {
    const p = S.pick, armed = new Set(S.rows.map((r) => r.mod));
    const oldBody = $("aPicker").querySelector(".pbody"), keepTop = oldBody ? oldBody.scrollTop : 0;
    const q = p.q.toLowerCase();
    const list = S.items.filter((it) => (!p.kind || it.kind === p.kind) && (!p.folder || it.folder === p.folder || it.folder.startsWith(p.folder + "/"))
      && (!q || (it.name + " " + (it.description || "") + " " + (it.concept || "")).toLowerCase().includes(q)));
    const recent = q || p.kind || p.folder ? [] : [...S.items].sort((a, b) => b.mtime - a.mtime).slice(0, 6);
    const folders = [...new Set(S.items.map((i) => i.folder).filter(Boolean))].sort();
    const pc = (it) => { const a = armed.has(it.name), on = p.sel.has(it.name);
      return `<label class="pcard${on ? " on" : ""}${a ? " armed" : ""}"><input type="checkbox" data-pick="${esc(it.name)}"${on ? " checked" : ""}${a ? " disabled" : ""} aria-label="${esc(it.name)}">
        ${thumb(it) ? `<img src="${thumb(it)}" alt="">` : `<span class="ph"></span>`}<span class="t">${esc(it.leaf)}<span>${a ? "✓ Armed" : esc([it.kind, it.length].join(" · "))}</span></span></label>`; };
    const sel = [...p.sel].map((n) => S.byName[n]).filter(Boolean);
    const addTok = sel.reduce((n, it) => n + (it.tokens || 0), 0);
    $("aPicker").innerHTML = `<header><strong>Arm mods</strong><span class="small muted">into Individual mods</span><span class="grow"></span><button class="small" data-act="pclose" aria-label="Close">✕</button></header>
      <div class="pbody">
        <div class="seg"><button class="small${p.tab === "mods" ? " on" : ""}" data-ptab="mods">Mods</button><button class="small${p.tab === "packs" ? " on" : ""}" data-ptab="packs">Packs</button></div>
        ${p.tab === "mods" ? `
        <input type="search" id="aPickQ" placeholder="Search name, folder or description" value="${esc(p.q)}">
        <div class="row"><div class="seg">${[["", "All"], ["image", "Image"], ["video", "Video"], ["audio", "Audio"]].map(([k, l]) => `<button class="small${p.kind === k ? " on" : ""}" data-pkind="${k}">${l}</button>`).join("")}</div>
          <select class="small" id="aPickF" aria-label="Folder"><option value="">All folders</option>${folders.map((f) => `<option${f === p.folder ? " selected" : ""}>${esc(f)}</option>`).join("")}</select></div>
        ${recent.length ? `<span class="cap">Recent</span><div class="pgrid">${recent.map(pc).join("")}</div>` : ""}
        <span class="cap">${q || p.kind || p.folder ? "Found" : "All mods"} · ${list.length}</span><div class="pgrid">${list.map(pc).join("")}</div>`
        : (S.packList.length ? S.packList.map((n) => `<div class="prow"><strong class="grow">${esc(n)}</strong><button class="small" data-padd="${esc(n)}">Add</button><button class="small" data-prep="${esc(n)}">Replace all</button></div>`).join("") : `<span class="small muted">No packs yet.</span>`)}
      </div>
      ${p.tab === "mods" ? `<footer><span class="small muted">${sel.length} selected${sel.length ? ` · +${addTok.toLocaleString()} tokens` : ""}</span><span class="grow"></span>
        <button class="small" data-act="psel0">Clear selection</button><button class="primary" data-act="parm"${sel.length ? "" : " disabled"}>Arm ${sel.length || ""}</button></footer>` : ""}`;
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
      edit(() => {
        if (k === "on") { if (t.checked) delete r.on; else r.on = false; }
        else if (k === "strength") r.strength = +t.value;
        else if (k === "influence_pct") { if (+t.value >= 100) delete r.influence_pct; else r.influence_pct = +t.value; }
        else if (k === "send_as") { r.as_video = t.value === "video"; if (t.value === "sheet") r.send_as = "sheet"; else delete r.send_as; delete r.label; }
        else if (k === "label") { if (t.value) r.label = +t.value; else delete r.label; }
        else if (k === "use_audio") { r.use_audio = t.value === "1"; if (!r.use_audio) delete r.audio_label; }
        else if (k === "audio_label") { if (t.value) r.audio_label = +t.value; else delete r.audio_label; }
      }, k === "on");
    });
    groups.addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.act === "pick") { openPicker(); return; }
      const i = rowOf(b); if (i < 0) return;
      if (b.dataset.k === "more") { S.open[S.rows[i].mod] = !S.open[S.rows[i].mod]; render(); }
      if (b.dataset.k === "remove") edit(() => S.rows.splice(i, 1), true);
    });
    $("aSide").addEventListener("click", async (e) => {
      const b = e.target.closest("button"); if (!b) return;
      const act = b.dataset.act;
      if (act === "copy") {
        const text = ((S.mirror && S.mirror.labels) || []).map((l) => `${l.first === l.last ? `<${l.word} ${l.first}>` : `<${l.word} ${l.first}>–<${l.word} ${l.last}>`} ${l.mod.split("/").pop()}`).join("\n");
        try { await navigator.clipboard.writeText(text); toast("Copied the reference order."); } catch (_) { toast("Couldn't reach the clipboard.", true); }
      }
      if (act === "opts") { S.options = !S.options; renderSide(); fitFrame(); }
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
        const add = [...p.sel].filter((n) => !S.rows.some((r) => r.mod === n));
        edit(() => add.forEach((n) => S.rows.push({ mod: n, strength: 1, as_video: false, use_audio: true })), true);
        toast(`Armed ${add.length} mod${add.length === 1 ? "" : "s"}.`);
        p.sel.clear(); renderPicker();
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
    $("aAdd").addEventListener("click", openPicker);
    $("aPackAdd").addEventListener("click", () => { const n = $("aPack").value; if (n) packBridge(n, false); else toast("Pick a pack first."); });
    $("aPackReplace").addEventListener("click", () => { const n = $("aPack").value; if (n) packBridge(n, true); else toast("Pick a pack first."); });
    $("aSave").addEventListener("click", () => {
      const n = $("aPackName").value.trim() || $("aPack").value;
      if (!n) { toast("Type a name for the pack first.", true); $("aPackName").focus(); return; }
      if (send({ op: "save_pack", name: n })) { toast(`Saving the armed mods as ${n}…`); setTimeout(loadItems, 1500); }
    });
    RS.armed($("aClear"), () => edit(() => { S.rows = []; }, true));
    $("aStudio").addEventListener("click", () => {
      try {
        RS.store("refmods.view", "arm");
        const d = window.parent.document;
        const tab = [...d.querySelectorAll("button[role=tab]")].find((t) => t.textContent.trim() === "Refmods Studio");
        if (!tab) { toast("Couldn't find the Refmods Studio tab.", true); return; }
        tab.click();
        setTimeout(() => { const sub = [...d.querySelectorAll(".rs-studio-tabs button[role=tab]")].find((t) => t.textContent.trim() === "Refmods"); if (sub) sub.click(); }, 150);
      } catch (_) { toast("Couldn't reach WanGP's tabs.", true); }
    });
  }

  // In the Generator page's panel the page is as tall as its content, so WanGP's own page scrolls, not this one.
  function fitFrame() {
    if (!RS.compact) return;
    try { const f = window.frameElement; if (f) f.style.height = Math.max(160, document.getElementById("app").scrollHeight + 8) + "px"; } catch (_) { /* on its own */ }
  }

  RS.views.arm = {
    async init() {
      wire();
      await loadItems();
      if (RS.compact) $("aStudio").hidden = false;
      poll();
      setInterval(poll, 700);
      if (window.ResizeObserver) new ResizeObserver(fitFrame).observe(document.getElementById("app"));
    },
    show() { S.raw = null; poll(); render(); },
    refresh() { loadItems().then(render); },
  };
})();
