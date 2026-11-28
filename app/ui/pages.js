// Page-level workspaces: select pages (remove / extract), split preview, organize.
const Thumbs = {
  cache: {},
  // loads thumbnails in small batches; cb(i, url) for each page
  async load(path, password, count, cb, width = 180) {
    const key = path + "|" + width;
    const c = (this.cache[key] = this.cache[key] || {});
    for (let i = 0; i < count; i++) if (c[i]) cb(i, c[i]);
    for (let start = 0; start < count; start += 8) {
      const need = [...Array(Math.min(8, count - start)).keys()].map((k) => start + k).filter((i) => !c[i]);
      if (!need.length) continue;
      const res = await App.api.thumbs(path, need[0], need[need.length - 1] - need[0] + 1, width, password || null);
      for (const r of res) { c[r.i] = r.url; cb(r.i, r.url); }
      if (!document.body.contains(document.querySelector(".pages, .vthumbs"))) return;
    }
  },
};

function pageCard(i, label, extra = "") {
  return `<div class="pcard" data-i="${i}"><div class="pthumb"><img data-p="${i}" alt=""></div><div class="plabel">${esc(label)}</div>${extra}</div>`;
}

// ───────────── select pages (remove / extract) ─────────────
WS.select = {
  render(work, tool) {
    const f = App.files[0];
    this.sel = this.sel && this.path === f.path ? this.sel : new Set();
    this.path = f.path;
    work.innerHTML = `<div class="page-bar"><span class="hint">${esc(t(tool.selectMode === "remove" ? "pick_remove" : "pick_extract"))}</span>
      <span class="spacer"></span><button class="btn ghost" data-a="all">${esc(t("select_all"))}</button>
      <button class="btn ghost" data-a="none">${esc(t("select_none"))}</button><button class="btn ghost" data-a="inv">${esc(t("invert"))}</button>
      <button class="btn ghost" data-a="file">${icon("x")}${esc(f.name)}</button></div>
      <div class="pages" id="pg">${[...Array(f.pages).keys()].map((i) => pageCard(i, t("page_n", { n: i + 1 }))).join("")}</div>`;
    const paint = () => { $$(".pcard", work).forEach((c) => c.classList.toggle(tool.selectMode === "remove" ? "del" : "sel", this.sel.has(+c.dataset.i)));
      if (tool.selectMode === "remove") $$(".pcard", work).forEach((c) => c.classList.toggle("sel", this.sel.has(+c.dataset.i)));
      const s = $("#selcount"); if (s) s.textContent = t("selected_n", { n: this.sel.size }); };
    $$(".pcard", work).forEach((c) => (c.onclick = (e) => {
      const i = +c.dataset.i;
      if (e.shiftKey && this.last !== undefined) { const [a, b] = [Math.min(i, this.last), Math.max(i, this.last)]; for (let k = a; k <= b; k++) this.sel.add(k); }
      else this.sel.has(i) ? this.sel.delete(i) : this.sel.add(i);
      this.last = i; paint(); }));
    $$("[data-a]", work).forEach((b) => (b.onclick = () => {
      const a = b.dataset.a;
      if (a === "all") for (let i = 0; i < f.pages; i++) this.sel.add(i);
      if (a === "none") this.sel.clear();
      if (a === "inv") { const n = new Set(); for (let i = 0; i < f.pages; i++) if (!this.sel.has(i)) n.add(i); this.sel = n; }
      if (a === "file") { App.files = []; this.sel = new Set(); return App.renderWork(); }
      paint(); }));
    Thumbs.load(f.path, f.password, f.pages, (i, url) => { const im = $(`img[data-p="${i}"]`, work); if (im) im.src = url; });
    paint();
  },
  side(box) { box.insertAdjacentHTML("afterbegin", `<div class="opt"><div class="note" id="selcount">${esc(t("selected_n", { n: this.sel.size }))}</div></div>`); },
  validate() { return this.sel.size ? "" : t("err_no_pages"); },
  params() { return { pages: Array.from(this.sel).sort((a, b) => a - b) }; },
};

// ───────────── split preview ─────────────
const RANGE_COLORS = ["#8B7FE8", "#2CC5C0", "#F5A524", "#EC6FB0", "#4FA3F7", "#3DD68C", "#FF6B7A", "#B37FEB"];
WS.split = {
  render(work) {
    const f = App.files[0];
    work.innerHTML = `<div class="page-bar"><span class="hint" id="split-hint"></span><span class="spacer"></span>
      <button class="btn ghost" id="sp-file">${icon("x")}${esc(f.name)}</button></div>
      <div class="pages" id="pg">${[...Array(f.pages).keys()].map((i) => pageCard(i, t("page_n", { n: i + 1 }), `<span class="range-tag hidden"></span>`)).join("")}</div>`;
    $("#sp-file", work).onclick = () => { App.files = []; App.renderWork(); };
    Thumbs.load(f.path, f.password, f.pages, (i, url) => { const im = $(`img[data-p="${i}"]`, work); if (im) im.src = url; });
    this.onOpt();
  },
  groups() {
    const f = App.files[0], o = App.opts, n = f.pages, g = [];
    if (o.mode === "every") { const k = Math.max(1, +o.every || 1); for (let a = 0; a < n; a += k) g.push([a, Math.min(n, a + k) - 1]); }
    else if (o.mode === "ranges") {
      for (const part of String(o.ranges || "").replace(/\s/g, "").split(",")) {
        const m = part.match(/^(\d*)-(\d*)$|^(\d+)$/); if (!m) continue;
        let a, b; if (m[3]) a = b = +m[3]; else { a = m[1] ? +m[1] : 1; b = m[2] ? +m[2] : n; }
        if (a >= 1 && b >= 1 && a <= n && b <= n) g.push([Math.min(a, b) - 1, Math.max(a, b) - 1]);
      }
    }
    return g;
  },
  onOpt() {
    const work = $("#work"); if (!work || !$("#pg", work)) return;
    const g = this.groups(), o = App.opts;
    $$(".pcard", work).forEach((c) => { const tag = $(".range-tag", c); tag.classList.add("hidden"); c.style.borderColor = ""; });
    g.forEach(([a, b], gi) => {
      const col = RANGE_COLORS[gi % RANGE_COLORS.length];
      for (let i = a; i <= b; i++) {
        const c = $(`.pcard[data-i="${i}"]`, work); if (!c) continue;
        c.style.borderColor = col;
        if (i === a) { const tag = $(".range-tag", c); tag.classList.remove("hidden"); tag.style.background = col; tag.textContent = o.merge_ranges && o.mode === "ranges" ? "1" : String(gi + 1); }
      }
    });
    const h = $("#split-hint");
    if (h) h.textContent = o.mode === "size" ? t("split_size_hint") : g.length ? t("split_files_n", { n: o.merge_ranges && o.mode === "ranges" ? 1 : g.length }) : t("split_enter_ranges");
  },
};

