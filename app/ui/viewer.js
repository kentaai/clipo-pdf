// Page viewer with an item layer: used by Edit, Sign, Crop and Redact.
// All item coordinates are PDF points measured from the visible top-left corner of the page.
class Viewer {
  constructor(work, file, cfg) {
    this.work = work; this.file = file; this.cfg = cfg;
    this.cur = cfg.page || 0; this.zoom = 1; this.scale = 1;
    work.innerHTML = `<div class="viewer"><div class="vthumbs"></div><div class="vmain">
      <div class="vtoolbar">${cfg.toolbar || ""}<span class="spacer"></span>
        <button class="tb" data-z="-1" title="${esc(t("zoom_out"))}">${icon("zoomout")}</button>
        <span class="tb" id="zoomv" style="pointer-events:none;min-width:52px;justify-content:center">100%</span>
        <button class="tb" data-z="1" title="${esc(t("zoom_in"))}">${icon("zoomin")}</button></div>
      <div class="vstage"><div class="vpage"><img class="bg" alt=""><div class="vlayer"></div></div></div></div></div>`;
    this.thumbs = $(".vthumbs", work); this.stage = $(".vstage", work); this.page = $(".vpage", work);
    this.layer = $(".vlayer", work); this.img = $("img.bg", work);
    this.thumbs.innerHTML = [...Array(file.pages).keys()].map((i) => `<div class="vthumb" data-i="${i}"><img data-p="${i}"><span>${i + 1}</span></div>`).join("");
    $$(".vthumb", this.thumbs).forEach((x) => (x.onclick = () => this.show(+x.dataset.i)));
    Thumbs.load(file.path, file.password, file.pages, (i, url) => { const im = $(`img[data-p="${i}"]`, this.thumbs); if (im) im.src = url; }, 120);
    $$("[data-z]", work).forEach((b) => (b.onclick = () => { this.zoom = Math.max(0.5, Math.min(3, this.zoom + (+b.dataset.z) * 0.25)); this.layout(); }));
    this._resize = () => this.layout();
    window.addEventListener("resize", this._resize);
    this.show(this.cur);
  }
  size(i = this.cur) { return this.file.sizes[i]; }
  layout() {
    const [pw, ph] = this.size();
    const avail = Math.max(300, this.stage.clientWidth - 52);
    const fit = Math.min(avail / pw, Math.max(200, this.stage.clientHeight - 52) / ph); // whole page visible
    this.scale = Math.max(0.3, fit) * this.zoom;
    this.page.style.width = pw * this.scale + "px";
    this.page.style.height = ph * this.scale + "px";
    $("#zoomv", this.work).textContent = Math.round(this.zoom * 100) + "%";
    const want = Math.min(2600, Math.round(pw * this.scale * (window.devicePixelRatio || 1)));
    if (!this._imgW || want > this._imgW * 1.15 || this._imgPage !== this.cur) this.loadImage(want);
    if (this.cfg.onLayout) this.cfg.onLayout(this);
  }
  async loadImage(width) {
    const page = this.cur;
    this._imgW = width; this._imgPage = page;
    const url = await App.api.page_image(this.file.path, page, width, this.file.password || null);
    if (this.cur === page) this.img.src = url;
  }
  show(i) {
    this.cur = Math.max(0, Math.min(this.file.pages - 1, i));
    $$(".vthumb", this.thumbs).forEach((x) => x.classList.toggle("on", +x.dataset.i === this.cur));
    const th = $(`.vthumb[data-i="${this.cur}"]`, this.thumbs); if (th) th.scrollIntoView({ block: "nearest" });
    this._imgW = 0;
    this.layout();
    if (this.cfg.onPage) this.cfg.onPage(this);
  }
  // pointer position in page points
  pt(e) {
    const r = this.page.getBoundingClientRect();
    const [pw, ph] = this.size();
    return { x: Math.max(0, Math.min(pw, (e.clientX - r.left) / this.scale)), y: Math.max(0, Math.min(ph, (e.clientY - r.top) / this.scale)) };
  }
  destroy() { window.removeEventListener("resize", this._resize); }
}

