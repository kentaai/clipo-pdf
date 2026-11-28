// Clipo PDF — UI core: routing, files, options, jobs, results, settings.
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const el = (html) => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const t = (k, a) => I18N.t(k, a);
const WS = {}; // workspaces by name, registered by pages.js / viewer.js / special.js

const KIND_COLORS = { pdf: "#E5484D", image: "#2F9E6D", word: "#2B6CD8", excel: "#1F8F4E", ppt: "#D9612B", html: "#7A5AF0", other: "#777" };
const KIND_LABEL = { pdf: "PDF", image: "IMG", word: "DOC", excel: "XLS", ppt: "PPT", html: "HTML", other: "FILE" };

const App = {
  api: null, env: null, s: null, tool: null, files: [], opts: {}, pending: [], job: null, cat: "all", ws: null, jobDone: null,

  async boot() {
    this.api = window.pywebview.api;
    this.env = await this.api.init();
    this.s = this.env.settings;
    I18N.lang = this.s.lang || "en";
    this.applyTheme();
    this.applyStatic();
    $("#brand").onclick = () => this.home();
    $("#btn-settings").onclick = () => this.settings();
    const search = $("#search");
    search.oninput = () => { if (this.tool) this.home(); this.renderHome(); };
    search.onkeydown = (e) => {
      if (e.key === "Enter") { const first = $(".tool-card"); if (first) first.click(); }
      if (e.key === "Escape") { search.value = ""; this.renderHome(); }
    };
    document.addEventListener("dragover", (e) => { e.preventDefault(); const d = $(".drop"); if (d) d.classList.add("over"); });
    document.addEventListener("dragleave", (e) => { if (!e.relatedTarget) { const d = $(".drop"); if (d) d.classList.remove("over"); } });
    document.addEventListener("drop", (e) => { e.preventDefault(); const d = $(".drop"); if (d) d.classList.remove("over"); });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !$("#overlay").classList.contains("hidden") && !this.job) this.closeModal();
      if (e.ctrlKey && e.key.toLowerCase() === "f") { e.preventDefault(); search.focus(); search.select(); }
    });
    this.home();
    if (this.env.files && this.env.files.length) {
      this.pending = this.env.files;
      const pdf = this.env.files.every((p) => p.toLowerCase().endsWith(".pdf"));
      if (!pdf && this.env.files.length) {
        const ext = this.env.files[0].toLowerCase().split(".").pop();
        const map = { docx: "word_to_pdf", doc: "word_to_pdf", rtf: "word_to_pdf", odt: "word_to_pdf", xlsx: "excel_to_pdf", xls: "excel_to_pdf",
          pptx: "ppt_to_pdf", ppt: "ppt_to_pdf", html: "html_to_pdf", htm: "html_to_pdf", jpg: "jpg_to_pdf", jpeg: "jpg_to_pdf", png: "jpg_to_pdf" };
        if (map[ext]) return this.openTool(map[ext]);
      }
      this.toast(t("choose_tool", { n: this.env.files.length }));
    }
  },

  applyTheme() { Theme.apply(this.s.hue, this.s.sat, this.s.val, !!this.s.light); },
  applyStatic() {
    document.documentElement.lang = I18N.lang;
    $("#search").placeholder = t("search_ph");
    $("#btn-settings").title = t("settings");
    $("#brand").title = t("all_tools");
  },
  save(patch) { Object.assign(this.s, patch); return this.api.save_settings(patch); },

  // ───────────── home ─────────────
  home() {
    if (this.ws && this.ws.destroy) this.ws.destroy();
    this.tool = null; this.ws = null; this.files = []; this.opts = {};
    this.renderHome();
  },

  renderHome() {
    if (this.tool) return;
    const q = $("#search").value.trim().toLowerCase();
    const view = $("#view");
    const match = (tool) => !q || [t(tool.id), t("d_" + tool.id), tool.id, ...(tool.keys || [])].join(" ").toLowerCase().includes(q);
    const cats = CATS.map((c) => c.id);
    let html = `<div class="home"><div class="hero"><h1>${esc(t("hero_title"))}</h1><p>${esc(t("hero_sub"))}</p></div>`;
    if (!q) {
      html += `<div class="cats"><button class="chip ${this.cat === "all" ? "on" : ""}" data-cat="all">${esc(t("cat_all"))}</button>` +
        cats.map((c) => `<button class="chip ${this.cat === c ? "on" : ""}" data-cat="${c}">${esc(t("cat_" + c))}</button>`).join("") + "</div>";
    }
    let any = false;
    for (const c of cats) {
      if (!q && this.cat !== "all" && this.cat !== c) continue;
      const list = TOOLS.filter((x) => x.cat === c && match(x));
      if (!list.length) continue;
      any = true;
      html += `<div class="group-title">${esc(t("cat_" + c))}</div><div class="grid">` + list.map((x) => this.card(x)).join("") + "</div>";
    }
    if (!any) html += `<div class="empty-search">${esc(t("nothing_found"))}</div>`;
    html += "</div>";
    view.innerHTML = html;
    if (q) html = "";
    $$(".chip", view).forEach((b) => (b.onclick = () => { this.cat = b.dataset.cat; this.renderHome(); }));
    $$(".tool-card", view).forEach((b) => (b.onclick = () => this.openTool(b.dataset.tool)));
  },

  card(x) {
    const need = this.unavailable(x);
    return `<button class="tool-card" data-tool="${x.id}" style="--c:${Theme.cat(x.cat)}">
      <span class="tool-ic">${icon(x.id)}</span><h3>${esc(t(x.id))}</h3><p>${esc(t("d_" + x.id))}</p>
      ${need ? `<span class="badge">${esc(need)}</span>` : ""}</button>`;
  },

  unavailable(x) {
    if (x.needs && this.env && this.env.office && !this.env.office[x.needs] && !this.env.office.libreoffice) return t("needs_office");
    return "";
  },

  // ───────────── tool page ─────────────
  openTool(id, files) {
    const tool = TOOLS.find((x) => x.id === id);
    if (!tool) return;
    if (this.ws && this.ws.destroy) this.ws.destroy();
    this.tool = tool; this.files = []; this.opts = {}; this.ws = null;
    for (const o of tool.opts || []) if (o.def !== undefined) this.opts[o.key] = typeof o.def === "function" ? o.def() : o.def;
    $("#search").value = "";
    this.renderTool();
    const pre = files || (this.pending.length ? this.pending : null);
    this.pending = [];
    if (pre && pre.length) this.addPaths(pre);
  },

  renderTool() {
    const x = this.tool;
    const view = $("#view");
    view.innerHTML = `<div class="tool" style="--c:${Theme.cat(x.cat)}">
      <div class="tool-head"><button class="back" title="${esc(t("all_tools"))}">${icon("back")}</button>
        <span class="tool-ic">${icon(x.id)}</span><div><h2>${esc(t(x.id))}</h2><p>${esc(t("d_" + x.id))}</p></div></div>
      <div class="tool-body"><div class="work" id="work"></div><aside class="side" id="side"></aside></div></div>`;
    $(".back", view).onclick = () => this.home();
    this.renderWork();
  },

  needsFiles() { return this.tool.accept && !this.files.length && !(this.tool.work in { html: 1, scan: 1, compare: 1 }); },

  renderWork() {
    const work = $("#work"), side = $("#side");
    if (!work) return;
    if (this.ws && this.ws.destroy) this.ws.destroy();
    this.ws = null;
    if (this.needsFiles()) {
      side.classList.add("hidden");
      work.innerHTML = this.dropZone();
      $(".drop .btn", work).onclick = () => this.pickFiles();
      return;
    }
    side.classList.remove("hidden");
    const ws = WS[this.tool.work || "files"];
    this.ws = ws;
    work.className = "work" + (ws.full ? " full" : "");
    work.style.padding = ws.full ? "0" : "";
    ws.render(work, this.tool);
    this.renderSide();
  },

  dropZone(kind) {
    const x = this.tool;
    const multi = x.multi;
    return `<div class="drop"><div class="big-ic">${icon(x.id)}</div>
      <h3>${esc(t(multi ? "drop_title_many" : "drop_title_one", { what: t("kind_" + (kind || x.accept)) }))}</h3>
      <p>${esc(t("drop_hint"))}</p>
      <button class="btn primary">${icon("upload")}${esc(t(multi ? "select_files" : "select_file"))}</button>
      ${this.unavailable(x) ? `<div class="note warn" style="max-width:420px">${esc(t("office_missing_note"))}</div>` : ""}</div>`;
  },

  renderSide() {
    const side = $("#side");
    if (!side || !this.tool) return;
    const scrollTop = side.querySelector(".side-scroll")?.scrollTop || 0;
    side.innerHTML = `<div class="side-scroll"><h4>${esc(t("options"))}</h4><div id="opts"></div></div>
      <div class="side-foot"><button class="btn primary big" id="run">${esc(t("run_" + this.tool.id))}${icon("check")}</button></div>`;
    Opts.render($("#opts"), this.tool);
    if (this.ws && this.ws.side) this.ws.side($("#opts"));
    if (!$("#opts").children.length) $("#opts").innerHTML = `<div class="note">${esc(t("no_options"))}</div>`;
    side.querySelector(".side-scroll").scrollTop = scrollTop;
    $("#run").onclick = () => this.run();
  },

  // ───────────── files ─────────────
  async pickFiles(kind) {
    const x = this.tool;
    const paths = await this.api.pick_files(kind || x.accept, kind ? false : !!x.multi);
    if (paths && paths.length) await this.addPaths(paths, kind);
    return paths;
  },

  accepts(path, kind) {
    const ext = path.toLowerCase().split(".").pop();
    const k = kind || this.tool.accept;
    const map = { pdf: ["pdf"], image: ["jpg", "jpeg", "png", "bmp", "gif", "tif", "tiff", "webp", "jfif"],
      word: ["doc", "docx", "odt", "rtf", "txt", "dot", "dotx", "docm"], excel: ["xls", "xlsx", "xlsm", "ods", "csv"],
      ppt: ["ppt", "pptx", "pps", "ppsx", "odp"], html: ["html", "htm", "mht", "mhtml", "svg"] };
    return (map[k] || []).includes(ext);
  },

  async addPaths(paths, kind) {
    if (!this.tool) return;
    let ok = paths.filter((p) => this.accepts(p, kind));
    if (ok.length < paths.length) this.toast(t("wrong_type", { what: t("kind_" + (kind || this.tool.accept)) }), true);
    if (!this.tool.multi) { ok = ok.slice(0, 1); this.files = []; }
    if (!ok.length) return;
    const busy = this.files.length === 0;
    if (busy) $("#work").innerHTML = `<div class="drop"><div class="spinner"></div><p>${esc(t("reading"))}</p></div>`;
    for (const p of ok) {
      if (this.files.some((f) => f.path === p)) continue;
      let info = await this.api.file_info(p);
      while (info.locked) {
        const pw = await this.askPassword(info.name);
        if (pw === null) { info = null; break; }
        info = await this.api.file_info(p, pw);
        if (!info.locked) info.password = pw; else this.toast(t("err_password", { name: info.name }), true);
      }
      if (!info) continue;
      if (info.error) { this.toast(t(info.error, { name: info.name }), true); continue; }
      this.files.push(info);
    }
    this.renderWork();
  },

  removeFile(i) { this.files.splice(i, 1); this.renderWork(); },

  askPassword(name) {
    return new Promise((resolve) => {
      this.modal(`<h3>${icon("lock")} ${esc(t("pw_title"))}</h3><p class="msub">${esc(t("pw_sub", { name }))}</p>
        <input class="field" type="password" id="pw" autofocus>
        <div class="mfoot"><button class="btn ghost" id="pw-cancel">${esc(t("cancel"))}</button><button class="btn primary" id="pw-ok">${esc(t("ok"))}</button></div>`);
      const done = (v) => { this.closeModal(); resolve(v); };
      $("#pw").onkeydown = (e) => { if (e.key === "Enter") done($("#pw").value); };
      $("#pw-ok").onclick = () => done($("#pw").value);
      $("#pw-cancel").onclick = () => done(null);
      setTimeout(() => $("#pw") && $("#pw").focus(), 50);
    });
  },

  // ───────────── run ─────────────
  params() {
    const p = { files: this.files.map((f) => ({ path: f.path, password: f.password || null })) };
    for (const o of this.tool.opts || []) {
      if (o.type === "note" || (o.show && !o.show(this.opts))) continue;
      if (this.opts[o.key] !== undefined) p[o.key] = this.opts[o.key];
    }
    if (this.ws && this.ws.params) Object.assign(p, this.ws.params());
    if (this.tool.prepare) this.tool.prepare(p);
    return p;
  },

  validate() {
    const x = this.tool;
    if (x.min && this.files.length < x.min) return t("err_need_two");
    if (this.ws && this.ws.validate) { const e = this.ws.validate(); if (e) return e; }
    for (const o of x.opts || []) {
      if (o.required && (!o.show || o.show(this.opts)) && !String(this.opts[o.key] ?? "").trim()) return t("fill_field", { field: t(o.label) });
    }
    if (x.validate) return x.validate(this.opts);
    return "";
  },

  run() {
    const err = this.validate();
    if (err) return this.toast(err, true);
    const tool = this.tool;
    this.runJob(tool.id, this.params(), (res) => (tool.work === "compare" && WS.compare.showDiff) ? WS.compare.showDiff(res) : this.showResult(res));
  },

  async runJob(toolId, params, onDone) {
    this.modal(`<div class="progress-box"><div class="spinner"></div><h3>${esc(t("working"))}</h3>
      <div class="pmsg" id="pmsg">${esc(t("please_wait"))}</div><div class="bar indet" id="pbar"><i></i></div>
      <button class="btn ghost" id="pcancel">${esc(t("cancel"))}</button></div>`, true);
    this.jobDone = onDone;
    // the id is made here so that events of very fast jobs are never missed
    const jid = Math.random().toString(36).slice(2, 12);
    this.job = jid;
    $("#pcancel").onclick = () => { this.api.cancel(jid); $("#pmsg").textContent = t("cancelling"); };
    await this.api.run(toolId, params, jid);
  },

  onEvent(e) {
    if (e.type === "drop") {
      if (this.tool && this.tool.accept) {
        if (this.ws && this.ws.onDrop && this.ws.onDrop(e.paths)) return;
        this.addPaths(e.paths);
      } else if (!this.tool) {
        this.pending = e.paths;
        this.toast(t("choose_tool", { n: e.paths.length }));
      }
      return;
    }
    if (!this.job || e.job !== this.job) return;
    if (e.type === "progress") {
      const bar = $("#pbar");
      if (bar && e.value > 0) { bar.classList.remove("indet"); bar.firstElementChild.style.width = Math.round(e.value * 100) + "%"; }
      if (e.msg && $("#pmsg")) $("#pmsg").textContent = t(e.msg, e.args || {});
    } else if (e.type === "done") {
      this.job = null; this.closeModal();
      if (this.jobDone) this.jobDone(e.result);
    } else if (e.type === "error") {
      this.job = null; this.closeModal();
      this.toast(t(e.key, e.args || {}) + (e.key === "err_generic" && e.args && e.args.detail ? " — " + e.args.detail : ""), true, 7000);
    } else if (e.type === "cancelled") {
      this.job = null; this.closeModal(); this.toast(t("cancelled"));
    }
  },

  // ───────────── result ─────────────
  showResult(res) {
    const x = this.tool;
    if (this.ws && this.ws.destroy) this.ws.destroy();
    this.ws = null;
    const files = res.files_info || [];
    const many = files.length > 1;
    const folder = res.folder || (files[0] && files[0].path.replace(/[\\/][^\\/]*$/, ""));
    const note = res.note ? t(res.note, res.args || {}) : "";
    const pdfs = files.filter((f) => f.kind === "pdf");
    const next = pdfs.length ? NEXT.filter((id) => id !== x.id).map((id) => TOOLS.find((y) => y.id === id)).filter(Boolean) : [];
    $("#view").innerHTML = `<div class="result" style="--c:${Theme.cat(x.cat)}">
      <div class="okc">${icon("check")}</div><h2>${esc(t("done_title"))}</h2>
      <p class="rsub">${esc(note || t(many ? "done_sub_many" : "done_sub", { n: files.length }))}</p>
      <div class="rfiles">${files.map((f, i) => `<div class="rfile">
        <span class="fic" style="background:${KIND_COLORS[f.kind] || "#777"}">${KIND_LABEL[f.kind] || "FILE"}</span>
        <div class="fn"><div>${esc(f.name)}</div><small>${esc(f.size_h || "")}</small></div>
        <button class="btn" data-open="${i}">${icon("open")}${esc(t("open"))}</button>
        <button class="icon-btn" data-reveal="${i}" title="${esc(t("show_in_folder"))}">${icon("folder")}</button></div>`).join("")}</div>
      <div class="ractions">
        <button class="btn primary" id="r-folder">${icon("folder")}${esc(t("open_folder"))}</button>
        <button class="btn" id="r-again">${icon("back")}${esc(t("again", { tool: t(x.id) }))}</button>
        <button class="btn ghost" id="r-home">${esc(t("all_tools"))}</button></div>
      ${next.length ? `<div class="next"><div class="group-title">${esc(t("continue_with"))}</div><div class="next-list">
        ${next.map((y) => `<button data-next="${y.id}" style="--c:${Theme.cat(y.cat)}">${icon(y.id)}${esc(t(y.id))}</button>`).join("")}</div></div>` : ""}
    </div>`;
    $$("[data-open]").forEach((b) => (b.onclick = () => this.api.open_path(files[+b.dataset.open].path)));
    $$("[data-reveal]").forEach((b) => (b.onclick = () => this.api.reveal(files[+b.dataset.reveal].path)));
    $("#r-folder").onclick = () => this.api.reveal(res.folder || (files[0] && files[0].path) || folder);
    $("#r-again").onclick = () => this.openTool(x.id);
    $("#r-home").onclick = () => this.home();
    $$("[data-next]").forEach((b) => (b.onclick = () => this.openTool(b.dataset.next, pdfs.map((f) => f.path))));
  },

  // ───────────── modal / toast ─────────────
  modal(html, locked) {
    const ov = $("#overlay");
    ov.innerHTML = `<div class="modal">${html}</div>`;
    ov.classList.remove("hidden");
    ov.onclick = (e) => { if (!locked && e.target === ov) this.closeModal(); };
    return ov.firstElementChild;
  },
  closeModal() { const ov = $("#overlay"); ov.classList.add("hidden"); ov.innerHTML = ""; },
  toast(msg, err, ms) {
    const tt = $("#toast");
    tt.textContent = msg;
    tt.className = "toast" + (err ? " err" : "");
    clearTimeout(this._tt);
    this._tt = setTimeout(() => tt.classList.add("hidden"), ms || (err ? 5000 : 2800));
  },

  // ───────────── settings ─────────────
  settings() {
    const s = this.s;
    const m = this.modal(`<h3>${esc(t("settings"))}</h3><p class="msub">${esc(t("settings_sub"))}</p>
      <div class="set-row"><div class="sl">${esc(t("language"))}</div>
        <div class="seg" style="width:260px">${[["en", "English"], ["ru", "Русский"], ["zh", "中文"]].map(([c, n]) =>
          `<button data-lang="${c}" class="${I18N.lang === c ? "on" : ""}">${n}</button>`).join("")}</div></div>
      <div class="set-row" style="align-items:flex-start"><div class="sl">${esc(t("appearance"))}<small>${esc(t("appearance_sub"))}</small></div>
        <div><div class="wheel-wrap"><canvas class="wheel" id="wheel" width="300" height="300"></canvas>
          <div><div class="seg" style="width:170px;margin-bottom:12px"><button data-light="0" class="${!s.light ? "on" : ""}">${esc(t("dark"))}</button>
          <button data-light="1" class="${s.light ? "on" : ""}">${esc(t("light"))}</button></div>
          <label class="lbl" style="font-size:12px;color:var(--fg2)">${esc(t("brightness"))}</label>
          <input type="range" class="range" id="bright" min="20" max="100" value="${Math.round(s.val * 100)}">
          <div class="presets">${["#7C6CFF", "#3D8BFF", "#14B8A6", "#22C55E", "#EAB308", "#F97316", "#EF4444", "#EC4899", "#8A8F98"].map((c) =>
            `<button data-preset="${c}" style="background:${c}"></button>`).join("")}</div></div></div></div></div>
      <div class="set-row"><div class="sl">${esc(t("save_to"))}<small>${esc(t("save_to_sub"))}</small></div>
        <div class="seg" style="width:260px"><button data-out="same" class="${s.out_mode === "same" ? "on" : ""}">${esc(t("out_same"))}</button>
        <button data-out="folder" class="${s.out_mode !== "same" ? "on" : ""}">${esc(t("out_folder"))}</button></div></div>
      <div class="set-row ${s.out_mode === "same" ? "hidden" : ""}" id="out-row"><div class="path-pill" id="out-path">${esc(s.out_dir || this.env.default_out)}</div>
        <button class="btn" id="out-change">${icon("folder")}${esc(t("change"))}</button></div>
      <div class="set-row"><label class="check ${s.open_after ? "on" : ""}" id="open-after"><span class="box">${icon("check")}</span>
        <span>${esc(t("open_after"))}</span></label></div>
      <div class="set-row"><div class="sl">Clipo PDF ${esc(this.env.version)}<small>${esc(t("about"))}</small></div>
        <button class="btn ghost" id="gh">GitHub</button></div>
      <div class="mfoot"><button class="btn primary" id="set-done">${esc(t("done"))}</button></div>`);
    m.style.width = "min(640px, 94vw)";
    $$("[data-lang]", m).forEach((b) => (b.onclick = async () => {
      await this.save({ lang: b.dataset.lang }); I18N.lang = b.dataset.lang; this.applyStatic();
      const tool = this.tool && this.tool.id; this.closeModal();
      if (tool) this.renderTool(); else this.renderHome();
      this.settings();
    }));
    $$("[data-light]", m).forEach((b) => (b.onclick = () => { this.save({ light: b.dataset.light === "1" }); this.applyTheme();
      $$("[data-light]", m).forEach((x) => x.classList.toggle("on", x === b)); drawWheel(); }));
    $("#bright", m).oninput = (e) => { this.s.val = e.target.value / 100; this.applyTheme(); drawWheel(); };
    $("#bright", m).onchange = () => this.save({ val: this.s.val });
    $$("[data-preset]", m).forEach((b) => (b.onclick = () => {
      const hx = b.dataset.preset; const rgb = [1, 3, 5].map((i) => parseInt(hx.substr(i, 2), 16));
      const [hh, ss, vv] = Theme.rgb2hsv(rgb); this.save({ hue: hh, sat: ss, val: Math.max(0.2, vv) }); this.applyTheme();
      $("#bright", m).value = Math.round(this.s.val * 100); drawWheel(); }));
    $$("[data-out]", m).forEach((b) => (b.onclick = () => { this.save({ out_mode: b.dataset.out });
      $$("[data-out]", m).forEach((x) => x.classList.toggle("on", x === b)); $("#out-row").classList.toggle("hidden", b.dataset.out === "same"); }));
    $("#out-change", m).onclick = async () => { const d = await this.api.pick_folder(this.s.out_dir); if (d) { this.save({ out_dir: d }); $("#out-path").textContent = d; } };
    $("#open-after", m).onclick = (e) => { const on = !this.s.open_after; this.save({ open_after: on }); e.currentTarget.classList.toggle("on", on); };
    $("#gh", m).onclick = () => this.api.open_path("https://github.com/kentaai/clipo-pdf");
    $("#set-done", m).onclick = () => this.closeModal();
    // color wheel
    const cv = $("#wheel", m), ctx = cv.getContext("2d");
    const base = ctx.createImageData(300, 300);
    for (let y = 0; y < 300; y++) for (let x = 0; x < 300; x++) {
      const dx = x - 150, dy = y - 150, d = Math.sqrt(dx * dx + dy * dy), i = (y * 300 + x) * 4;
      if (d > 149) continue;
      let hh = Math.atan2(dy, dx) * 180 / Math.PI; if (hh < 0) hh += 360;
      const [r, g, b] = Theme.hsv2rgb(hh, d / 149, 1);
      base.data[i] = r; base.data[i + 1] = g; base.data[i + 2] = b; base.data[i + 3] = Math.min(255, (149.5 - d) * 255);
    }
    const drawWheel = () => {
      ctx.putImageData(base, 0, 0);
      ctx.fillStyle = `rgba(0,0,0,${1 - this.s.val})`; ctx.beginPath(); ctx.arc(150, 150, 149, 0, Math.PI * 2); ctx.fill();
      const a = this.s.hue * Math.PI / 180, r = this.s.sat * 148;
      const x = 150 + r * Math.cos(a), y = 150 + r * Math.sin(a);
      ctx.lineWidth = 5; ctx.strokeStyle = "#fff"; ctx.beginPath(); ctx.arc(x, y, 12, 0, Math.PI * 2); ctx.stroke();
      ctx.lineWidth = 2; ctx.strokeStyle = "rgba(0,0,0,.35)"; ctx.beginPath(); ctx.arc(x, y, 15, 0, Math.PI * 2); ctx.stroke();
    };
    drawWheel();
    const pick = (e) => {
      const r = cv.getBoundingClientRect(); const dx = (e.clientX - r.left) / r.width * 300 - 150, dy = (e.clientY - r.top) / r.height * 300 - 150;
      let hh = Math.atan2(dy, dx) * 180 / Math.PI; if (hh < 0) hh += 360;
      this.s.hue = hh; this.s.sat = Math.min(1, Math.sqrt(dx * dx + dy * dy) / 148); this.applyTheme(); drawWheel();
    };
    cv.onpointerdown = (e) => { cv.setPointerCapture(e.pointerId); pick(e); cv.onpointermove = pick; };
    cv.onpointerup = () => { cv.onpointermove = null; this.save({ hue: this.s.hue, sat: this.s.sat }); };
  },
};

