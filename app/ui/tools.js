// Tool catalogue and the generic options panel.
const CATS = [{ id: "organize" }, { id: "optimize" }, { id: "to_pdf" }, { id: "from_pdf" }, { id: "edit" }, { id: "security" }];
const FONTS = ["Arial", "Times New Roman", "Courier New", "Verdana", "Georgia"];
const LANGS = [["eng", "English"], ["rus", "Русский"], ["kaz", "Қазақша"], ["chi_sim", "中文"]];
const defaultLangs = () => (I18N.lang === "zh" ? ["chi_sim", "eng"] : I18N.lang === "ru" ? ["rus", "eng"] : ["eng"]);

const TOOLS = [
  // organize
  { id: "merge", cat: "organize", accept: "pdf", multi: true, min: 2, reorder: true, keys: ["combine", "join"] },
  { id: "split", cat: "organize", accept: "pdf", work: "split", opts: [
    { key: "mode", type: "cards", label: "o_split_mode", def: "ranges", options: ["ranges", "every", "size"] },
    { key: "ranges", type: "text", label: "o_ranges", def: "", placeholder: "1-3, 5, 8-", show: (o) => o.mode === "ranges", required: true, sub: "o_ranges_sub" },
    { key: "merge_ranges", type: "check", label: "o_merge_ranges", def: false, show: (o) => o.mode === "ranges" },
    { key: "every", type: "number", label: "o_every", def: 1, min: 1, show: (o) => o.mode === "every" },
    { key: "max_mb", type: "number", label: "o_max_mb", def: 5, min: 0.1, step: 0.5, show: (o) => o.mode === "size" },
  ] },
  { id: "remove", cat: "organize", accept: "pdf", work: "select", selectMode: "remove" },
  { id: "extract", cat: "organize", accept: "pdf", work: "select", selectMode: "extract", opts: [
    { key: "separate", type: "check", label: "o_separate", def: false, sub: "o_separate_sub" }] },
  { id: "organize", cat: "organize", accept: "pdf", multi: true, work: "organize", keys: ["reorder", "sort", "pages"] },
  { id: "rotate", cat: "organize", accept: "pdf", multi: true, rotateCards: true },
  // optimize
  { id: "compress", cat: "optimize", accept: "pdf", opts: [
    { key: "level", type: "cards", label: "o_level", def: "recommended", options: ["extreme", "recommended", "low"] }] },
  { id: "repair", cat: "optimize", accept: "pdf" },
  { id: "ocr", cat: "optimize", accept: "pdf", keys: ["scan", "text", "recognize"], opts: [
    { key: "langs", type: "langs", label: "o_langs", def: defaultLangs },
    { key: "skip_text", type: "check", label: "o_skip_text", def: true, sub: "o_skip_text_sub" }] },
  // to PDF
  { id: "jpg_to_pdf", cat: "to_pdf", accept: "image", multi: true, reorder: true, keys: ["png", "image", "photo"], opts: [
    { key: "page_size", type: "seg", label: "o_page_size", def: "a4", options: ["fit", "a4", "letter"] },
    { key: "orientation", type: "seg", label: "o_orientation", def: "auto", options: ["auto", "portrait", "landscape"], show: (o) => o.page_size !== "fit" },
    { key: "margin", type: "seg", label: "o_margin", def: "none", options: ["none", "small", "big"] },
    { key: "separate", type: "check", label: "o_one_per_image", def: false }] },
  { id: "word_to_pdf", cat: "to_pdf", accept: "word", multi: true, needs: "word", keys: ["docx", "doc"] },
  { id: "ppt_to_pdf", cat: "to_pdf", accept: "ppt", multi: true, needs: "ppt", keys: ["pptx", "powerpoint"] },
  { id: "excel_to_pdf", cat: "to_pdf", accept: "excel", multi: true, needs: "excel", keys: ["xlsx", "xls"] },
  { id: "html_to_pdf", cat: "to_pdf", accept: "html", work: "html", keys: ["web", "url", "site"], opts: [
    { key: "header_footer", type: "check", label: "o_header_footer", def: false }] },
  { id: "scan_to_pdf", cat: "to_pdf", accept: "image", multi: true, work: "scan", keys: ["scanner", "camera"], opts: [
    { key: "enhance", type: "seg", label: "o_enhance", def: "auto", options: ["auto", "bw", "none"] },
    { key: "page_size", type: "seg", label: "o_page_size", def: "a4", options: ["fit", "a4", "letter"] },
    { key: "ocr", type: "check", label: "o_scan_ocr", def: true },
    { key: "langs", type: "langs", label: "o_langs", def: defaultLangs, show: (o) => o.ocr }] },
  // from PDF
  { id: "pdf_to_jpg", cat: "from_pdf", accept: "pdf", keys: ["png", "image"], opts: [
    { key: "mode", type: "cards", label: "o_jpg_mode", def: "pages", options: ["pages", "extract"] },
    { key: "dpi", type: "seg", label: "o_quality", def: 150, options: [72, 150, 300], show: (o) => o.mode !== "extract", fmt: (v) => v + " DPI" },
    { key: "format", type: "seg", label: "o_format", def: "jpg", options: ["jpg", "png"], fmt: (v) => v.toUpperCase() }] },
  { id: "pdf_to_word", cat: "from_pdf", accept: "pdf", keys: ["docx", "doc"], opts: [
    { key: "ocr", type: "check", label: "o_word_ocr", def: false, sub: "o_word_ocr_sub" },
    { key: "langs", type: "langs", label: "o_langs", def: defaultLangs, show: (o) => o.ocr },
    { key: "_n", type: "note", label: "n_word" }] },
  { id: "pdf_to_ppt", cat: "from_pdf", accept: "pdf", keys: ["pptx", "powerpoint", "slides"], opts: [
    { key: "mode", type: "cards", label: "o_ppt_mode", def: "editable", options: ["editable", "images"] }] },
  { id: "pdf_to_excel", cat: "from_pdf", accept: "pdf", keys: ["xlsx", "table"], opts: [{ key: "_n", type: "note", label: "n_excel" }] },
  { id: "pdf_to_pdfa", cat: "from_pdf", accept: "pdf", keys: ["archive", "pdf/a"], opts: [{ key: "_n", type: "note", label: "n_pdfa" }] },
  // edit
  { id: "edit", cat: "edit", accept: "pdf", work: "editor", keys: ["text", "draw", "annotate"] },
  { id: "page_numbers", cat: "edit", accept: "pdf", preview: true, keys: ["number", "pagination"], opts: [
    { key: "position", type: "pos6", label: "o_position", def: "bc" },
    { key: "margin", type: "seg", label: "o_margin", def: "recommended", options: ["small", "recommended", "big"] },
    { key: "template", type: "select", label: "o_number_text", def: "{n}", options: ["{n}", "num_page_n", "num_n_of_total", "num_page_n_of_total"], free: true },
    { key: "first", type: "number", label: "o_first_number", def: 1, min: 0 },
    { key: "pages", type: "text", label: "o_pages", def: "", placeholder: "1-", sub: "o_pages_sub" },
    { key: "facing", type: "check", label: "o_facing", def: false },
    { key: "font", type: "select", label: "o_font", def: "Arial", options: FONTS, raw: true },
    { key: "size", type: "number", label: "o_size", def: 11, min: 5, max: 72, half: true },
    { key: "color", type: "color", label: "o_color", def: "#333333", half: true },
    { key: "bold", type: "check", label: "o_bold", def: false }] },
  { id: "watermark", cat: "edit", accept: "pdf", preview: true, keys: ["stamp"], opts: [
    { key: "kind", type: "seg", label: "o_wm_kind", def: "text", options: ["text", "image"] },
    { key: "text", type: "textarea", label: "o_wm_text", def: "", show: (o) => o.kind === "text", required: true },
    { key: "image", type: "image", label: "o_wm_image", show: (o) => o.kind === "image", required: true },
    { key: "font", type: "select", label: "o_font", def: "Arial", options: FONTS, raw: true, show: (o) => o.kind === "text" },
    { key: "size", type: "number", label: "o_size", def: 48, min: 6, max: 300, show: (o) => o.kind === "text", half: true },
    { key: "color", type: "color", label: "o_color", def: "#E5484D", show: (o) => o.kind === "text", half: true },
    { key: "bold", type: "check", label: "o_bold", def: true, show: (o) => o.kind === "text" },
    { key: "scale", type: "range", label: "o_scale", def: 40, min: 5, max: 100, unit: "%", show: (o) => o.kind === "image" },
    { key: "mosaic", type: "check", label: "o_mosaic", def: false },
    { key: "position", type: "pos9", label: "o_position", def: "mc", show: (o) => !o.mosaic },
    { key: "rotation", type: "seg", label: "o_rotation", def: 45, options: [0, 45, 90, 315], fmt: (v) => v + "°" },
    { key: "opacity", type: "range", label: "o_opacity", def: 35, min: 5, max: 100, unit: "%" },
    { key: "layer", type: "seg", label: "o_layer", def: "over", options: ["over", "under"] },
    { key: "pages", type: "text", label: "o_pages", def: "", placeholder: "1-", sub: "o_pages_sub" }],
    prepare: (p) => { p.opacity = (p.opacity || 35) / 100; } },
  { id: "crop", cat: "edit", accept: "pdf", work: "crop" },
  { id: "compare", cat: "edit", accept: "pdf", work: "compare", keys: ["diff", "difference"] },
  // security
  { id: "sign", cat: "security", accept: "pdf", work: "sign", keys: ["signature", "esign", "certificate"] },
  { id: "protect", cat: "security", accept: "pdf", keys: ["password", "encrypt"], opts: [
    { key: "password", type: "password", label: "o_password", def: "", required: true },
    { key: "password2", type: "password", label: "o_password2", def: "" },
    { key: "allow_print", type: "check", label: "o_allow_print", def: true },
    { key: "allow_copy", type: "check", label: "o_allow_copy", def: true },
    { key: "allow_edit", type: "check", label: "o_allow_edit", def: false }],
    validate: (o) => (o.password !== o.password2 ? t("pw_mismatch") : "") },
  { id: "unlock", cat: "security", accept: "pdf", keys: ["password", "decrypt"], opts: [
    { key: "password", type: "password", label: "o_password_known", def: "", sub: "o_password_known_sub" }] },
  { id: "redact", cat: "security", accept: "pdf", work: "redact", keys: ["hide", "black"] },
];