// ───────────── items (edit + sign) ─────────────
// angles are degrees, clockwise on screen (y grows downwards)
const normDeg = (d) => { d = ((d % 360) + 360) % 360; return Math.abs(d - 360) < 1e-6 ? 0 : Math.round(d * 10) / 10; };
const turn = (x, y, deg) => { const a = deg * Math.PI / 180, c = Math.cos(a), s = Math.sin(a); return [x * c - y * s, x * s + y * c]; };
// Shift = steps of 15°; otherwise it sticks to 0/90/180/270 when close to them
const snapDeg = (d, fine) => { d = normDeg(d); if (fine) return normDeg(Math.round(d / 15) * 15); const r = Math.round(d / 90) * 90; return Math.abs(d - r) < 4 ? normDeg(r) : d; };
const Items = {
  list: [], sel: null, undo: [],
  reset() { this.list = []; this.sel = null; this.undo = []; },
  snap() { this.undo.push(JSON.stringify(this.list)); if (this.undo.length > 60) this.undo.shift(); },
  back() { if (this.undo.length) { this.list = JSON.parse(this.undo.pop()); this.sel = null; return true; } return false; },
  add(it) { this.snap(); it.id = "i" + Math.random().toString(36).slice(2, 9); this.list.push(it); this.sel = it.id; return it; },
  get(id) { return this.list.find((x) => x.id === id); },
  remove(id) { this.snap(); this.list = this.list.filter((x) => x.id !== id); if (this.sel === id) this.sel = null; },
  bbox(it) {
    if (it.type === "line" || it.type === "arrow") return { x: Math.min(it.x1, it.x2), y: Math.min(it.y1, it.y2), w: Math.abs(it.x2 - it.x1), h: Math.abs(it.y2 - it.y1) };
    if (it.type === "pen") { const xs = it.points.map((p) => p[0]), ys = it.points.map((p) => p[1]); const x = Math.min(...xs), y = Math.min(...ys); return { x, y, w: Math.max(...xs) - x, h: Math.max(...ys) - y }; }
    return { x: it.x, y: it.y, w: it.w || 0, h: it.h || 0 };
  },
  move(it, dx, dy) {
    if (it.type === "line" || it.type === "arrow") { it.x1 += dx; it.x2 += dx; it.y1 += dy; it.y2 += dy; }
    else if (it.type === "pen") it.points = it.points.map((p) => [p[0] + dx, p[1] + dy]);
    else { it.x += dx; it.y += dy; }
  },
  isPath(it) { return it.type === "line" || it.type === "arrow" || it.type === "pen"; },
  // turn an item by `deg` (clockwise, as seen on screen) around the centre c of its box.
  // Boxes keep the angle in it.rot; lines, arrows and pen strokes get their points turned.
  rotate(it, deg, c) {
    if (!this.isPath(it)) { it.rot = normDeg((it.rot || 0) + deg); return; }
    const t = (x, y) => { const [ox, oy] = turn(x - c.x, y - c.y, deg); return [c.x + ox, c.y + oy]; };
    if (it.type === "pen") it.points = it.points.map((p) => t(p[0], p[1]));
    else { [it.x1, it.y1] = t(it.x1, it.y1); [it.x2, it.y2] = t(it.x2, it.y2); }
  },
  // DOM for one item at the given scale
  node(it, s) {
    const b = this.bbox(it), pad = (it.width || 2) * s;
    const n = el(`<div class="vitem" data-id="${it.id}"></div>`);
    n.style.left = b.x * s + "px"; n.style.top = b.y * s + "px";
    n.style.width = Math.max(4, b.w * s) + "px"; n.style.height = Math.max(4, b.h * s) + "px";
    if (it.opacity !== undefined && it.type !== "highlight") n.style.opacity = it.opacity;
    if (it.type === "text") {
      n.style.width = "auto"; n.style.height = "auto";
      n.innerHTML = `<div class="txt" style="font-family:'${esc(it.font || "Arial")}';font-size:${it.size * s}px;color:${it.color};
        font-weight:${it.bold ? 700 : 400};font-style:${it.italic ? "italic" : "normal"};text-decoration:${it.underline ? "underline" : "none"}">${esc(it.text)}</div>`;
    } else if (it.type === "image") {
      n.innerHTML = `<img src="${it.src}">`;
    } else if (it.type === "rect" || it.type === "ellipse" || it.type === "whiteout" || it.type === "highlight") {
      const fill = it.type === "whiteout" ? "#fff" : it.type === "highlight" ? it.color : it.fill || "none";
      const stroke = it.type === "rect" || it.type === "ellipse" ? it.stroke || "none" : "none";
      const op = it.type === "highlight" ? it.opacity ?? 0.4 : 1;
      const sw = (it.width || 2) * s;
      n.innerHTML = it.type === "ellipse"
        ? `<svg viewBox="0 0 ${b.w * s} ${b.h * s}" preserveAspectRatio="none"><ellipse cx="${b.w * s / 2}" cy="${b.h * s / 2}" rx="${Math.max(0, b.w * s / 2 - sw / 2)}" ry="${Math.max(0, b.h * s / 2 - sw / 2)}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"/></svg>`
        : `<svg viewBox="0 0 ${b.w * s} ${b.h * s}" preserveAspectRatio="none"><rect x="${sw / 2}" y="${sw / 2}" width="${Math.max(0, b.w * s - sw)}" height="${Math.max(0, b.h * s - sw)}" fill="${fill}" fill-opacity="${op}" stroke="${stroke}" stroke-width="${stroke === "none" ? 0 : sw}"/></svg>`;
      if (it.type === "whiteout") n.style.outline = "1px dashed rgba(0,0,0,.18)";
    } else {
      // line / arrow / pen drawn in page coordinates relative to the bbox
      n.style.left = b.x * s - pad + "px"; n.style.top = b.y * s - pad + "px";
      n.style.width = b.w * s + 2 * pad + "px"; n.style.height = b.h * s + 2 * pad + "px";
      const X = (x) => (x - b.x) * s + pad, Y = (y) => (y - b.y) * s + pad;
      const col = it.stroke || it.color || "#000", sw = (it.width || 2) * s;
      let inner = "";
      if (it.type === "pen") inner = `<polyline points="${it.points.map((p) => X(p[0]) + "," + Y(p[1])).join(" ")}" fill="none" stroke="${col}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"/>`;
      else {
        inner = `<line x1="${X(it.x1)}" y1="${Y(it.y1)}" x2="${X(it.x2)}" y2="${Y(it.y2)}" stroke="${col}" stroke-width="${sw}" stroke-linecap="round"/>`;
        if (it.type === "arrow") {
          const a = Math.atan2(it.y2 - it.y1, it.x2 - it.x1), L = Math.max(8, (it.width || 2) * 4) * s;
          const p = (d) => `${X(it.x2) - L * Math.cos(a + d)},${Y(it.y2) - L * Math.sin(a + d)}`;
          inner += `<polygon points="${X(it.x2)},${Y(it.y2)} ${p(-0.45)} ${p(0.45)}" fill="${col}"/>`;
        }
      }
      n.innerHTML = `<svg>${inner}</svg>`;
      n.dataset.line = "1";
    }
    if (!n.dataset.line) n.insertAdjacentHTML("beforeend", `<span class="h nw"></span><span class="h ne"></span><span class="h sw"></span><span class="h se"></span>`);
    const rot = it.rot || 0, back = rot ? ` style="transform:rotate(${-rot}deg)"` : "";
    n.insertAdjacentHTML("beforeend", `<span class="rot-stem"></span><span class="h rot" title="${esc(t("o_rotation"))}">${icon("rotate")}</span>
      <button class="mini del-x" title="${esc(t("remove"))}"${back}>${icon("trash")}</button>`);
    if (rot) n.style.transform = `rotate(${rot}deg)`;
    return n;
  },
};