// ───────────── organize ─────────────
WS.organize = {
  items: null,
  render(work) {
    if (!this.items || this.items._files !== App.files.map((f) => f.path).join("|")) this.reset();
    const fileIdx = (p) => App.files.findIndex((f) => f.path === p);
    work.innerHTML = `<div class="page-bar"><span class="hint">${esc(t("organize_hint"))}</span><span class="spacer"></span>
      <button class="btn ghost" id="og-add">${icon("plus")}${esc(t("add_file"))}</button>
      <button class="btn ghost" id="og-blank">${icon("blank")}${esc(t("add_blank"))}</button>
      <button class="btn ghost" id="og-reset">${icon("undo")}${esc(t("reset"))}</button></div>
      <div class="pages" id="og">${this.items.map((it, k) => it.blank
        ? `<div class="pcard" data-k="${k}"><div class="pthumb"><div class="blank"></div></div><div class="plabel">${esc(t("blank_page"))}</div>${this.tools(k)}</div>`
        : `<div class="pcard" data-k="${k}"><div class="pthumb"><img data-f="${fileIdx(it.path)}" data-p="${it.page}" style="transform:rotate(${it.rotate}deg)"></div>
           <div class="plabel">${App.files.length > 1 ? `<span style="color:${RANGE_COLORS[fileIdx(it.path) % RANGE_COLORS.length]}">●</span> ` : ""}${esc(t("page_n", { n: it.page + 1 }))}</div>${this.tools(k)}</div>`).join("")}</div>`;
    $("#og-add", work).onclick = () => App.pickFiles();
    $("#og-blank", work).onclick = () => { this.items.push({ blank: true }); this.render(work); };
    $("#og-reset", work).onclick = () => { this.reset(); this.render(work); };
    $$("[data-act]", work).forEach((b) => (b.onclick = (e) => {
      e.stopPropagation();
      const k = +b.dataset.k, it = this.items[k];
      if (b.dataset.act === "l") it.rotate = ((it.rotate || 0) + 270) % 360;
      if (b.dataset.act === "r") it.rotate = ((it.rotate || 0) + 90) % 360;
      if (b.dataset.act === "d") this.items.splice(k, 1);
      if (b.dataset.act === "b") this.items.splice(k + 1, 0, { blank: true });
      this.render(work);
    }));
    sortable($("#og", work), ".pcard", (from, to) => { const [x] = this.items.splice(from, 1); this.items.splice(to, 0, x); this.render(work); });
    App.files.forEach((f, fi) => Thumbs.load(f.path, f.password, f.pages, (i, url) => {
      $$(`img[data-f="${fi}"][data-p="${i}"]`, work).forEach((im) => (im.src = url)); }));
  },
  tools(k) {
    return `<div class="tools"><button class="mini" data-act="l" data-k="${k}" title="${esc(t("rotate_left"))}">${icon("rotl")}</button>
      <button class="mini" data-act="r" data-k="${k}" title="${esc(t("rotate_right"))}">${icon("rotr")}</button>
      <button class="mini" data-act="b" data-k="${k}" title="${esc(t("insert_blank"))}">${icon("blank")}</button>
      <button class="mini" data-act="d" data-k="${k}" title="${esc(t("remove"))}">${icon("trash")}</button></div>`;
  },
  reset() {
    const old = this.items && !this.items._reset ? this.items : null;
    this.items = [];
    for (const f of App.files) {
      const already = old && old.some((it) => it.path === f.path);
      if (already) continue;
      for (let i = 0; i < f.pages; i++) this.items.push({ path: f.path, page: i, rotate: 0 });
    }
    if (old) this.items = old.filter((it) => it.blank || App.files.some((f) => f.path === it.path)).concat(this.items);
    this.items._files = App.files.map((f) => f.path).join("|");
  },
  side(box) { box.insertAdjacentHTML("afterbegin", `<div class="opt"><div class="note">${esc(t("organize_count", { n: this.items.length }))}</div></div>`); },
  validate() { return this.items.length ? "" : t("err_no_pages"); },
  params() {
    return { items: this.items.map((it) => it.blank ? { blank: true }
      : { path: it.path, page: it.page, rotate: it.rotate || 0, password: (App.files.find((f) => f.path === it.path) || {}).password || null }) };
  },
  destroy() { this.items = null; },
};
