/* Refmods Studio 1.9: the Cast page. Who each pack or mod is in a prompt: its kind, the character's details, what
   each mod provides and whether it's a reference sheet. A pack is one subject (its cast is saved with the pack); a
   loose mod is its own (saved in the mod's file). The Arm page's Cast buttons write the lines from this, with the
   labels the mods get at the time. A mod's own armed-with settings are set here too. */
(function () {
  "use strict";
  const RS = window.RS, $ = RS.$, esc = RS.esc, api = RS.api, act = RS.act, toast = RS.toast;
  const S = { packs: [], roles: [], sel: null, edit: null, dirty: false, q: "", show: "all", timer: 0 };
  const KINDS = ["Character", "Location", "Prop", "Style"];
  const PACK_KINDS = [["character", "Character"], ["location", "Location"], ["prop", "Prop"], ["style", "Style"], ["mixed", "Mixed (not one subject)"]];
  const PARTS = [["face", "face"], ["hair", "hair"], ["skin", "skin"], ["body type", "body type"], ["clothing", "clothing"], ["movement", "movement"]];
  // What a member provides when nothing is ticked yet: the Prompt Builder's rule for its role.
  const ROLE_PARTS = { identity: ["face", "hair", "skin", "body type"], clothing: ["clothing"], "reference sheet": ["clothing"],
                       pose_motion: ["movement"], generic: ["face", "hair", "skin", "body type"] };
  const CHARACTER = [["name", "Name"], ["gender", "Gender"], ["age", "Age"], ["ethnicity", "Ethnicity"], ["height", "Height"],
                     ["build", "Build"], ["hairstyle", "Hairstyle"], ["haircolor", "Hair colour"], ["eyecolor", "Eye colour"],
                     ["accent", "Accent (for its voice)"], ["clothing", "Clothing"], ["details", "Other details"]];
  const GENDERS = ["", "woman", "man", "girl", "boy", "person"];
  const SEND_AS = [["pictures", "separate pictures"], ["sheet", "contact sheet"], ["group", "one label, full size"], ["video", "one video"]];
  const clone = (x) => JSON.parse(JSON.stringify(x));
  const item = (name) => RS.library.items().find((i) => i.id === "h3:" + name);
  const multi = (it) => it && it.kind === "image" && /^\d+ pictures$/.test(it.length || "");

  async function reload() {
    const data = await api("packs");
    S.packs = data.packs; S.roles = data.roles;
    try { await RS.library.load(true); } catch (_) { /* an empty library */ }
    if (S.sel && !S.dirty) select(S.sel, true);
    renderList(); renderEditor();
  }

  // ---------------------------------------------------------------- the list
  function entries() {
    const q = S.q.toLowerCase();
    const packs = S.packs.map((p) => ({ key: "pack:" + p.name, type: "pack", title: p.name,
      sub: `${p.kind === "mixed" ? "mixed pack" : p.kind + " pack"} · ${p.members.length} mod${p.members.length === 1 ? "" : "s"}`,
      set: p.kind !== "mixed" && !!(p.subject && Object.keys(p.subject).length), text: p.name + " " + (p.subject_name || "") }));
    const mods = RS.library.items().filter((it) => it.model === "h3" && it.kind !== "audio").map((it) => ({ key: "mod:" + it.name,
      type: "mod", title: it.leaf, sub: [it.cast ? it.cast.kind : "no cast", it.length, it.folder].filter(Boolean).join(" · "),
      set: !!it.cast, text: it.name + " " + (it.description || ""), it }));
    return [...(S.show === "mods" ? [] : packs), ...(S.show === "packs" ? [] : mods)]
      .filter((e) => !q || e.text.toLowerCase().includes(q));
  }
  function renderList() {
    const list = entries();
    $("cList").innerHTML = list.length ? list.map((e) => `<div class="pitem${S.sel === e.key ? " on" : ""}" data-key="${esc(e.key)}">
        <b>${e.type === "pack" ? "▣ " : ""}${esc(e.title)}${e.set ? ` <span class="lchip">cast</span>` : ""}</b><span>${esc(e.sub)}</span></div>`).join("")
      : `<div class="empty-detail">Nothing matches.</div>`;
    $("cList").querySelectorAll(".pitem").forEach((el) => el.addEventListener("click", () => {
      if (S.dirty && S.sel !== el.dataset.key) return toast("Save or undo your changes first.", true);
      select(el.dataset.key); renderList(); renderEditor();
    }));
  }
  function select(key, keep) {
    S.sel = key; if (!keep) S.dirty = false;
    if (key.startsWith("pack:")) {
      const p = S.packs.find((x) => "pack:" + x.name === key);
      S.edit = p ? { type: "pack", pack: clone(p) } : null;
    } else {
      const it = item(key.slice(4));
      S.edit = it ? { type: "mod", it, cast: clone(it.cast || { kind: "Character", sheet: false }), defaults: clone(it.defaults || {}) } : null;
    }
    if (!S.edit) S.sel = null;
  }

  // ---------------------------------------------------------------- the editor
  function touch() { S.dirty = true; $("cSave").disabled = false; $("cUndo").disabled = false; preview(); }
  function charFields(who, kind, skip) {
    if (kind !== "Character") return (skip === "name" ? "" : `<label class="fld">Name<input data-ch="name" value="${esc(who.name || "")}" placeholder="the name to use in the prompt"></label>`)
      + `<label class="fld" style="grid-column: span ${skip === "name" ? 3 : 2}">${kind === "Location" ? "The place" : kind === "Prop" ? "The object" : "The style"}<input data-ch="details" value="${esc(who.details || "")}" placeholder="what it is, in a few words"></label>`;
    return CHARACTER.filter(([k]) => k !== skip).map(([k, label]) => k === "gender"
      ? `<label class="fld">${label}<select data-ch="gender">${GENDERS.map((g) => `<option value="${g}"${g === (who.gender || "") ? " selected" : ""}>${g || "—"}</option>`).join("")}</select></label>`
      : `<label class="fld"${k === "details" || k === "clothing" ? ' style="grid-column: span 3"' : ""}>${label}<input data-ch="${k}" value="${esc(who[k] || "")}"></label>`).join("");
  }
  function partsBox(parts, attr) {
    return `<span class="cparts">${PARTS.map(([v, l]) => `<label class="inline small"><input type="checkbox" ${attr} data-part="${v}"${parts.includes(v) ? " checked" : ""}> ${l}</label>`).join("")}</span>`;
  }
  function renderEditor() {
    const box = $("cEditor"), e = S.edit;
    if (!e) { box.innerHTML = `<div class="empty-detail">Pick a pack or a mod to set up who it is. A pack is one subject; a mod armed on its own is its own.</div>`; return; }
    box.innerHTML = e.type === "pack" ? packEditor(e.pack) : modEditor(e);
    box.querySelectorAll("[data-ch]").forEach((el) => el.addEventListener(el.tagName === "SELECT" ? "change" : "input", () => {
      if (e.type === "pack") {
        e.pack.subject = Object.assign({}, e.pack.subject || {}, { [el.dataset.ch]: el.value });
        e.pack.subject.kind = (PACK_KINDS.find(([k]) => k === e.pack.kind) || [0, "Character"])[1].split(" ")[0];
      } else e.cast[el.dataset.ch] = el.value;
      touch();
    }));
    $("cSave").addEventListener("click", save);
    $("cUndo").addEventListener("click", () => { S.dirty = false; select(S.sel); renderEditor(); });
    if (e.type === "pack") bindPack(e.pack); else bindMod(e);
    preview(true);
  }

  function packEditor(p) {
    const kind = (PACK_KINDS.find(([k]) => k === p.kind) || PACK_KINDS[0])[1].split(" ")[0];
    const rows = p.members.map((m, i) => {
      const it = item(m.mod), audio = it && it.kind === "audio";
      const parts = m.parts && m.parts.length ? m.parts : (ROLE_PARTS[m.role || "generic"] || ROLE_PARTS.generic);
      const own = m.role === "background" || m.role === "style";
      return `<div class="cmember" data-i="${i}">${it ? RS.cardPic(it) : `<div class="ph">?</div>`}
        <div style="min-width:0"><div class="nm" title="${esc(m.mod)}">${esc(m.mod.split("/").pop())}</div>
          <div class="sub">${it ? esc([it.kind === "image" ? "pictures" : it.kind, it.length].join(" · ")) : "not in your mods folder"}${m.on === false ? " · off in the pack" : ""}</div></div>
        <select class="mRole" title="Its role in the pack">${S.roles.map((r) => `<option value="${esc(r)}"${r === (m.role || "generic") ? " selected" : ""}>${esc(RS.label(r))}</option>`).join("")}</select>
        <div>${audio ? `<span class="small muted">the subject's voice</span>` : own ? `<span class="small muted">becomes its own subject (${m.role === "style" ? "a style" : "a location"})</span>`
          : p.kind === "character" ? `${partsBox(parts, 'data-mp="' + i + '"')}<label class="inline small" title="A multi-view reference sheet of one person"><input type="checkbox" class="mSheet"${(m.sheet != null ? m.sheet : m.role === "reference sheet") ? " checked" : ""}> reference sheet</label>`
          : `<span class="small muted">provides the ${kind === "Location" ? "layout, materials and lighting" : kind === "Prop" ? "shape, materials and colours" : "visual style"}</span>`}</div></div>`;
    }).join("");
    return `
      <div class="grid2"><label class="fld">Pack<input value="${esc(p.name)}" disabled></label>
        <label class="fld">Is a<select id="cKind">${PACK_KINDS.map(([k, l]) => `<option value="${k}"${k === (p.kind || "mixed") ? " selected" : ""}>${l}</option>`).join("")}</select></label></div>
      ${p.kind === "mixed" ? `<p class="explain">A mixed pack is just a set of mods: each one is written as its own subject, from its own cast. Pick what the pack is to make it one subject.</p>` : `
      <label class="fld">Name in the prompt<input id="cSubject" value="${esc(p.subject_name || (p.subject || {}).name || "")}" placeholder="${esc(p.name)}"></label>
      <div class="grid3">${charFields(p.subject || {}, kind, "name")}</div>
      <div class="cap" style="margin-top:6px">Its mods</div>
      <p class="explain">What each mod provides goes into the subject's definition and its retention line: all of face, hair, skin and body type keeps the person as shown; fewer is partially preserved, the rest following the description. Pack settings (strength, Send as) are on the Packs page.</p>
      <div class="cmembers">${rows || `<div class="empty-detail">No mods in this pack yet (add them on the Packs page).</div>`}</div>`}
      ${footer()}`;
  }
  function bindPack(p) {
    $("cKind").addEventListener("change", (ev) => {
      p.kind = ev.target.value;
      if (p.subject) p.subject.kind = (PACK_KINDS.find(([k]) => k === p.kind) || [0, "Character"])[1].split(" ")[0];
      touch(); renderEditor();
    });
    // The pack's name in the prompt is its subject name; the character's own name follows it.
    if ($("cSubject")) $("cSubject").addEventListener("input", (ev) => {
      p.subject_name = ev.target.value;
      p.subject = Object.assign({}, p.subject || {}, { name: ev.target.value });
      touch();
    });
    $("cEditor").querySelectorAll(".cmember").forEach((el) => {
      const m = p.members[+el.dataset.i];
      el.querySelector(".mRole").addEventListener("change", (ev) => { m.role = ev.target.value; delete m.parts; touch(); renderEditor(); });
      el.querySelectorAll("[data-mp]").forEach((cb) => cb.addEventListener("change", () => {
        m.parts = [...el.querySelectorAll("[data-mp]:checked")].map((x) => x.dataset.part); touch();
      }));
      const sh = el.querySelector(".mSheet");
      if (sh) sh.addEventListener("change", () => { m.sheet = sh.checked; touch(); });
    });
  }

  function modEditor(e) {
    const c = e.cast, it = e.it, d = e.defaults;
    const kind = KINDS.includes(c.kind) ? c.kind : "Character";
    const parts = c.parts && c.parts.length ? c.parts : ROLE_PARTS.generic;
    const packs = (it.packs || []);
    const sendAs = d.send_as || "pictures";
    return `
      <div class="grid2"><label class="fld">Mod<input value="${esc(it.name)}" disabled></label>
        <label class="fld">Is a<select id="cKind">${KINDS.map((k) => `<option${k === kind ? " selected" : ""}>${k}</option>`).join("")}</select></label></div>
      ${packs.length ? `<p class="explain">In ${packs.length === 1 ? "the pack" : "the packs"} ${esc(packs.join(", "))}, the pack's cast is used. This is for when it's armed on its own.</p>` : ""}
      <div class="grid3">${charFields(c, kind)}</div>
      ${kind === "Character" ? `<div class="row" style="flex-wrap:wrap;gap:8px"><span class="cap">Provides</span>${partsBox(parts, "data-cp")}
        <label class="inline small" title="A multi-view reference sheet of one person"><input type="checkbox" id="cSheet"${c.sheet ? " checked" : ""}> reference sheet</label></div>` : ""}
      <details class="sec" open><summary>Armed with <span class="hint">${it.defaults ? "its own settings" : "the usual settings"}</span></summary><div class="secbody">
        <p class="explain">Arming this mod (Arm page, Library) starts it with these. Packs use their own. You can also save them from an armed card: More, then Save as this mod's default.</p>
        <div class="grid3">
          ${multi(it) ? `<label class="fld">Send as<select data-df="send_as">${SEND_AS.map(([v, l]) => `<option value="${v}"${v === sendAs ? " selected" : ""}>${l}</option>`).join("")}</select></label>` : ""}
          <label class="fld">Strength<input type="number" data-df="strength" min="0" max="2" step="0.05" value="${d.strength != null ? d.strength : 1}"></label>
          <label class="fld">Influence<input type="number" data-df="influence_pct" min="0" max="100" step="5" value="${d.influence_pct != null ? d.influence_pct : 100}"></label>
          ${it.has_audio ? `<label class="inline small"><input type="checkbox" data-df="use_audio"${d.use_audio === false ? "" : " checked"}> send its sound</label>
            <label class="inline small"><input type="checkbox" data-df="clean"${d.clean ? " checked" : ""}> remove background</label>` : ""}
        </div>
        <div class="row"><button id="cDefSave" class="small">Save these settings</button>${it.defaults ? `<button id="cDefClear" class="small">Use the usual settings</button>` : ""}</div>
      </div></details>
      ${footer(true)}`;
  }
  function bindMod(e) {
    $("cKind").addEventListener("change", (ev) => { e.cast.kind = ev.target.value; touch(); renderEditor(); });
    $("cEditor").querySelectorAll("[data-cp]").forEach((cb) => cb.addEventListener("change", () => {
      e.cast.parts = [...$("cEditor").querySelectorAll("[data-cp]:checked")].map((x) => x.dataset.part); touch();
    }));
    if ($("cSheet")) $("cSheet").addEventListener("change", (ev) => { e.cast.sheet = ev.target.checked; touch(); });
    $("cEditor").querySelectorAll("[data-df]").forEach((el) => el.addEventListener("change", () => {
      e.defaults[el.dataset.df] = el.type === "checkbox" ? el.checked : el.tagName === "SELECT" ? el.value : +el.value;
      preview();
    }));
    $("cDefSave").addEventListener("click", () => act(api("mod_defaults", { id: e.it.id, defaults: e.defaults }), reloadKeep));
    if ($("cDefClear")) $("cDefClear").addEventListener("click", () => act(api("mod_defaults", { id: e.it.id, defaults: null }), reloadKeep));
    if ($("cClear")) $("cClear").addEventListener("click", () => act(api("cast/save", { id: e.it.id, cast: null }), reloadKeep));
  }
  async function reloadKeep() { S.dirty = false; await reload(); }

  function footer(mod) {
    return `<div class="cap" style="margin-top:8px">What it writes <span class="hint">numbered as if it were the only thing armed</span></div>
      <pre class="cpreview" id="cPreview">…</pre>
      <div class="row"><button id="cSave" class="primary"${S.dirty ? "" : " disabled"}>Save</button>
        <button id="cUndo"${S.dirty ? "" : " disabled"}>Undo changes</button>
        ${mod && S.edit.it.cast ? `<button id="cClear" class="danger">Clear its cast</button>` : ""}</div>`;
  }
  function preview(now) {
    clearTimeout(S.timer);
    S.timer = setTimeout(async () => {
      const e = S.edit, out = $("cPreview");
      if (!e || !out) return;
      let r;
      try { r = await api("cast/preview", e.type === "pack" ? { pack: e.pack } : { id: e.it.id, cast: e.cast, defaults: e.defaults }); }
      catch (err) { out.textContent = "Couldn't work it out: " + err.message; return; }
      out.textContent = (r && r.text) || (r && r.message) || "";
    }, now ? 0 : 400);
  }
  async function save() {
    const e = S.edit;
    if (e.type === "pack") {
      const r = await act(api("packs/save", { pack: e.pack, old_name: e.pack.name }));
      if (r && r.ok) { await reloadKeep(); if (RS.packs) RS.packs.reload(); }
    } else {
      const r = await act(api("cast/save", { id: e.it.id, cast: e.cast }));
      if (r && r.ok) await reloadKeep();
    }
  }

  // ---------------------------------------------------------------- start
  RS.views.cast = {
    init() {
      $("cSearch").addEventListener("input", (e) => { S.q = e.target.value; renderList(); });
      $("cShow").addEventListener("change", (e) => { S.show = e.target.value; renderList(); });
    },
    show() { reload(); },
    refresh() { reload(); },
  };
})();