// shared item editing (select / move / resize / draw) for the edit and sign workspaces
function itemEditor(v, mode) {
  const st = { tool: "select", draft: null, turning: null };
  const paint = () => {
    v.layer.innerHTML = "";
    for (const it of Items.list.filter((x) => x.page === v.cur)) {
      const n = Items.node(it, v.scale);
      if (it.id === Items.sel) n.classList.add("selected");
      if (st.turning && st.turning.id === it.id) n.insertAdjacentHTML("beforeend",
        `<span class="rot-badge" style="transform:translateX(-50%) rotate(${-(it.rot || 0)}deg)">${Math.round(st.turning.deg)}°</span>`);
      v.layer.appendChild(n);
    }
    v.layer.classList.toggle("drawing", st.tool !== "select");
    if (mode.onPaint) mode.onPaint();
  };
  v.cfg.onPage = paint; v.cfg.onLayout = paint;
  // item box in page points; a text's size is read from how it is laid out on screen
  const boxOf = (it) => {
    const n = it.type === "text" && $(`.vitem[data-id="${it.id}"]`, v.layer);
    return n ? { x: it.x, y: it.y, w: Math.max(1, n.offsetWidth / v.scale), h: Math.max(1, n.offsetHeight / v.scale) } : Items.bbox(it);
  };
  const startEdit = (n, it) => {
    const tx = $(".txt", n); if (!tx) return;
    tx.contentEditable = "true"; tx.focus();
    document.getSelection().selectAllChildren(tx);
    tx.onblur = () => { const val = tx.innerText.replace(/\n$/, ""); tx.contentEditable = "false";
      if (!val.trim()) { Items.remove(it.id); } else if (val !== it.text) { Items.snap(); it.text = val; } paint(); };
    tx.onkeydown = (e) => { e.stopPropagation(); if (e.key === "Escape") tx.blur(); };
  };
  v.layer.onpointerdown = (e) => {
    if (e.button !== 0) return;
    const del = e.target.closest(".del-x");
    if (del) { Items.remove(del.parentElement.dataset.id); paint(); mode.changed(); return; }
    const p = v.pt(e);
    const node = e.target.closest(".vitem");
    if (st.tool === "select" || (node && st.tool !== "pen")) {
      if (!node) { Items.sel = null; paint(); mode.changed(); return; }
      const it = Items.get(node.dataset.id);
      if ($(".txt", node) && $(".txt", node).isContentEditable) return;
      Items.sel = it.id; paint(); mode.changed();
      const hEl = e.target.closest(".h");
      const handle = hEl ? (hEl.classList.contains("rot") ? "rot" : [...hEl.classList].find((c) => c.length === 2)) : null;
      const start = JSON.stringify(it), p0 = p, b0 = boxOf(it), rot0 = Items.isPath(it) ? 0 : it.rot || 0;
      const c0 = { x: b0.x + b0.w / 2, y: b0.y + b0.h / 2 };
      // a box resized in its own (unrotated) frame, shifted so the opposite corner stays where it is on the page
      const keepCorner = (x, y, w, h) => { const [ox, oy] = turn(x + w / 2 - c0.x, y + h / 2 - c0.y, rot0); return { x: c0.x + ox - w / 2, y: c0.y + oy - h / 2 }; };
      let moved = false;
      v.layer.setPointerCapture(e.pointerId);
      v.layer.onpointermove = (m) => {
        const q = v.pt(m), dx = q.x - p0.x, dy = q.y - p0.y;
        if (!moved && Math.hypot(dx, dy) < 1.5) return;
        if (!moved) { Items.undo.push(start); moved = true; }
        Object.assign(it, JSON.parse(start));
        if (!handle) Items.move(it, dx, dy);
        else if (handle === "rot") {
          const a = (Math.atan2(q.y - c0.y, q.x - c0.x) - Math.atan2(p0.y - c0.y, p0.x - c0.x)) * 180 / Math.PI;
          const deg = snapDeg(rot0 + a, m.shiftKey);
          Items.rotate(it, deg - rot0, c0);
          st.turning = { id: it.id, deg };
        } else if (it.type === "text") {
          // corners of a text scale its font size
          const [lx, ly] = turn(dx, dy, -rot0);
          const gx = handle.includes("e") ? lx : -lx, gy = handle.includes("s") ? ly : -ly;
          let f = 1 + (gx * b0.w + gy * b0.h) / (b0.w * b0.w + b0.h * b0.h);
          f = Math.max(4 / it.size, Math.min(200 / it.size, f));
          const w = b0.w * f, h = b0.h * f;
          Object.assign(it, keepCorner(handle.includes("w") ? b0.x + b0.w - w : b0.x, handle.includes("n") ? b0.y + b0.h - h : b0.y, w, h));
          it.size = Math.round(it.size * f * 10) / 10;
        } else {
          const [lx, ly] = turn(dx, dy, -rot0);
          let { x, y, w, h } = b0;
          if (handle.includes("e")) w = Math.max(6, b0.w + lx); if (handle.includes("s")) h = Math.max(6, b0.h + ly);
          if (handle.includes("w")) { x = b0.x + Math.min(lx, b0.w - 6); w = b0.w - (x - b0.x); }
          if (handle.includes("n")) { y = b0.y + Math.min(ly, b0.h - 6); h = b0.h - (y - b0.y); }
          if (it.type === "image" && it.keepRatio !== false) { const r = b0.h / b0.w; if (handle.includes("n")) y = b0.y + b0.h - w * r; h = w * r; }
          Object.assign(it, keepCorner(x, y, w, h), { w, h });
        }
        paint();
      };
      v.layer.onpointerup = () => { v.layer.onpointermove = null; v.layer.onpointerup = null;
        if (st.turning) { st.turning = null; paint(); }
        if (!moved && !handle && it.type === "text") startEdit($(`.vitem[data-id="${it.id}"]`, v.layer), it); mode.changed(); };
      return;
    }
    // creating
    const d = mode.defaults();
    if (st.tool === "text") {
      const it = Items.add({ type: "text", page: v.cur, x: p.x, y: p.y - d.size * 0.6, text: t("type_here"), size: d.size, color: d.color, font: d.font, bold: d.bold, italic: d.italic, w: 0, h: d.size * 1.25 });
      paint(); startEdit($(`.vitem[data-id="${it.id}"]`, v.layer), it); st.tool = "select"; mode.toolChanged("select"); mode.changed(); return;
    }
    v.layer.setPointerCapture(e.pointerId);
    let it;
    if (st.tool === "pen") it = { type: "pen", page: v.cur, points: [[p.x, p.y]], stroke: d.color, width: d.width };
    else if (st.tool === "line" || st.tool === "arrow") it = { type: st.tool, page: v.cur, x1: p.x, y1: p.y, x2: p.x, y2: p.y, stroke: d.color, width: d.width };
    else it = { type: st.tool, page: v.cur, x: p.x, y: p.y, w: 1, h: 1, stroke: d.color, fill: d.fill, width: d.width, color: st.tool === "highlight" ? d.hl : d.color, opacity: st.tool === "highlight" ? 0.4 : undefined };
    Items.add(it);
    v.layer.onpointermove = (m) => {
      const q = v.pt(m);
      if (it.type === "pen") it.points.push([q.x, q.y]);
      else if (it.type === "line" || it.type === "arrow") { it.x2 = q.x; it.y2 = q.y; }
      else { it.x = Math.min(p.x, q.x); it.y = Math.min(p.y, q.y); it.w = Math.abs(q.x - p.x); it.h = Math.abs(q.y - p.y); }
      paint();
    };
    v.layer.onpointerup = () => {
      v.layer.onpointermove = null; v.layer.onpointerup = null;
      const b = Items.bbox(it);
      if ((it.type === "pen" && it.points.length < 2) || (it.type !== "pen" && b.w < 3 && b.h < 3)) { Items.list.pop(); Items.undo.pop(); Items.sel = null; }
      paint(); mode.changed();
    };
  };
  const keys = (e) => {
    if (!document.body.contains(v.layer)) return document.removeEventListener("keydown", keys);
    if (document.activeElement && (document.activeElement.isContentEditable || /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName))) return;
    if ((e.key === "Delete" || e.key === "Backspace") && Items.sel) { Items.remove(Items.sel); paint(); mode.changed(); }
    if (e.ctrlKey && e.key.toLowerCase() === "z") { if (Items.back()) { paint(); mode.changed(); } }
    if (e.key === "PageDown" || e.key === "ArrowRight" && !Items.sel) v.show(v.cur + 1);
    if (e.key === "PageUp" || e.key === "ArrowLeft" && !Items.sel) v.show(v.cur - 1);
  };
  document.addEventListener("keydown", keys);
  return { st, paint, boxOf, setTool(tl) { st.tool = tl; Items.sel = null; paint(); } };
}