// ───────────── default workspace: file cards ─────────────
WS.files = {
  render(work, tool) {
    const files = App.files;
    work.innerHTML = `<div class="files" id="fl">${files.map((f, i) => `<div class="fcard" data-i="${i}">
        <div class="thumb">${f.thumb ? `<img src="${f.thumb}" style="transform:rotate(${App.opts["rot_" + i] || 0}deg)">` :
          `<span class="ext" style="color:${KIND_COLORS[f.kind]}">${KIND_LABEL[f.kind] || "FILE"}</span>`}
          ${tool.multi && tool.reorder ? `<span class="num">${i + 1}</span>` : ""}</div>
        <div class="name" title="${esc(f.path)}">${esc(f.name)}</div>
        <div class="meta">${f.pages ? esc(t("n_pages", { n: f.pages })) + " · " : ""}${esc(f.size_h || "")}${f.password ? " · 🔓" : ""}</div>
        <div class="tools">${tool.rotateCards ? `<button class="mini" data-rot="${i}" title="${esc(t("rotate_right"))}">${icon("rotr")}</button>` : ""}
          <button class="mini" data-rm="${i}" title="${esc(t("remove"))}">${icon("x")}</button></div></div>`).join("")}
      ${tool.multi ? `<button class="fcard add" id="add">${icon("plus")}<span>${esc(t("add_more"))}</span></button>` : ""}</div>`;
    $$("[data-rm]", work).forEach((b) => (b.onclick = (e) => { e.stopPropagation(); App.removeFile(+b.dataset.rm); }));
    $$("[data-rot]", work).forEach((b) => (b.onclick = (e) => {
      e.stopPropagation(); const k = "rot_" + b.dataset.rot; App.opts[k] = ((App.opts[k] || 0) + 90) % 360;
      b.closest(".fcard").querySelector("img").style.transform = `rotate(${App.opts[k]}deg)`; }));
    if ($("#add", work)) $("#add", work).onclick = () => App.pickFiles();
    work.classList.toggle("with-preview", !!(tool.preview && files.length));
    if (tool.preview && files.length) {
      work.insertAdjacentHTML("beforeend", `<div class="preview-box"><div class="preview-page"><img id="pv" alt="">
        <div class="spinner" id="pv-spin"></div><span class="preview-tag">${esc(t("preview"))}</span></div></div>`);
      WS.files.onOpt();
    }
    if (tool.reorder) sortable($("#fl", work), ".fcard:not(.add)", (from, to) => {
      const [f] = App.files.splice(from, 1); App.files.splice(to, 0, f); WS.files.render(work, tool); });
  },
  // live preview (watermark, page numbers): re-render the first page shortly after options change
  onOpt() {
    if (!App.tool || !App.tool.preview || !App.files.length || !$("#pv")) return;
    clearTimeout(this._pvT);
    this._pvT = setTimeout(async () => {
      const seq = (this._pvSeq = (this._pvSeq || 0) + 1);
      if ($("#pv-spin")) $("#pv-spin").style.display = "";
      const p = App.params();
      p.files = [p.files[0]];
      const res = await App.api.preview(App.tool.id, p, 0, 760);
      if (seq !== this._pvSeq || !$("#pv")) return;
      if ($("#pv-spin")) $("#pv-spin").style.display = "none";
      if (res.url) $("#pv").src = res.url;
    }, 450);
  },
  params() {
    if (!App.tool.rotateCards) return {};
    return { files: App.files.map((f, i) => {
      const a = App.opts["rot_" + i] || 0;
      const rotations = {}; for (let k = 0; k < (f.pages || 0); k++) rotations[k] = a;
      return { path: f.path, password: f.password || null, rotations };
    }) };
  },
  validate() {
    if (App.tool.rotateCards && !App.files.some((f, i) => App.opts["rot_" + i])) return t("rotate_first");
    return "";
  },
};