const NEXT = ["compress", "merge", "split", "organize", "protect", "sign", "watermark", "page_numbers", "ocr", "edit", "pdf_to_word", "pdf_to_jpg"];

// ───────────── options panel ─────────────
const Opts = {
  render(box, tool) {
    box.innerHTML = "";
    const o = App.opts;
    let row = null;
    for (const d of tool.opts || []) {
      if (d.show && !d.show(o)) continue;
      const node = this.control(d, tool);
      if (!node) continue;
      if (d.half) {
        if (!row) { row = el(`<div class="row opt" style="align-items:flex-end"></div>`); box.appendChild(row); }
        node.style.marginBottom = "0";
        row.appendChild(node);
        if (row.children.length === 2) row = null;
      } else { row = null; box.appendChild(node); }
    }
  },

  rerender() { App.renderSide(); if (App.ws && App.ws.onOpt) App.ws.onOpt(); },

  control(d, tool) {
    const o = App.opts, v = o[d.key];
    const wrap = el(`<div class="opt"></div>`);
    const label = d.label ? `<label>${esc(t(d.label))}</label>` : "";
    const sub = d.sub ? `<div class="sub">${esc(t(d.sub))}</div>` : "";
    const val = (x) => (d.fmt ? d.fmt(x) : d.raw ? x : t("v_" + x));
    switch (d.type) {
      case "note":
        return el(`<div class="opt"><div class="note">${esc(t(d.label))}</div></div>`);
      case "seg": {
        wrap.innerHTML = label + `<div class="seg">${d.options.map((x) => `<button data-v="${esc(x)}" class="${String(v) === String(x) ? "on" : ""}">${esc(val(x))}</button>`).join("")}</div>` + sub;
        $$("button", wrap).forEach((b, i) => (b.onclick = () => { o[d.key] = d.options[i]; this.rerender(); }));
        return wrap;
      }
      case "cards": {
        wrap.innerHTML = label + `<div class="cards-choice">${d.options.map((x) => `<button class="cchoice ${v === x ? "on" : ""}">
          <span class="dot"></span><span><b>${esc(t("v_" + x))}</b><span>${esc(t("vd_" + x))}</span></span></button>`).join("")}</div>`;
        $$(".cchoice", wrap).forEach((b, i) => (b.onclick = () => { o[d.key] = d.options[i]; this.rerender(); }));
        return wrap;
      }
      case "check": {
        const c = el(`<div class="opt"><label class="check ${v ? "on" : ""}"><span class="box">${icon("check")}</span><span>${esc(t(d.label))}${d.sub ? `<small>${esc(t(d.sub))}</small>` : ""}</span></label></div>`);
        $(".check", c).onclick = () => { o[d.key] = !o[d.key]; this.rerender(); };
        return c;
      }
      case "text": case "password": case "number": {
        wrap.innerHTML = label + `<input class="field" type="${d.type}" value="${esc(v ?? "")}" placeholder="${esc(d.placeholder || "")}"
          ${d.min !== undefined ? `min="${d.min}"` : ""} ${d.max !== undefined ? `max="${d.max}"` : ""} step="${d.step || 1}">` + sub;
        const inp = $("input", wrap);
        inp.oninput = () => { o[d.key] = d.type === "number" ? (inp.value === "" ? "" : Number(inp.value)) : inp.value;
          if (App.ws && App.ws.onOpt) App.ws.onOpt(); };
        return wrap;
      }
      case "textarea": {
        wrap.innerHTML = label + `<textarea class="field">${esc(v || "")}</textarea>` + sub;
        $("textarea", wrap).oninput = (e) => { o[d.key] = e.target.value; };
        return wrap;
      }
      case "select": {
        const opts = d.options.map((x) => `<option value="${esc(x)}" ${v === x ? "selected" : ""}>${esc(d.raw ? x : (x.startsWith("{") ? t("num_n") : t(x)))}</option>`).join("");
        wrap.innerHTML = label + `<select class="field">${opts}</select>` + sub;
        $("select", wrap).onchange = (e) => { o[d.key] = e.target.value; };
        return wrap;
      }
      case "color": {
        wrap.innerHTML = label + `<div class="colorpick"><input type="color" value="${esc(v)}"></div>`;
        $("input", wrap).oninput = (e) => { o[d.key] = e.target.value; };
        return wrap;
      }
      case "range": {
        wrap.innerHTML = `<label>${esc(t(d.label))}: <b id="rv-${d.key}">${v}${d.unit || ""}</b></label><input type="range" class="range" min="${d.min}" max="${d.max}" value="${v}">`;
        $("input", wrap).oninput = (e) => { o[d.key] = Number(e.target.value); $("#rv-" + d.key, wrap).textContent = e.target.value + (d.unit || ""); };
        return wrap;
      }
      case "pos9": case "pos6": {
        const cells = d.type === "pos9" ? ["tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br"] : ["tl", "tc", "tr", "bl", "bc", "br"];
        wrap.innerHTML = label + `<div class="pos-grid">${cells.map((c) => `<button class="${v === c ? "on" : ""}" data-p="${c}" title="${esc(t("pos_" + c))}"></button>`).join("")}</div>`;
        $$("button", wrap).forEach((b) => (b.onclick = () => { o[d.key] = b.dataset.p; this.rerender(); }));
        return wrap;
      }
      case "langs": {
        const cur = v || [];
        wrap.innerHTML = label + `<div class="seg">${LANGS.map(([c, n]) => `<button data-l="${c}" class="${cur.includes(c) ? "on" : ""}">${n}</button>`).join("")}</div><div class="sub">${esc(t("o_langs_sub"))}</div>`;
        $$("button", wrap).forEach((b) => (b.onclick = () => {
          const s = new Set(o[d.key] || []); s.has(b.dataset.l) ? s.delete(b.dataset.l) : s.add(b.dataset.l);
          if (!s.size) s.add("eng"); o[d.key] = Array.from(s); this.rerender(); }));
        return wrap;
      }
      case "image": {
        wrap.innerHTML = label + (v ? `<div class="fcard" style="padding:8px"><div class="thumb" style="height:110px;background:repeating-conic-gradient(#ddd 0 25%,#fff 0 50%) 0/16px 16px"><img src="${v}"></div></div>` : "") +
          `<button class="btn" style="margin-top:8px;width:100%">${icon("image")}${esc(t(v ? "change_image" : "choose_image"))}</button>`;
        $("button", wrap).onclick = async () => {
          const p = await App.api.pick_files("image", false);
          if (p && p[0]) { o[d.key] = await App.api.image_data(p[0], 1600); this.rerender(); }
        };
        return wrap;
      }
    }
    return null;
  },
};

// page-number template choices are translated at run time
TOOLS.find((x) => x.id === "page_numbers").prepare = (p) => {
  const map = { num_page_n: t("tpl_page_n"), num_n_of_total: t("tpl_n_of_total"), num_page_n_of_total: t("tpl_page_n_of_total") };
  p.template = map[p.template] || p.template || "{n}";
};