// ───────────── Edit ─────────────
const EDIT_TOOLS = ["select", "text", "image", "rect", "ellipse", "line", "arrow", "pen", "highlight", "whiteout"];
WS.editor = {
  full: true,
  def: { color: "#1F4FD8", size: 16, font: "Arial", bold: false, italic: false, width: 2, fill: null, hl: "#FFE14D" },
  render(work) {
    if (!this.keep) Items.reset();
    this.keep = false;
    const f = App.files[0];
    const tb = EDIT_TOOLS.map((x) => `<button class="tb ${x === "select" ? "on" : ""}" data-tool="${x}" title="${esc(t("et_" + x))}">${icon(x)}</button>`).join("") +
      `<span class="sep"></span><button class="tb" id="undo" title="${esc(t("undo"))}">${icon("undo")}</button>`;
    this.v = new Viewer(work, f, { toolbar: tb });
    const self = this;
    this.ed = itemEditor(this.v, {
      defaults: () => self.def,
      changed: () => App.renderSide(),
      toolChanged: (tl) => $$("[data-tool]", work).forEach((b) => b.classList.toggle("on", b.dataset.tool === tl)),
    });
    $$("[data-tool]", work).forEach((b) => (b.onclick = async () => {
      const tl = b.dataset.tool;
      if (tl === "image") {
        const p = await App.api.pick_files("image", false);
        if (p && p[0]) {
          const src = await App.api.image_data(p[0], 1400);
          const im = new Image(); im.src = src; await im.decode();
          const [pw, ph] = this.v.size(); const w = pw * 0.35, h = w * im.height / im.width;
          Items.add({ type: "image", page: this.v.cur, x: (pw - w) / 2, y: (ph - h) / 2, w, h, src });
          this.ed.paint(); App.renderSide();
        }
        return;
      }
      $$("[data-tool]", work).forEach((x) => x.classList.toggle("on", x === b));
      this.ed.setTool(tl); App.renderSide();
    }));
    $("#undo", work).onclick = () => { if (Items.back()) { this.ed.paint(); App.renderSide(); } };
  },
  side(box) {
    const it = Items.sel && Items.get(Items.sel);
    const tool = this.ed ? this.ed.st.tool : "select";
    const d = this.def;
    const target = it || d;
    const kind = it ? it.type : tool;
    let html = `<div class="opt"><div class="note">${esc(t(it ? "et_selected" : "et_hint"))}</div></div>`;
    const showText = kind === "text";
    const showStroke = ["rect", "ellipse", "line", "arrow", "pen"].includes(kind);
    const color = it ? (it.type === "text" ? it.color : it.type === "highlight" ? it.color : it.stroke) : (kind === "highlight" ? d.hl : d.color);
    if (showText || showStroke || kind === "highlight" || kind === "select") {
      html += `<div class="opt"><label>${esc(t("o_color"))}</label><div class="row" style="flex-wrap:wrap;gap:6px">
        ${["#111111", "#1F4FD8", "#D0021B", "#00A86B", "#F5A524", "#8B5CF6", "#FFE14D", "#FFFFFF"].map((c) => `<button class="colorpick" data-c="${c}" style="background:${c};width:28px;height:28px;flex:none"></button>`).join("")}
        <span class="colorpick" style="width:28px;height:28px"><input type="color" id="cc" value="${color || "#111111"}"></span></div></div>`;
    }
    if (showText || (!it && kind === "select")) {
      html += `<div class="opt"><label>${esc(t("o_font"))}</label><select class="field" id="font">${FONTS.map((x) => `<option ${target.font === x ? "selected" : ""}>${x}</option>`).join("")}</select></div>
        <div class="row opt"><div><label class="lbl">${esc(t("o_size"))}</label><input class="field" type="number" id="fsize" min="4" max="200" value="${Math.round(target.size || d.size)}"></div>
        <div class="seg" style="align-self:flex-end"><button id="fb" class="${target.bold ? "on" : ""}"><b>B</b></button><button id="fi" class="${target.italic ? "on" : ""}"><i>I</i></button></div></div>`;
    }
    if (showStroke) {
      html += `<div class="opt"><label>${esc(t("o_line_width"))}: <b id="wv">${target.width || 2}</b></label><input type="range" class="range" id="lw" min="1" max="12" value="${target.width || 2}"></div>`;
      if (kind === "rect" || kind === "ellipse") html += `<div class="opt"><label class="check ${target.fill ? "on" : ""}" id="fillc"><span class="box">${icon("check")}</span><span>${esc(t("o_fill"))}</span></label></div>`;
    }
    if (it) html += `<div class="opt"><label>${esc(t("o_rotation"))}</label><div class="row rot-row">
      ${Items.isPath(it) ? "" : `<input class="field" type="number" id="rdeg" min="-360" max="360" step="1" value="${Math.round((it.rot || 0) * 10) / 10}"><span class="deg">°</span>`}
      <button class="btn" id="rleft" title="${esc(t("rotate_left"))}"><span class="flip">${icon("rotate")}</span>90°</button>
      <button class="btn" id="rright" title="${esc(t("rotate_right"))}">${icon("rotate")}90°</button>
      ${Items.isPath(it) ? "" : `<button class="btn ghost" id="r0" title="${esc(t("reset"))}">0°</button>`}</div></div>`;
    if (it && it.type === "image") html += `<div class="opt"><label>${esc(t("o_opacity"))}</label><input type="range" class="range" id="iop" min="10" max="100" value="${Math.round((it.opacity ?? 1) * 100)}"></div>`;
    if (it) html += `<div class="opt row"><button class="btn" id="dup">${esc(t("duplicate_all"))}</button><button class="btn danger" id="rm">${icon("trash")}</button></div>`;
    html += `<div class="opt"><div class="note">${esc(t("et_count", { n: Items.list.length }))}</div></div>`;
    box.innerHTML = html;
    const apply = (fn) => { if (it) { Items.snap(); fn(it); } else fn(d); this.ed.paint(); };
    $$("[data-c]", box).forEach((b) => (b.onclick = () => apply((o) => { if (o === d) { if (kind === "highlight") d.hl = b.dataset.c; else d.color = b.dataset.c; } else if (o.type === "text" || o.type === "highlight") o.color = b.dataset.c; else o.stroke = b.dataset.c; })));
    if ($("#cc", box)) $("#cc", box).onchange = (e) => apply((o) => { if (o === d) d.color = e.target.value; else if (o.type === "text" || o.type === "highlight") o.color = e.target.value; else o.stroke = e.target.value; });
    if ($("#font", box)) $("#font", box).onchange = (e) => apply((o) => (o.font = e.target.value));
    if ($("#fsize", box)) $("#fsize", box).onchange = (e) => apply((o) => (o.size = Math.max(4, +e.target.value || 12)));
    if ($("#fb", box)) $("#fb", box).onclick = () => { apply((o) => (o.bold = !o.bold)); App.renderSide(); };
    if ($("#fi", box)) $("#fi", box).onclick = () => { apply((o) => (o.italic = !o.italic)); App.renderSide(); };
    if ($("#lw", box)) $("#lw", box).oninput = (e) => { $("#wv", box).textContent = e.target.value; apply((o) => (o.width = +e.target.value)); };
    if ($("#fillc", box)) $("#fillc", box).onclick = () => { apply((o) => (o.fill = o.fill ? null : (o.stroke || d.color))); App.renderSide(); };
    const turnBy = (deg) => { const b = this.ed.boxOf(it); Items.snap(); Items.rotate(it, deg, { x: b.x + b.w / 2, y: b.y + b.h / 2 }); this.ed.paint(); App.renderSide(); };
    if ($("#rleft", box)) $("#rleft", box).onclick = () => turnBy(-90);
    if ($("#rright", box)) $("#rright", box).onclick = () => turnBy(90);
    if ($("#r0", box)) $("#r0", box).onclick = () => turnBy(-(it.rot || 0));
    if ($("#rdeg", box)) $("#rdeg", box).onchange = (e) => turnBy((+e.target.value || 0) - (it.rot || 0));
    if ($("#iop", box)) $("#iop", box).oninput = (e) => apply((o) => (o.opacity = e.target.value / 100));
    if ($("#rm", box)) $("#rm", box).onclick = () => { Items.remove(it.id); this.ed.paint(); App.renderSide(); };
    if ($("#dup", box)) $("#dup", box).onclick = () => { Items.snap();
      for (let p = 0; p < App.files[0].pages; p++) if (p !== it.page) Items.list.push(Object.assign(JSON.parse(JSON.stringify(it)), { id: "i" + Math.random().toString(36).slice(2, 9), page: p }));
      App.renderSide(); App.toast(t("duplicated")); };
  },
  validate() { return Items.list.length ? "" : t("err_nothing_to_apply"); },
  params() { return { items: Items.list.map(({ id, ...x }) => x) }; },
  destroy() { if (this.v) this.v.destroy(); this.v = null; },
};