// Pointer-based reordering (keeps the browser's file drop free for adding files)
function sortable(container, sel, onMove) {
  if (!container) return;
  let drag = null;
  container.onpointerdown = (e) => {
    const item = e.target.closest(sel);
    if (!item || e.target.closest("button") || e.button !== 0) return;
    drag = { item, x: e.clientX, y: e.clientY, started: false, from: $$(sel, container).indexOf(item), to: null };
    container.setPointerCapture(e.pointerId);
  };
  container.onpointermove = (e) => {
    if (!drag) return;
    if (!drag.started && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 6) return;
    drag.started = true;
    drag.item.classList.add("dragging");
    const items = $$(sel, container);
    items.forEach((x) => x.classList.remove("drop-before"));
    let target = null;
    for (const x of items) {
      const r = x.getBoundingClientRect();
      if (e.clientY >= r.top && e.clientY <= r.bottom && e.clientX < r.left + r.width / 2 && e.clientX >= r.left - 12) { target = x; break; }
      if (e.clientY >= r.top && e.clientY <= r.bottom && e.clientX >= r.left + r.width / 2 && e.clientX <= r.right + 12) { target = items[items.indexOf(x) + 1] || "end"; break; }
    }
    if (target && target !== "end") target.classList.add("drop-before");
    drag.to = target === "end" ? items.length : target ? items.indexOf(target) : null;
  };
  container.onpointerup = () => {
    if (!drag) return;
    const d = drag; drag = null;
    $$(sel, container).forEach((x) => x.classList.remove("drop-before", "dragging"));
    if (d.started && d.to !== null) {
      let to = d.to; if (to > d.from) to -= 1;
      if (to !== d.from) onMove(d.from, to);
    }
  };
}

window.App = App; // the Python side calls window.App.onEvent(...)
window.addEventListener("pywebviewready", () => App.boot());
