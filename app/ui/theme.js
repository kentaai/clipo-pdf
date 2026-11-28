// Theme: every color of the UI is derived from one chosen color (same rules as the Clipo clipboard app):
// muted backgrounds, an accent with constant lightness, near-neutral text.
const Theme = (() => {
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
  function hsv2rgb(h, s, v) {
    h = ((h % 360) + 360) % 360; s = clamp(s, 0, 1); v = clamp(v, 0, 1);
    const c = v * s, x = c * (1 - Math.abs((h / 60) % 2 - 1)), m = v - c;
    let r = 0, g = 0, b = 0;
    if (h < 60) [r, g] = [c, x]; else if (h < 120) [r, g] = [x, c]; else if (h < 180) [g, b] = [c, x];
    else if (h < 240) [g, b] = [x, c]; else if (h < 300) [r, b] = [x, c]; else [r, b] = [c, x];
    return [Math.round((r + m) * 255), Math.round((g + m) * 255), Math.round((b + m) * 255)];
  }
  function hsl(h, s, l) {
    l = clamp(l, 0, 1); s = clamp(s, 0, 1);
    const v = l + s * Math.min(l, 1 - l), sv = v === 0 ? 0 : 2 * (1 - l / v);
    return hsv2rgb(h, sv, v);
  }
  const hex = (rgb) => "#" + rgb.map((x) => x.toString(16).padStart(2, "0")).join("");
  const rgba = (rgb, a) => `rgba(${rgb[0]},${rgb[1]},${rgb[2]},${a})`;
  function rgb2hsv([r, g, b]) {
    r /= 255; g /= 255; b /= 255;
    const max = Math.max(r, g, b), min = Math.min(r, g, b), d = max - min;
    let h = 0;
    if (d) h = max === r ? 60 * (((g - b) / d) % 6) : max === g ? 60 * ((b - r) / d + 2) : 60 * ((r - g) / d + 4);
    if (h < 0) h += 360;
    return [h, max ? d / max : 0, max];
  }
  function lum([r, g, b]) {
    const f = (x) => { x /= 255; return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  }
  // category colors used for tool icons
  const CAT_HUES = { organize: 252, optimize: 150, to_pdf: 36, from_pdf: 208, edit: 330, security: 178 };
  let catColors = {};

  function apply(h, s, v, light) {
    const root = document.documentElement.style;
    let bgL, bgS;
    if (!light) { bgL = 0.07 + 0.05 * v; bgS = Math.min(0.36, s * 0.42); }
    else { bgL = 0.955 + 0.02 * v; bgS = Math.min(0.45, s * 0.5); }
    const d = light ? -1 : 1;
    const set = (k, val) => root.setProperty(k, val);
    set("--bg", hex(hsl(h, bgS, bgL)));
    set("--bg2", hex(hsl(h, bgS * 0.95, light ? Math.min(0.99, bgL + 0.025) : bgL + 0.018)));
    set("--card", hex(hsl(h, bgS * 0.9, light ? 0.998 : bgL + 0.05)));
    set("--card2", hex(hsl(h, bgS * 0.85, light ? bgL - 0.045 : bgL + 0.088)));
    set("--line", light ? "rgba(0,0,0,.09)" : "rgba(255,255,255,.075)");
    set("--fg1", hex(light ? hsl(h, Math.min(0.3, s * 0.4), 0.14) : hsl(h, Math.min(0.25, s * 0.3), 0.93)));
    set("--fg2", hex(light ? hsl(h, Math.min(0.14, s * 0.2), 0.38) : hsl(h, Math.min(0.15, s * 0.2), 0.68)));
    set("--fg3", hex(light ? hsl(h, Math.min(0.12, s * 0.16), 0.55) : hsl(h, Math.min(0.12, s * 0.15), 0.5)));
    const aS = s < 0.04 ? 0 : Math.min(0.95, 0.4 + 0.55 * s);
    const aL = (light ? 0.5 : 0.67) - (1 - v) * 0.12;
    const acc = hsl(h, aS, aL);
    set("--accent", hex(acc));
    set("--accent-soft", hex(hsl(h, aS, light ? aL - 0.08 : Math.min(0.86, aL + 0.12))));
    set("--accent-bg", rgba(acc, light ? 0.13 : 0.17));
    set("--on-accent", 1.05 / (lum(acc) + 0.05) >= 2.6 ? "#ffffff" : "#16161c");
    set("--logo1", hex(hsl(h, aS, light ? 0.55 : 0.64)));
    set("--logo2", hex(hsl((h + 38) % 360, aS, light ? 0.55 : 0.62)));
    set("--danger", light ? "#d32f45" : "#ff6b7a");
    set("--ok", light ? "#1e9e62" : "#3dd68c");
    set("--warn", light ? "#c26a00" : "#ffb547");
    set("--shadow", light ? "rgba(30,30,60,.16)" : "rgba(0,0,0,.45)");
    catColors = {};
    for (const [k, hue] of Object.entries(CAT_HUES)) catColors[k] = hex(hsl(hue, light ? 0.62 : 0.7, light ? 0.47 : 0.68));
    document.documentElement.dataset.theme = light ? "light" : "dark";
    void d;
  }
  return { apply, hsv2rgb, rgb2hsv, hex, cat: (k) => catColors[k] || "var(--accent)" };
})();