// ───────────── Sign ─────────────
WS.sign = Object.assign({}, WS.editor, {
  render(work) {
    if (!this.keep) Items.reset();
    this.keep = false;
    this.cert = this.cert || { on: false, path: "", password: "", reason: "", location: "", name: "" };
    const f = App.files[0];
    const tb = `<button class="tb" data-add="sig">${icon("sign")}${esc(t("sg_signature"))}</button>
      <button class="tb" data-add="initials">${icon("text")}${esc(t("sg_initials"))}</button>
      <button class="tb" data-add="name">${icon("text")}${esc(t("sg_text"))}</button>
      <button class="tb" data-add="date">${icon("info")}${esc(t("sg_date"))}</button>
      <button class="tb" data-add="stamp">${icon("image")}${esc(t("sg_stamp"))}</button>
      <span class="sep"></span><button class="tb" id="undo" title="${esc(t("undo"))}">${icon("undo")}</button>`;
    this.v = new Viewer(work, f, { toolbar: tb });
    this.ed = itemEditor(this.v, { defaults: () => this.def, changed: () => App.renderSide(), toolChanged: () => {} });
    const place = (it) => {
      const [pw, ph] = this.v.size();
      it.page = this.v.cur; it.x = it.x ?? pw * 0.55; it.y = it.y ?? ph * 0.78;
      Items.add(it); this.ed.paint(); App.renderSide();
    };
    $$("[data-add]", work).forEach((b) => (b.onclick = async () => {
      const k = b.dataset.add;
      if (k === "sig" || k === "initials") {
        const src = await SigPad.open(k);
        if (src) { const im = new Image(); im.src = src; await im.decode();
          const w = k === "initials" ? 70 : 170, h = w * im.height / im.width; place({ type: "image", src, w, h }); }
      } else if (k === "stamp") {
        const p = await App.api.pick_files("image", false);
        if (p && p[0]) { const src = await App.api.image_data(p[0], 1200); const im = new Image(); im.src = src; await im.decode();
          const w = 120; place({ type: "image", src, w, h: w * im.height / im.width }); }
      } else {
        const text = k === "date" ? new Date().toLocaleDateString(I18N.lang === "en" ? "en-GB" : I18N.lang === "zh" ? "zh-CN" : "ru-RU") : t("sg_text_ph");
        place({ type: "text", text, size: 13, color: "#111111", font: "Arial", w: 0, h: 16 });
      }
    }));
    $("#undo", work).onclick = () => { if (Items.back()) { this.ed.paint(); App.renderSide(); } };
  },
  side(box) {
    if (Items.sel) WS.editor.side.call(this, box);
    else box.innerHTML = `<div class="opt"><div class="note">${esc(t("sg_hint"))}</div></div>
      <div class="opt"><div class="note">${esc(t("et_count", { n: Items.list.length }))}</div></div>`;
    const c = this.cert;
    box.insertAdjacentHTML("beforeend", `<h4 style="margin-top:22px">${esc(t("sg_digital"))}</h4>
      <div class="opt"><label class="check ${c.on ? "on" : ""}" id="c-on"><span class="box">${icon("check")}</span><span>${esc(t("sg_use_cert"))}<small>${esc(t("sg_use_cert_sub"))}</small></span></label></div>
      ${c.on ? `<div class="opt"><button class="btn" id="c-file" style="width:100%">${icon("cert")}${esc(c.path ? c.path.split(/[\\/]/).pop() : t("sg_choose_cert"))}</button></div>
      <div class="opt"><label>${esc(t("sg_cert_pw"))}</label><input class="field" type="password" id="c-pw" value="${esc(c.password)}"></div>
      <div class="opt"><label>${esc(t("sg_reason"))}</label><input class="field" id="c-reason" value="${esc(c.reason)}"></div>
      <div class="opt"><label>${esc(t("sg_location"))}</label><input class="field" id="c-loc" value="${esc(c.location)}"></div>
      <div class="opt"><div class="note">${esc(t("sg_cert_note"))}</div></div>` : ""}`);
    $("#c-on", box).onclick = () => { c.on = !c.on; App.renderSide(); };
    if (c.on) {
      $("#c-file", box).onclick = async () => { const p = await App.api.pick_files("cert", false); if (p && p[0]) { c.path = p[0]; App.renderSide(); } };
      $("#c-pw", box).oninput = (e) => (c.password = e.target.value);
      $("#c-reason", box).oninput = (e) => (c.reason = e.target.value);
      $("#c-loc", box).oninput = (e) => (c.location = e.target.value);
    }
  },
  validate() {
    if (this.cert.on && !this.cert.path) return t("sg_need_cert");
    return Items.list.length || this.cert.on ? "" : t("sg_need_sig");
  },
  params() {
    const p = { items: Items.list.map(({ id, ...x }) => x) };
    if (this.cert.on) Object.assign(p, { cert: this.cert.path, cert_password: this.cert.password, reason: this.cert.reason, location: this.cert.location });
    return p;
  },
});

