"""Checks that every translation key used in the UI and the engine exists in en / ru / zh."""
import os
import re
import subprocess
import json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(ROOT, "app", "ui")
ENGINE = os.path.join(ROOT, "app", "engine")

used = set()
for name in os.listdir(UI):
    if not name.endswith(".js") or name == "i18n.js":
        continue
    src = open(os.path.join(UI, name), encoding="utf-8").read()
    used |= set(re.findall(r'\bt\("([a-z0-9_]+)"', src))
    if name == "tools.js":
        used |= set(re.findall(r'label: "([a-z0-9_]+)"', src))
        used |= set(re.findall(r'id: "([a-z0-9_]+)", cat', src))
        used |= {"d_" + x for x in re.findall(r'id: "([a-z0-9_]+)", cat', src)}
        used |= {"run_" + x for x in re.findall(r'id: "([a-z0-9_]+)", cat', src)}
        used |= {"cat_" + x for x in re.findall(r'\{ id: "([a-z_]+)" \}', src)}
        for opts in re.findall(r'type: "(?:seg|cards)"[^}]*?options: \[([^\]]*)\]([^}]*)', src):
            if "fmt:" in opts[1]:
                continue
            for v in re.findall(r'"([a-z0-9_]+)"', opts[0]):
                used.add("v_" + v)
        for opts in re.findall(r'type: "cards"[^}]*?options: \[([^\]]*)\]', src):
            for v in re.findall(r'"([a-z0-9_]+)"', opts):
                used.add("vd_" + v)
        used |= {"pos_" + p for p in ["tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br"]}
        used |= {"kind_" + k for k in ["pdf", "image", "word", "excel", "ppt", "html", "cert"]}
        used |= {"num_page_n", "num_n_of_total", "num_page_n_of_total"}
    if name == "viewer.js":
        used |= {"et_" + x for x in ["select", "text", "image", "rect", "ellipse", "line", "arrow", "pen", "highlight", "whiteout"]}
for name in os.listdir(ENGINE):
    if name.endswith(".py"):
        src = open(os.path.join(ENGINE, name), encoding="utf-8").read()
        used |= set(re.findall(r'UserError\("([a-z0-9_]+)"', src))
        used |= set(re.findall(r'"note": "([a-z0-9_]+)"', src))
        used |= set(re.findall(r'"note": "([a-z0-9_]+)" if', src))
        used |= set(re.findall(r'else "([a-z0-9_]+)"', src)) & {"ocr_nothing", "compare_stats", "excel_no_tables", "err_office_failed"}
        used |= set(re.findall(r'progress\([^)]*?, "([a-z0-9_]+)"', src))

node = r"""
const fs=require('fs');const vm=require('vm');const ctx={};vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1],'utf8')+';this.I=I18N;',ctx);
console.log(JSON.stringify({en:Object.keys(ctx.I.d.en),ru:Object.keys(ctx.I.d.ru),zh:Object.keys(ctx.I.d.zh)}));
"""
try:
    out = subprocess.run(["node", "-e", node, os.path.join(UI, "i18n.js")], capture_output=True, text=True, encoding="utf-8").stdout
    keys = json.loads(out)
except Exception:
    src = open(os.path.join(UI, "i18n.js"), encoding="utf-8").read()
    parts = re.split(r"I18N\.d\.(en|ru|zh) = \{", src)
    keys = {parts[i]: re.findall(r'(?:^|[\s,{])([a-z0-9_]+):\s', parts[i + 1]) for i in range(1, len(parts), 2)}
for lang in ("en", "ru", "zh"):
    have = set(keys[lang])
    missing = sorted(used - have)
    print(lang, "missing:", missing)
extra = sorted(set(keys["en"]) - set(keys["ru"])), sorted(set(keys["en"]) - set(keys["zh"]))
print("en keys not in ru:", extra[0])
print("en keys not in zh:", extra[1])
print("used:", len(used), "en:", len(keys["en"]))
