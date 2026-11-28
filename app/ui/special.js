// Workspaces with their own layout: Compare, HTML to PDF, Scan to PDF.

// ───────────── Compare ─────────────
WS.compare = {
  slots: [null, null],
  render(work) {
    const slot = (i) => {
      const f = this.slots[i];
      const title = `<h4>${esc(t(i ? "cmp_changed" : "cmp_original"))}</h4>`;
      if (!f) return `<div class="cmp-slot">${title}<div class="drop" data-slot="${i}"><div class="big-ic">${icon("compare")}</div>
        <p>${esc(t("drop_hint"))}</p><button class="btn primary" data-pick="${i}">${icon("upload")}${esc(t("select_file"))}</button></div></div>`;
      return `<div class="cmp-slot">${title}<div class="fcard"><div class="thumb" style="height:330px"><img src="${f.thumb}"></div>
        <div class="name">${esc(f.name)}</div><div class="meta">${esc(t("n_pages", { n: f.pages }))} · ${esc(f.size_h)}</div>
        <div class="tools" style="opacity:1"><button class="mini" data-clear="${i}" title="${esc(t("remove"))}">${icon("x")}</button></div></div></div>`;
    };
    work.innerHTML = `<div class="cmp-pick">${slot(0)}${slot(1)}</div>`;
    $$("[data-pick]", work).forEach((b) => (b.onclick = async () => {
      const p = await App.api.pick_files("pdf", false); if (p && p[0]) this.set(+b.dataset.pick, p[0]); }));
    $$("[data-clear]", work).forEach((b) => (b.onclick = () => { this.slots[+b.dataset.clear] = null; App.renderWork(); }));
  },
  async set(i, path) {
    let info = await App.api.file_info(path);
    while (info.locked) { const pw = await App.askPassword(info.name); if (pw === null) return; info = await App.api.file_info(path, pw); if (!info.locked) info.password = pw; }
    if (info.error) return App.toast(t(info.error, { name: info.name }), true);
    this.slots[i] = info; App.renderWork();
  },
  onDrop(paths) {
    const pdfs = paths.filter((p) => p.toLowerCase().endsWith(".pdf"));
    for (const p of pdfs.slice(0, 2)) { const i = this.slots[0] ? 1 : 0; this.set(this.slots[0] && this.slots[1] ? 1 : i, p); }
    return true;
  },
  side(box) { box.innerHTML = `<div class="opt"><div class="note">${esc(t("cmp_note"))}</div></div>`; },
  validate() { return this.slots[0] && this.slots[1] ? "" : t("cmp_need_two"); },
  params() { return { files: this.slots.map((f) => ({ path: f.path, password: f.password || null })) }; },
  showDiff(res) {
    App.showResult(res);
    const s = res.stats || {};
    const rows = (res.diff || []).map((d) => {
      if (d.t === "eq") return `<div class="dc eq">${esc(d.a)}</div><div class="dc eq">${esc(d.b)}</div>`;
      const pa = d.pa ? `<span class="pg">${esc(t("page_short", { n: d.pa }))}</span>` : "", pb = d.pb ? `<span class="pg">${esc(t("page_short", { n: d.pb }))}</span>` : "";
      return `<div class="dc">${pa}${d.a ? `<del>${esc(d.a)}</del>` : ""}</div><div class="dc">${pb}${d.b ? `<ins>${esc(d.b)}</ins>` : ""}</div>`;
    }).join("");
    const box = el(`<div style="margin:0 0 24px"><div class="stats"><span class="stat"><b style="color:var(--danger)">${s.deleted || 0}</b>${esc(t("cmp_deleted"))}</span>
      <span class="stat"><b style="color:var(--ok)">${s.inserted || 0}</b>${esc(t("cmp_inserted"))}</span><span class="stat"><b style="color:var(--warn)">${s.changed || 0}</b>${esc(t("cmp_changed_n"))}</span></div>
      <div class="diff" style="max-height:46vh;overflow:auto"><div class="dh">${esc(t("cmp_original"))}</div><div class="dh">${esc(t("cmp_changed"))}</div>${rows}</div></div>`);
    $(".result").style.maxWidth = "1000px";
    $(".rfiles").before(box);
    this.slots = [null, null];
  },
  destroy() {},
};

// ───────────── HTML to PDF ─────────────
WS.html = {
  url: "",
  render(work) {
    const f = App.files[0];
    work.innerHTML = `<div class="drop" style="gap:16px"><div class="big-ic">${icon("html_to_pdf")}</div><h3>${esc(t("html_title"))}</h3>
      <div class="row" style="width:min(560px,90%)"><input class="field" id="url" style="height:46px;font-size:15px" placeholder="https://example.com" value="${esc(this.url)}"></div>
      <p>${esc(t("html_or"))}</p>
      ${f ? `<div class="term" style="font-size:13.5px">${esc(f.name)}<button id="hf-x">${icon("x")}</button></div>` : `<button class="btn" id="hf">${icon("upload")}${esc(t("html_file"))}</button>`}
      ${App.env.browser ? "" : `<div class="note warn">${esc(t("err_no_browser"))}</div>`}</div>`;
    $("#url", work).oninput = (e) => (this.url = e.target.value);
    $("#url", work).onkeydown = (e) => { if (e.key === "Enter") App.run(); };
    if ($("#hf", work)) $("#hf", work).onclick = () => App.pickFiles();
    if ($("#hf-x", work)) $("#hf-x", work).onclick = () => { App.files = []; App.renderWork(); };
    setTimeout(() => $("#url") && !f && $("#url").focus(), 50);
  },
  validate() { return this.url.trim() || App.files.length ? "" : t("err_need_url"); },
  params() { return App.files.length ? { files: [{ path: App.files[0].path }] } : { url: this.url.trim(), files: [] }; },
};

// ───────────── Scan to PDF ─────────────
WS.scan = {
  render(work, tool) {
    work.innerHTML = `<div class="page-bar"><button class="btn primary" id="sc-scan">${icon("scanner")}${esc(t("scan_now"))}</button>
      <button class="btn" id="sc-photo">${icon("photo")}${esc(t("scan_photos"))}</button><span class="spacer"></span>
      <span class="hint">${esc(t("scan_hint"))}</span></div><div id="sc-files"></div>`;
    $("#sc-scan", work).onclick = () => this.scan();
    $("#sc-photo", work).onclick = () => App.pickFiles("image");
    const box = $("#sc-files", work);
    if (!App.files.length) box.innerHTML = `<div class="drop" style="min-height:320px"><div class="big-ic">${icon("scan_to_pdf")}</div><h3>${esc(t("scan_empty"))}</h3><p>${esc(t("scan_empty_sub"))}</p></div>`;
    else WS.files.render(box, Object.assign({}, tool, { reorder: true, multi: true }));
  },
  async scan() {
    App.modal(`<div class="progress-box"><div class="spinner"></div><h3>${esc(t("scanning"))}</h3><div class="pmsg">${esc(t("scan_dialog"))}</div></div>`, true);
    const info = await App.api.scan();
    App.closeModal();
    if (info.cancelled) return;
    if (info.error) return App.toast(t(info.error, info.args || {}), true, 7000);
    App.files.push(info); App.renderWork();
  },
  validate() { return App.files.length ? "" : t("err_no_scans"); },
  params() { return {}; },
};