// signature creator: draw / type / upload, with a small library of saved signatures
const SigPad = {
  open(kind) {
    return new Promise(async (resolve) => {
      const saved = await App.api.list_signatures();
      const m = App.modal(`<h3>${esc(t(kind === "initials" ? "sg_initials" : "sg_signature"))}</h3><p class="msub">${esc(t("sg_create_sub"))}</p>
        ${saved.length ? `<div class="opt"><label>${esc(t("sg_saved"))}</label><div class="saved-sigs">${saved.map((s) => `<div class="ss" data-id="${s.id}"><img src="${s.url}"><button class="mini x" data-del="${s.id}">${icon("x")}</button></div>`).join("")}</div></div>` : ""}
        <div class="sig-tabs seg"><button data-tab="draw" class="on">${esc(t("sg_draw"))}</button><button data-tab="type">${esc(t("sg_type"))}</button><button data-tab="upload">${esc(t("sg_upload"))}</button></div>
        <div id="sg-body"></div>
        <div class="sig-colors">${["#111111", "#1F3FBF", "#C0161E"].map((c, i) => `<button data-col="${c}" class="${i === 0 ? "on" : ""}" style="background:${c}"></button>`).join("")}
          <span style="flex:1"></span><label class="check on" id="sg-save"><span class="box">${icon("check")}</span><span>${esc(t("sg_remember"))}</span></label></div>
        <div class="mfoot"><button class="btn ghost" id="sg-cancel">${esc(t("cancel"))}</button><button class="btn primary" id="sg-ok">${esc(t("sg_place"))}</button></div>`);
      m.style.width = "min(620px, 94vw)";
      let tab = "draw", col = "#111111", upload = null, remember = true;
      const body = $("#sg-body", m);
      const fonts = ["Segoe Script", "Ink Free", "Lucida Handwriting", "Gabriola"];
      let font = fonts[0];
      const strokes = [];
      const drawTab = () => {
        body.innerHTML = `<canvas class="sig-pad" width="1140" height="380"></canvas><div class="row" style="margin-top:8px"><span class="sub" style="color:var(--fg3);font-size:12px">${esc(t("sg_draw_hint"))}</span><button class="btn ghost" id="sg-clear" style="flex:none">${esc(t("clear"))}</button></div>`;
        const cv = $("canvas", body), ctx = cv.getContext("2d");
        const redraw = () => { ctx.clearRect(0, 0, cv.width, cv.height); ctx.strokeStyle = col; ctx.lineCap = "round"; ctx.lineJoin = "round";
          for (const s of strokes) { ctx.lineWidth = 6; ctx.beginPath(); s.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]))); ctx.stroke(); } };
        const pos = (e) => { const r = cv.getBoundingClientRect(); return [(e.clientX - r.left) * cv.width / r.width, (e.clientY - r.top) * cv.height / r.height]; };
        cv.onpointerdown = (e) => { cv.setPointerCapture(e.pointerId); strokes.push([pos(e)]); cv.onpointermove = (mm) => { strokes[strokes.length - 1].push(pos(mm)); redraw(); }; };
        cv.onpointerup = () => (cv.onpointermove = null);
        $("#sg-clear", body).onclick = () => { strokes.length = 0; redraw(); };
        redraw(); this.redraw = redraw;
      };
      const typeTab = () => {
        body.innerHTML = `<input class="field sig-type" id="sg-name" placeholder="${esc(t("sg_name_ph"))}" style="font-family:'${font}';color:${col}">
          <div class="sig-fonts">${fonts.map((f) => `<button data-font="${f}" class="${f === font ? "on" : ""}" style="font-family:'${f}';color:${col}">${esc(t("sg_sample"))}</button>`).join("")}</div>`;
        const inp = $("#sg-name", body);
        inp.oninput = () => $$("[data-font]", body).forEach((b) => (b.textContent = inp.value || t("sg_sample")));
        $$("[data-font]", body).forEach((b) => (b.onclick = () => { font = b.dataset.font; $$("[data-font]", body).forEach((x) => x.classList.toggle("on", x === b)); inp.style.fontFamily = `'${font}'`; }));
        setTimeout(() => inp.focus(), 30);
      };
      const uploadTab = () => {
        body.innerHTML = `<div class="drop" style="min-height:190px">${upload ? `<img src="${upload}" style="max-height:150px;background:#fff">` : icon("upload")}
          <button class="btn">${esc(t("choose_image"))}</button><label class="check on" id="sg-bg"><span class="box">${icon("check")}</span><span>${esc(t("sg_remove_bg"))}</span></label></div>`;
        $(".drop .btn", body).onclick = async () => { const p = await App.api.pick_files("image", false); if (p && p[0]) { upload = await App.api.image_data(p[0], 1000); uploadTab(); } };
        $("#sg-bg", body).onclick = (e) => e.currentTarget.classList.toggle("on");
      };
      const tabs = { draw: drawTab, type: typeTab, upload: uploadTab };
      $$("[data-tab]", m).forEach((b) => (b.onclick = () => { tab = b.dataset.tab; $$("[data-tab]", m).forEach((x) => x.classList.toggle("on", x === b)); tabs[tab](); }));
      $$("[data-col]", m).forEach((b) => (b.onclick = () => { col = b.dataset.col; $$("[data-col]", m).forEach((x) => x.classList.toggle("on", x === b));
        if (tab === "draw" && this.redraw) this.redraw(); if (tab === "type") typeTab(); }));
      $("#sg-save", m).onclick = (e) => { remember = !remember; e.currentTarget.classList.toggle("on", remember); };
      $$("[data-del]", m).forEach((b) => (b.onclick = async (e) => { e.stopPropagation(); await App.api.delete_signature(b.dataset.del); b.parentElement.remove(); }));
      $$(".ss", m).forEach((b) => (b.onclick = () => { App.closeModal(); resolve($("img", b).src); }));
      $("#sg-cancel", m).onclick = () => { App.closeModal(); resolve(null); };
      $("#sg-ok", m).onclick = async () => {
        let url = null;
        if (tab === "draw") url = strokes.length ? trimCanvas($("canvas", body)) : null;
        if (tab === "type") {
          const name = ($("#sg-name", body).value || "").trim();
          if (name) { const cv = document.createElement("canvas"); cv.width = 1400; cv.height = 360; const ctx = cv.getContext("2d");
            ctx.font = `110px '${font}'`; ctx.fillStyle = col; ctx.textBaseline = "middle"; ctx.fillText(name, 40, 180); url = trimCanvas(cv); }
        }
        if (tab === "upload" && upload) url = $("#sg-bg", body).classList.contains("on") ? await removeWhite(upload) : upload;
        if (!url) return App.toast(t("sg_empty"), true);
        if (remember && tab !== "upload") await App.api.save_signature(url);
        App.closeModal(); resolve(url);
      };
      drawTab();
    });
  },
};

function trimCanvas(cv) {
  const ctx = cv.getContext("2d"), { width: w, height: h } = cv, d = ctx.getImageData(0, 0, w, h).data;
  let x0 = w, y0 = h, x1 = 0, y1 = 0;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (d[(y * w + x) * 4 + 3] > 10) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  if (x1 <= x0 || y1 <= y0) return null;
  const pad = 8, out = document.createElement("canvas");
  out.width = x1 - x0 + pad * 2; out.height = y1 - y0 + pad * 2;
  out.getContext("2d").drawImage(cv, x0 - pad, y0 - pad, out.width, out.height, 0, 0, out.width, out.height);
  return out.toDataURL("image/png");
}

async function removeWhite(url) {
  const im = new Image(); im.src = url; await im.decode();
  const cv = document.createElement("canvas"); cv.width = im.width; cv.height = im.height;
  const ctx = cv.getContext("2d"); ctx.drawImage(im, 0, 0);
  const data = ctx.getImageData(0, 0, cv.width, cv.height);
  for (let i = 0; i < data.data.length; i += 4) {
    const v = (data.data[i] + data.data[i + 1] + data.data[i + 2]) / 3;
    if (v > 215) data.data[i + 3] = 0; else if (v > 170) data.data[i + 3] = Math.round((215 - v) / 45 * 255);
  }
  ctx.putImageData(data, 0, 0);
  return trimCanvas(cv) || url;
}

// ───────────── Crop ─────────────
WS.crop = {
  full: true,
  render(work) {
    const f = App.files[0];
    this.box = this.box || { x: 0.06, y: 0.06, w: 0.88, h: 0.88 };
    this.scope = this.scope || "all";
    this.v = new Viewer(work, f, { toolbar: `<span class="tb" style="pointer-events:none">${icon("crop")}${esc(t("crop_hint"))}</span>` });
    this.v.cfg.onLayout = this.v.cfg.onPage = () => this.paint();
    this.paint();
  },
  paint() {
    const v = this.v; if (!v) return;
    const [pw, ph] = v.size(), s = v.scale, b = this.box;
    const L = b.x * pw * s, T = b.y * ph * s, W = b.w * pw * s, H = b.h * ph * s, PW = pw * s, PH = ph * s;
    v.layer.innerHTML = `<div class="crop-shade" style="left:0;top:0;width:${PW}px;height:${T}px"></div>
      <div class="crop-shade" style="left:0;top:${T + H}px;width:${PW}px;height:${PH - T - H}px"></div>
      <div class="crop-shade" style="left:0;top:${T}px;width:${L}px;height:${H}px"></div>
      <div class="crop-shade" style="left:${L + W}px;top:${T}px;width:${PW - L - W}px;height:${H}px"></div>
      <div class="vitem selected" id="cropbox" style="left:${L}px;top:${T}px;width:${W}px;height:${H}px;cursor:move;border-width:2px">
        <span class="h nw"></span><span class="h ne"></span><span class="h sw"></span><span class="h se"></span></div>`;
    const cb = $("#cropbox", v.layer);
    cb.onpointerdown = (e) => {
      const handle = e.target.classList.contains("h") ? [...e.target.classList].find((c) => c.length === 2) : null;
      const p0 = v.pt(e), b0 = { ...this.box };
      cb.setPointerCapture(e.pointerId);
      cb.onpointermove = (m) => {
        const q = v.pt(m), dx = (q.x - p0.x) / pw, dy = (q.y - p0.y) / ph, mn = 0.03;
        let { x, y, w, h } = b0;
        if (!handle) { x = Math.max(0, Math.min(1 - w, x + dx)); y = Math.max(0, Math.min(1 - h, y + dy)); }
        else {
          if (handle.includes("e")) w = Math.max(mn, Math.min(1 - x, b0.w + dx));
          if (handle.includes("s")) h = Math.max(mn, Math.min(1 - y, b0.h + dy));
          if (handle.includes("w")) { x = Math.max(0, Math.min(b0.x + b0.w - mn, b0.x + dx)); w = b0.x + b0.w - x; }
          if (handle.includes("n")) { y = Math.max(0, Math.min(b0.y + b0.h - mn, b0.y + dy)); h = b0.y + b0.h - y; }
        }
        this.box = { x, y, w, h }; this.paint(); this.sizeNote();
      };
      cb.onpointerup = () => (cb.onpointermove = null);
    };
  },
  sizeNote() {
    const n = $("#crop-size"); if (!n || !this.v) return;
    const [pw, ph] = this.v.size(); const mm = (p) => Math.round(p / 72 * 25.4);
    n.textContent = t("crop_size", { w: mm(this.box.w * pw), h: mm(this.box.h * ph) });
  },
  side(box) {
    box.innerHTML = `<div class="opt"><label>${esc(t("crop_apply"))}</label><div class="seg">
      <button data-s="all" class="${this.scope === "all" ? "on" : ""}">${esc(t("crop_all"))}</button>
      <button data-s="cur" class="${this.scope === "cur" ? "on" : ""}">${esc(t("crop_current"))}</button></div></div>
      <div class="opt"><div class="note" id="crop-size"></div></div>
      <div class="opt"><button class="btn ghost" id="crop-reset" style="width:100%">${icon("undo")}${esc(t("reset"))}</button></div>`;
    $$("[data-s]", box).forEach((b) => (b.onclick = () => { this.scope = b.dataset.s; App.renderSide(); }));
    $("#crop-reset", box).onclick = () => { this.box = { x: 0, y: 0, w: 1, h: 1 }; this.paint(); this.sizeNote(); };
    this.sizeNote();
  },
  params() { return { box: this.box, pages: this.scope === "cur" ? [this.v.cur] : "all" }; },
  destroy() { if (this.v) this.v.destroy(); this.v = null; this.box = null; this.scope = null; },
};

// ───────────── Redact ─────────────
WS.redact = {
  full: true,
  render(work) {
    const f = App.files[0];
    this.areas = this.areas || []; this.terms = this.terms || []; this.hits = this.hits || {};
    this.v = new Viewer(work, f, { toolbar: `<span class="tb" style="pointer-events:none">${icon("rect")}${esc(t("redact_hint"))}</span>
      <span class="sep"></span><button class="tb" id="rd-undo">${icon("undo")}${esc(t("undo"))}</button>` });
    this.v.cfg.onLayout = this.v.cfg.onPage = () => this.paint();
    const v = this.v;
    v.layer.classList.add("drawing");
    v.layer.onpointerdown = (e) => {
      const x = e.target.closest("[data-a]");
      if (x) { this.areas.splice(+x.dataset.a, 1); this.paint(); App.renderSide(); return; }
      const p = v.pt(e), a = { page: v.cur, x: p.x, y: p.y, w: 0, h: 0 };
      this.areas.push(a);
      v.layer.setPointerCapture(e.pointerId);
      v.layer.onpointermove = (m) => { const q = v.pt(m); a.x = Math.min(p.x, q.x); a.y = Math.min(p.y, q.y); a.w = Math.abs(q.x - p.x); a.h = Math.abs(q.y - p.y); this.paint(); };
      v.layer.onpointerup = () => { v.layer.onpointermove = null; if (a.w < 3 || a.h < 3) this.areas.pop(); this.paint(); App.renderSide(); };
    };
    $("#rd-undo", work).onclick = () => { this.areas.pop(); this.paint(); App.renderSide(); };
    this.paint();
  },
  paint() {
    const v = this.v; if (!v) return;
    const s = v.scale;
    v.layer.innerHTML = this.areas.map((a, i) => a.page === v.cur ? `<div class="redact-box" data-a="${i}" title="${esc(t("click_remove"))}" style="left:${a.x * s}px;top:${a.y * s}px;width:${a.w * s}px;height:${a.h * s}px"></div>` : "").join("") +
      (this.hits[v.cur] || []).map(([x, y, w, h]) => `<div class="redact-box hit" style="left:${x * s}px;top:${y * s}px;width:${w * s}px;height:${h * s}px;pointer-events:none"></div>`).join("");
  },
  async search() {
    if (!this.terms.length) { this.hits = {}; this.paint(); App.renderSide(); return; }
    const f = App.files[0];
    this.hits = await App.api.find_text(f.path, this.terms, f.password || null, !!this.matchCase);
    if (this.hits.error) this.hits = {};
    this.paint(); App.renderSide();
  },
  side(box) {
    const nHits = Object.values(this.hits || {}).reduce((a, b) => a + b.length, 0);
    box.innerHTML = `<div class="opt"><label>${esc(t("redact_search"))}</label><div class="row"><input class="field" id="rd-term" placeholder="${esc(t("redact_search_ph"))}">
      <button class="btn" id="rd-add" style="flex:none">${icon("plus")}</button></div>
      <div class="terms">${this.terms.map((x, i) => `<span class="term">${esc(x)}<button data-t="${i}">${icon("x")}</button></span>`).join("")}</div>
      ${this.terms.length ? `<div class="sub">${esc(t("redact_found", { n: nHits }))}</div>` : ""}</div>
      <div class="opt"><label class="check ${this.matchCase ? "on" : ""}" id="rd-case"><span class="box">${icon("check")}</span><span>${esc(t("match_case"))}</span></label></div>
      <div class="opt"><div class="note">${esc(t("redact_areas", { n: this.areas.length }))}</div></div>
      <div class="opt"><div class="note warn">${esc(t("redact_note"))}</div></div>`;
    const add = () => { const v = $("#rd-term", box).value.trim(); if (v && !this.terms.includes(v)) { this.terms.push(v); this.search(); } };
    $("#rd-add", box).onclick = add;
    $("#rd-term", box).onkeydown = (e) => { if (e.key === "Enter") add(); };
    $$("[data-t]", box).forEach((b) => (b.onclick = () => { this.terms.splice(+b.dataset.t, 1); this.search(); }));
    $("#rd-case", box).onclick = () => { this.matchCase = !this.matchCase; this.search(); };
  },
  validate() { return this.areas.length || this.terms.length ? "" : t("err_redact_nothing"); },
  params() { return { areas: this.areas, terms: this.terms, match_case: !!this.matchCase }; },
  destroy() { if (this.v) this.v.destroy(); this.v = null; this.areas = null; this.terms = null; this.hits = null; },
};
