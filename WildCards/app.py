import os
import yaml
import re
import random
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

WILDCARDS_PATH = r"C:\Users\Stark\Download\myhome\video_rating_app\WildCards"

def load_all_files(path):
    yaml_files, txt_files = {}, {}
    if not os.path.exists(path):
        return None, None, f"Directory not found: {path}"

    for filename in os.listdir(path):
        fp = os.path.join(path, filename)
        base = os.path.splitext(filename)[0]
        try:
            if filename.endswith((".yml", ".yaml")):
                with open(fp, "r", encoding="utf-8") as f:
                    content = yaml.safe_load(f)
                    if content:
                        yaml_files[base] = content
            elif filename.endswith(".txt"):
                with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                    lines = [l.strip() for l in f if l.strip() and not l.startswith("#")]
                    if lines:
                        txt_files[base] = lines
        except Exception:
            pass

    return yaml_files, txt_files, None

def resolve_dynamic_prompts(text):
    MAX_ITER = 60
    i = 0
    pattern = re.compile(r'\{([^{}]+)\}')
    while pattern.search(text) and i < MAX_ITER:
        i += 1
        text = pattern.sub(lambda m: random.choice([o.strip() for o in m.group(1).split("|")]), text)
    return text

def resolve_wildcards(prompt, wildcards_data):
    MAX_RECURSION, iterations, log = 100, 0, []
    while "__" in prompt and iterations < MAX_RECURSION:
        iterations += 1
        match = re.search(r'__(.+?)__', prompt)
        if not match:
            break
        full_ph, path_str = match.group(0), match.group(1)
        parts = path_str.split("/")
        system_name, path_parts = parts[0], parts[1:]

        if system_name not in wildcards_data:
            log.append({"t": "warn", "m": f"System '{system_name}' not found"})
            prompt = prompt.replace(full_ph, f"[?:{system_name}]", 1)
            continue

        current = wildcards_data[system_name]
        found = True
        try:
            for part in path_parts:
                if part == "*":
                    part = random.choice(list(current.keys())) if isinstance(current, dict) else None
                    if part is None:
                        found = False; break
                if isinstance(current, dict):
                    current = current[part]
                else:
                    found = False; break

            replacement = str(random.choice(current) if isinstance(current, list) else current)
            if found:
                log.append({"t": "ok", "m": f"{full_ph} → {replacement}"})
                prompt = prompt.replace(full_ph, replacement, 1)
            else:
                log.append({"t": "warn", "m": f"Path '{path_str}' not found"})
                prompt = prompt.replace(full_ph, "[?]", 1)
        except Exception as e:
            log.append({"t": "err", "m": f"Error: {path_str} → {e}"})
            prompt = prompt.replace(full_ph, "[!]", 1)

    return prompt, log

def full_resolve(prompt, yaml_data):
    prompt, log = resolve_wildcards(prompt, yaml_data)
    resolved = resolve_dynamic_prompts(prompt)
    if resolved != prompt:
        log.append({"t": "ok", "m": "Dynamic prompts {a|b} resolved ✓"})
    return resolved.strip(), log

@app.route("/api/load")
def api_load():
    y, t, err = load_all_files(WILDCARDS_PATH)
    if err:
        return jsonify({"error": err}), 500
    return jsonify({"yaml": list(y.keys()), "txt": list(t.keys())})

@app.route("/api/tree")
def api_tree():
    selected = request.args.getlist("files")
    y, _, err = load_all_files(WILDCARDS_PATH)
    if err:
        return jsonify({"error": err}), 500
    if selected:
        y = {k: v for k, v in y.items() if k in selected}
    return jsonify({"tree": y})

@app.route("/api/library")
def api_library():
    fname = request.args.get("file")
    _, t, err = load_all_files(WILDCARDS_PATH)
    if err:
        return jsonify({"error": err}), 500
    if fname not in t:
        return jsonify({"error": "Not found"}), 404
    return jsonify({"lines": t[fname]})

@app.route("/api/resolve", methods=["POST"])
def api_resolve():
    data = request.json
    prompt = data.get("prompt", "")
    selected = data.get("yaml_files", [])
    count = min(int(data.get("count", 1)), 10)

    y, _, err = load_all_files(WILDCARDS_PATH)
    if err:
        return jsonify({"error": err}), 500
    if selected:
        y = {k: v for k, v in y.items() if k in selected}

    results = []
    for _ in range(count):
        r, log = full_resolve(prompt, y)
        results.append({"result": r, "log": log})
    return jsonify({"results": results})

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>WildCard Studio</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500;700&display=swap" rel="stylesheet">
<style>
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
:root {
  --bg:          #0c0c0e;
  --sb:          #101014;
  --sur:         #17171c;
  --sur2:        #1e1e25;
  --sur3:        #26262f;
  --brd:         #2a2a35;
  --brd2:        #363645;
  --gold:        #e8a838;
  --gold-dim:    rgba(232,168,56,.10);
  --gold-glow:   rgba(232,168,56,.25);
  --blue:        #5b9cf6;
  --blue-dim:    rgba(91,156,246,.10);
  --mint:        #4cc99a;
  --mint-dim:    rgba(76,201,154,.10);
  --rose:        #f87171;
  --txt:         #c8c8d4;
  --txt2:        #5c5c70;
  --txt3:        #eeeef4;
  --ff:          'Outfit', sans-serif;
  --fm:          'JetBrains Mono', monospace;
  --r:           8px;
  --sb-w:        320px;
}

html, body { height: 100%; overflow: hidden; }
body { font-family: var(--ff); background: var(--bg); color: var(--txt); display: flex; flex-direction: column; }
body::after {
  content:''; position:fixed; inset:0;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='.035'/%3E%3C/svg%3E");
  pointer-events: none; z-index: 9999;
}

.hdr { height: 52px; flex-shrink: 0; border-bottom: 1px solid var(--brd); display: flex; align-items: center; gap: 0; background: linear-gradient(180deg, rgba(232,168,56,.04) 0%, transparent 100%); -webkit-app-region: drag; }
.hdr-logo { display: flex; align-items: center; gap: 10px; padding: 0 20px; border-right: 1px solid var(--brd); height: 100%; width: var(--sb-w); -webkit-app-region: no-drag; }
.hdr-mark { width: 28px; height: 28px; background: var(--gold); border-radius: 7px; display: grid; place-items: center; font-size: 14px; box-shadow: 0 0 16px var(--gold-glow); }
.hdr-title { font-weight: 700; font-size: 15px; color: var(--txt3); letter-spacing: -.3px; }
.hdr-title span { color: var(--gold); }
.hdr-right { flex: 1; display: flex; align-items: center; padding: 0 20px; gap: 12px; -webkit-app-region: no-drag; }
.hdr-status { display: flex; align-items: center; gap: 7px; font-size: 12px; color: var(--txt2); border: 1px solid var(--brd); border-radius: 20px; padding: 4px 12px; margin-left: auto; }
.hdr-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--mint); animation: blink 2s ease-in-out infinite; }
@keyframes blink { 0%,100%{opacity:1} 50%{opacity:.3} }

.layout { flex: 1; display: grid; grid-template-columns: var(--sb-w) 1fr; overflow: hidden; }
.sidebar { background: var(--sb); border-right: 1px solid var(--brd); display: flex; flex-direction: column; overflow: hidden; }

.sb-section { border-bottom: 1px solid var(--brd); }
.sb-section-hdr { display: flex; align-items: center; gap: 8px; padding: 11px 16px; cursor: pointer; font-size: 11px; font-weight: 600; text-transform: uppercase; color: var(--txt2); user-select: none; }
.sb-section-hdr:hover { color: var(--txt); }
.sb-section-hdr .sb-arr { margin-left: auto; font-size: 9px; transition: transform .25s; }
.sb-section-hdr.open .sb-arr { transform: rotate(90deg); }
.sb-body { overflow: hidden; }
.sb-body.collapsed { display: none; }

.file-list { padding: 8px 10px; display: flex; flex-direction: column; gap: 3px; max-height: 200px; overflow-y: auto; }
.file-list::-webkit-scrollbar { width: 3px; }
.file-list::-webkit-scrollbar-thumb { background: var(--brd2); border-radius: 2px; }

.file-chip { display: flex; align-items: center; gap: 9px; padding: 7px 10px; border-radius: 6px; cursor: pointer; font-size: 12.5px; border: 1px solid transparent; user-select: none; }
.file-chip:hover { background: var(--sur2); }
.file-chip.on { background: var(--gold-dim); border-color: rgba(232,168,56,.25); color: var(--gold); }
.fc-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
.fc-name { flex: 1; }
.fc-type { font-size: 9.5px; font-family: var(--fm); background: var(--sur3); border-radius: 3px; padding: 1px 5px; color: var(--txt2); flex-shrink: 0; }
.file-chip.on .fc-type { background: rgba(232,168,56,.15); color: var(--gold); }

.sb-actions { display: flex; gap: 6px; padding: 8px 10px; border-top: 1px solid var(--brd); }
.sb-btn { flex: 1; padding: 6px; text-align: center; font-size: 11px; font-family: var(--ff); cursor: pointer; border-radius: 5px; border: 1px solid var(--brd); background: transparent; color: var(--txt2); transition: all .2s; }
.sb-btn:hover { border-color: var(--gold); color: var(--gold); background: var(--gold-dim); }

.tree-toolbar { display: flex; gap: 6px; padding: 8px 14px; background: var(--sb); border-bottom: 1px solid var(--brd); flex-shrink: 0; }
.tree-toolbar button { flex: 1; padding: 4px; font-size: 10px; font-family: var(--ff); background: var(--sur3); border: 1px solid var(--brd2); color: var(--txt2); cursor: pointer; border-radius: 4px; transition: all 0.2s; }
.tree-toolbar button:hover { background: var(--sur2); color: var(--txt); border-color: var(--brd); }

.tree-scroll { flex: 1; overflow-y: auto; overflow-x: hidden; padding: 6px 0; min-height: 0; }
.tree-scroll::-webkit-scrollbar { width: 4px; }
.tree-scroll::-webkit-scrollbar-thumb { background: var(--brd2); border-radius: 2px; }

.tree-root { padding: 4px 0; border-bottom: 1px solid var(--sur2); }
.tree-root-hdr { display: flex; align-items: center; gap: 8px; padding: 10px 14px; cursor: pointer; user-select: none; font-weight: 700; font-size: 13px; color: var(--gold); background: rgba(232,168,56,.05); border-left: 2px solid var(--gold); margin-bottom: 4px; }
.tree-root-hdr:hover { background: rgba(232,168,56,.1); }
.tree-root-hdr .tr-icon { font-size: 10px; color: var(--gold); transition: transform .2s; }
.tree-root-hdr.open .tr-icon { transform: rotate(90deg); }
.tree-root-hdr .rnd-btn { margin-left: auto; font-size: 10px; font-family: var(--fm); background: var(--gold-dim); border: 1px solid rgba(232,168,56,.2); border-radius: 4px; padding: 2px 8px; color: var(--gold); cursor: pointer; transition: all .2s; }
.tree-root-hdr .rnd-btn:hover { background: rgba(232,168,56,.3); color: white; }

.tree-children { display: block; }
.tree-children.shut { display: none !important; }

.tree-group { position: relative; padding-left: 8px; }
.tree-node-wrap { position: relative; padding-left: 18px; margin-bottom: 2px; }
.tree-node-wrap::before { content: ''; position: absolute; left: 8px; top: 0; bottom: 0; width: 1px; background: var(--brd2); }
.tree-node-wrap:last-child::before { bottom: auto; height: 16px; }
.tree-node-wrap::after { content: ''; position: absolute; left: 8px; top: 15px; width: 10px; height: 1px; background: var(--brd2); }

.tree-item { display: flex; align-items: center; gap: 7px; padding: 6px 10px 6px 0; cursor: pointer; font-size: 12.5px; border-radius: 0 5px 5px 0; color: var(--txt); }
.tree-item:hover { background: var(--sur2); color: var(--txt3); }
.tree-item .ti-ico { font-size: 9px; color: var(--txt2); transition: transform .18s; width: 12px; text-align: center; }
.tree-item.folder-open .ti-ico { transform: rotate(90deg); color: var(--blue); }
.tree-item .ti-name { flex: 1; font-weight: 500; }

.ti-ins, .ti-deep { font-size: 10px; font-family: var(--fm); border-radius: 3px; padding: 2px 6px; opacity: 0; cursor: pointer; flex-shrink: 0; transition: all .15s; }
.ti-ins { background: var(--blue-dim); border: 1px solid rgba(91,156,246,.2); color: var(--blue); margin-left: 4px; }
.ti-ins:hover { background: rgba(91,156,246,.3); color: white; }
.ti-deep { background: var(--sur3); border: 1px solid var(--brd2); color: var(--txt2); margin-left: 2px; }
.ti-deep:hover { background: var(--sur2); color: var(--txt); border-color: var(--brd); }
.tree-item:hover .ti-ins, .tree-item:hover .ti-deep { opacity: 1; }

.tree-item.leaf { color: var(--txt2); font-size: 12px; font-family: var(--fm); }
.tree-item.leaf:hover { color: var(--mint); }
.tree-item.leaf .leaf-count { font-size: 10px; background: var(--sur3); border-radius: 3px; padding: 1px 6px; color: var(--txt2); flex-shrink: 0; }

.main { display: flex; flex-direction: column; background: var(--sur); overflow: hidden; }
.editor-wrap { flex: 1; overflow-y: auto; padding: 24px 28px; display: flex; flex-direction: column; gap: 20px; }
.editor-wrap::-webkit-scrollbar { width: 4px; }
.editor-wrap::-webkit-scrollbar-thumb { background: var(--brd2); border-radius: 2px; }

.sec-label { font-size: 11px; font-weight: 600; letter-spacing: .9px; text-transform: uppercase; color: var(--txt2); display: flex; align-items: center; gap: 10px; margin-bottom: 10px; }
.sec-label::after { content:''; flex:1; height:1px; background:var(--brd); }

textarea { width: 100%; min-height: 145px; max-height: 280px; background: var(--bg); border: 1.5px solid var(--brd); border-radius: var(--r); padding: 14px 16px; font-family: var(--fm); font-size: 13px; line-height: 1.75; color: var(--txt3); resize: vertical; outline: none; transition: border-color .2s; direction: ltr; }
textarea:focus { border-color: var(--gold); box-shadow: 0 0 0 3px var(--gold-dim); }

.sep-row { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
.sep-label { font-size: 11.5px; color: var(--txt2); }
.sep-opt { display: flex; align-items: center; gap: 5px; cursor: pointer; font-size: 11.5px; color: var(--txt2); }

.act-bar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.btn { display: inline-flex; align-items: center; gap: 7px; padding: 9px 18px; border-radius: var(--r); font-family: var(--ff); font-size: 13px; font-weight: 600; cursor: pointer; border: none; }
.btn-gold { background: var(--gold); color: #1a1200; }
.btn-gold:hover { background: #f0b940; box-shadow: 0 4px 20px var(--gold-glow); transform: translateY(-1px); }
.btn-out { background: transparent; border: 1.5px solid var(--brd); color: var(--txt2); }
.btn-out:hover { border-color: var(--brd2); color: var(--txt); background: var(--sur2); }
.btn-blue { background: var(--blue-dim); border: 1.5px solid rgba(91,156,246,.25); color: var(--blue); }
.btn-blue:hover { background: rgba(91,156,246,.18); }
.spin { width:14px;height:14px;border:2px solid rgba(0,0,0,.2);border-top-color:#000;border-radius:50%;animation:spin .5s linear infinite;display:none; }
@keyframes spin { to{transform:rotate(360deg)} }

.result-card { background: var(--bg); border: 1.5px solid var(--brd); border-radius: var(--r); padding: 16px; min-height: 110px; font-family: var(--fm); font-size: 13px; line-height: 1.75; color: var(--txt3); direction: ltr; position: relative; }
.result-card.empty { display: flex; align-items: center; justify-content: center; color: var(--txt2); font-family: var(--ff); font-style: italic; }
.result-card.has-result { border-color: rgba(76,201,154,.25); box-shadow: 0 0 24px rgba(76,201,154,.05); }
.result-card-actions { position: absolute; top: 10px; right: 12px; display: none; gap: 6px; }
.result-card.has-result .result-card-actions { display: flex; }
.rc-btn { font-size: 11px; font-family: var(--ff); padding: 3px 10px; border-radius: 5px; cursor: pointer; border: none; }
.rc-copy { background: var(--mint-dim); color: var(--mint); border: 1px solid rgba(76,201,154,.25); }
.rc-regen { background: var(--sur3); color: var(--txt2); border: 1px solid var(--brd2); }

.variants-grid { display: flex; flex-direction: column; gap: 8px; }
.variant-card { background: var(--bg); border: 1.5px solid var(--brd); border-radius: var(--r); padding: 12px 14px; font-family: var(--fm); font-size: 12px; line-height: 1.7; color: var(--txt3); position: relative; }
.variant-num { font-size: 10px; color: var(--txt2); font-family: var(--ff); margin-bottom: 6px; display: flex; justify-content: space-between; }
.v-copy { font-size: 10px; padding: 2px 7px; border-radius: 4px; cursor: pointer; background: var(--sur2); border: 1px solid var(--brd2); color: var(--txt2); }

.log-card { background: var(--bg); border: 1.5px solid var(--brd); border-radius: var(--r); display: none; }
.log-card.vis { display: block; }
.log-hdr { padding: 9px 14px; border-bottom: 1px solid var(--brd); display: flex; justify-content: space-between; font-size: 11px; text-transform: uppercase; color: var(--txt2); }
.log-body { padding: 10px 14px; max-height: 140px; overflow-y: auto; font-size: 11.5px; font-family: var(--fm); line-height: 1.8; }
.lg-ok { color: var(--mint); } .lg-warn { color: var(--gold); } .lg-err { color: var(--rose); }

.toast { position: fixed; bottom: 28px; left: 50%; transform: translateX(-50%) translateY(80px); background: var(--sur3); border: 1px solid var(--brd2); border-radius: 8px; padding: 11px 22px; font-size: 13px; z-index: 99999; transition: transform .3s; }
.toast.show { transform: translateX(-50%) translateY(0); }
.toast.ok { border-color: rgba(76,201,154,.4); color: var(--mint); }
.toast.err { border-color: rgba(248,113,113,.4); color: var(--rose); }
.hidden { display: none !important; }
</style>
</head>
<body>

<header class="hdr">
  <div class="hdr-logo">
    <div class="hdr-mark">⚡</div>
    <div class="hdr-title">Wild<span>Card</span> Studio</div>
  </div>
  <div class="hdr-right">
    <span class="kbd">Ctrl + Enter</span><span style="font-size:12px;color:var(--txt2)">to process</span>
    <div class="hdr-status"><div class="hdr-dot"></div><span id="statusTxt">Loading…</span></div>
  </div>
</header>

<div class="layout">

  <aside class="sidebar">
    <div class="sb-section" id="secYaml">
      <div class="sb-section-hdr open" onclick="toggleSec('secYaml',this)">
        <span>📁</span><span>Wildcard Files</span><span class="sb-arr">▶</span>
      </div>
      <div class="sb-body" id="bodyYaml">
        <div class="file-list" id="yamlList"><div style="padding:8px;font-size:12px;color:var(--txt2)">Loading…</div></div>
        <div class="sb-actions">
          <button class="sb-btn" onclick="selAll('yaml')">All</button>
          <button class="sb-btn" onclick="selNone('yaml')">None</button>
          <button class="sb-btn" onclick="init()" title="Refresh">↻ Refresh</button>
        </div>
      </div>
    </div>

    <div class="sb-section" id="secTxt">
      <div class="sb-section-hdr open" onclick="toggleSec('secTxt',this)">
        <span>📄</span><span>Prompt Libraries</span><span class="sb-arr">▶</span>
      </div>
      <div class="sb-body" id="bodyTxt">
        <div class="file-list" id="txtList"><div style="padding:8px;font-size:12px;color:var(--txt2)">No .txt files found</div></div>
      </div>
    </div>

    <div class="tree-toolbar" id="treeTools" style="display:none;">
      <button onclick="expandAll()">↓ Expand All</button>
      <button onclick="collapseAll()">↑ Collapse All</button>
    </div>
    <div class="tree-scroll" id="treeScroll">
      <div style="padding:16px;text-align:center;font-size:12px;color:var(--txt2)">Select files above to explore tags</div>
    </div>
  </aside>

  <main class="main">
    <div class="editor-wrap">
      <div>
        <div class="sec-label">✏️ Prompt Input</div>
        <div class="sep-row">
          <span class="sep-label">Insert separator:</span>
          <label class="sep-opt"><input type="radio" name="sep" value=", " checked> <code>, </code></label>
          <label class="sep-opt"><input type="radio" name="sep" value=" "> <code>space</code></label>
          <label class="sep-opt"><input type="radio" name="sep" value=""> none</label>
        </div>
        <textarea id="promptInput" placeholder="Type your prompt here…"></textarea>
      </div>

      <div class="act-bar">
        <button class="btn btn-gold" onclick="process(1)"><div class="spin" id="spin1"></div><span id="ptxt">⚡ Process</span></button>
        <button class="btn btn-blue" onclick="process(5)">🎲 × 5 Variants</button>
        <button class="btn btn-out" onclick="clearAll()">✕ Clear</button>
        <button class="btn btn-out" onclick="copyText(document.getElementById('promptInput').value)">📋 Copy Input</button>
      </div>

      <div>
        <div class="sec-label">✨ Result</div>
        <div class="result-card empty" id="resultCard">
          <span>Result will appear here after processing…</span>
          <div class="result-card-actions"><button class="rc-btn rc-regen" onclick="regen()">↻ Regen</button><button class="rc-btn rc-copy" onclick="copyResult()">📋 Copy</button></div>
        </div>
      </div>

      <div id="varSec" class="hidden">
        <div class="sec-label">🎲 Variants</div>
        <div class="variants-grid" id="varGrid"></div>
      </div>

      <div class="log-card" id="logCard">
        <div class="log-hdr"><span>🔍 Processing Log</span><button class="log-close" onclick="document.getElementById('logCard').classList.remove('vis')">×</button></div>
        <div class="log-body" id="logBody"></div>
      </div>
    </div>
  </main>
</div>

<div class="toast" id="toast"></div>

<script>
const S = { yamlFiles: [], txtFiles: [], selYaml: [], selTxt: null, lastPrompt: '' };
const CHIP_COLORS = ['#e8a838','#5b9cf6','#4cc99a','#c084fc','#f87171','#38bdf8','#fb923c'];

async function init() {
  try {
    const r = await fetch('/api/load');
    const d = await r.json();
    if (d.error) { setStatus('Error: ' + d.error, false); return; }
    S.yamlFiles = d.yaml || []; S.txtFiles = d.txt || []; S.selYaml = [...S.yamlFiles];
    renderYamlList(); renderTxtList(); renderTree();
    setStatus(`${S.yamlFiles.length} YAML · ${S.txtFiles.length} TXT`, true);
  } catch(e) { setStatus('Server error', false); }
}

function renderYamlList() {
  const el = document.getElementById('yamlList');
  if (!S.yamlFiles.length) { el.innerHTML = '<div style="padding:8px;font-size:12px;color:var(--txt2)">No files found</div>'; return; }
  el.innerHTML = S.yamlFiles.map((f, i) => `
    <div class="file-chip ${S.selYaml.includes(f) ? 'on' : ''}" onclick="toggleYaml('${f}', event)">
      <span class="fc-dot" style="background:${CHIP_COLORS[i % CHIP_COLORS.length]}"></span>
      <span class="fc-name">${f}</span>
      <span class="fc-type">yaml</span>
    </div>
  `).join('');
}

function renderTxtList() {
  const el = document.getElementById('txtList');
  if (!S.txtFiles.length) { el.innerHTML = '<div style="padding:8px;font-size:12px;color:var(--txt2)">No .txt files found</div>'; return; }
  el.innerHTML = S.txtFiles.map((f, i) => `
    <div class="file-chip ${S.selTxt === f ? 'on' : ''}" onclick="selectTxt('${f}', event)">
      <span class="fc-dot" style="background:${CHIP_COLORS[(i+3) % CHIP_COLORS.length]}"></span>
      <span class="fc-name">${f}</span>
      <span class="fc-type">txt</span>
    </div>
  `).join('');
}

function toggleYaml(name, e) {
  if (e) { e.preventDefault(); e.stopPropagation(); }
  const idx = S.selYaml.indexOf(name);
  if (idx > -1) { S.selYaml.splice(idx, 1); } else { S.selYaml.push(name); }
  renderYamlList();
  renderTree();
}

function selectTxt(name, e) {
  if (e) { e.preventDefault(); e.stopPropagation(); }
  if (S.selTxt === name) { S.selTxt = null; renderTxtList(); renderTree(); } 
  else { S.selTxt = name; renderTxtList(); renderLibrary(name); }
}

function selAll(type) { if (type === 'yaml') { S.selYaml = [...S.yamlFiles]; renderYamlList(); renderTree(); } }
function selNone(type) { if (type === 'yaml') { S.selYaml = []; renderYamlList(); renderTree(); } }

async function renderTree() {
  document.getElementById('treeTools').style.display = 'none';
  if (S.selTxt) return; 
  const sc = document.getElementById('treeScroll');
  if (!S.selYaml.length) { sc.innerHTML = '<div style="padding:16px;text-align:center;font-size:12px;color:var(--txt2)">Select YAML files above</div>'; return; }
  sc.innerHTML = '<div style="padding:12px;font-size:12px;color:var(--txt2)">Building tree…</div>';

  const params = S.selYaml.map(f => `files=${encodeURIComponent(f)}`).join('&');
  const r = await fetch('/api/tree?' + params);
  const d = await r.json();
  if (d.error) { sc.innerHTML = `<div style="color:var(--rose);padding:12px;font-size:12px;">${d.error}</div>`; return; }

  sc.innerHTML = '';
  document.getElementById('treeTools').style.display = 'flex';
  for (const [sys, data] of Object.entries(d.tree)) { sc.appendChild(buildRootNode(sys, data)); }
}

function buildRootNode(sys, data) {
  const wrap = document.createElement('div'); wrap.className = 'tree-root';
  const hdr = document.createElement('div'); hdr.className = 'tree-root-hdr open';
  hdr.innerHTML = `<span class="tr-icon">▼</span><span>📁 ${sys}</span><button class="rnd-btn" onclick="insertTag('__${sys}/*__',event)">✦ random</button>`;
  const children = document.createElement('div'); children.className = 'tree-children';
  const group = document.createElement('div'); group.className = 'tree-group';
  buildTreeChildren(data, `__${sys}`, group);
  children.appendChild(group);

  hdr.addEventListener('click', function(e) {
    if (e.target.classList.contains('rnd-btn')) return;
    const open = hdr.classList.toggle('open');
    hdr.querySelector('.tr-icon').textContent = open ? '▼' : '▶';
    if (open) children.classList.remove('shut'); else children.classList.add('shut');
  });

  wrap.appendChild(hdr); wrap.appendChild(children); return wrap;
}

function buildTreeChildren(data, path, container) {
  if (typeof data !== 'object' || data === null) return;
  const entries = Array.isArray(data) ? [] : Object.entries(data);

  entries.forEach(([key, val]) => {
    const nodeWrap = document.createElement('div'); nodeWrap.className = 'tree-node-wrap';
    const childPath = `${path}/${key}`;

    if (Array.isArray(val)) {
      const item = document.createElement('div'); item.className = 'tree-item leaf';
      item.innerHTML = `<span class="ti-ico">○</span><span class="ti-name">${key}</span><span class="leaf-count">${val.length}</span><button class="ti-ins" onclick="insertTag('${childPath}__',event)">+ insert</button>`;
      nodeWrap.appendChild(item);
    } else if (typeof val === 'object') {
      const item = document.createElement('div'); item.className = 'tree-item';
      item.innerHTML = `
        <span class="ti-ico">▶</span>
        <span class="ti-name">📂 ${key}</span>
        <button class="ti-deep" onclick="expDeep(this, event, true)" title="Expand all inside">+ All</button>
        <button class="ti-deep" onclick="expDeep(this, event, false)" title="Collapse all inside">- All</button>
        <button class="ti-ins" onclick="insertTag('${childPath}/*__',event)">✦ rnd</button>
      `;
      const sub = document.createElement('div'); sub.className = 'tree-children shut';
      const subGroup = document.createElement('div'); subGroup.className = 'tree-group';
      buildTreeChildren(val, childPath, subGroup); sub.appendChild(subGroup);

      item.addEventListener('click', function(e) {
        if (e.target.classList.contains('ti-ins') || e.target.classList.contains('ti-deep')) return;
        const open = item.classList.toggle('folder-open');
        item.querySelector('.ti-ico').textContent = open ? '▼' : '▶';
        if (open) sub.classList.remove('shut'); else sub.classList.add('shut');
      });
      nodeWrap.appendChild(item); nodeWrap.appendChild(sub);
    }
    container.appendChild(nodeWrap);
  });
}

function expDeep(btn, e, expand) {
  e.stopPropagation();
  const nodeWrap = btn.closest('.tree-node-wrap');
  if (!nodeWrap) return;
  const subContainer = nodeWrap.querySelector('.tree-children');
  if (!subContainer) return;

  const mainItem = nodeWrap.querySelector('.tree-item');
  if (expand) {
    mainItem.classList.add('folder-open');
    mainItem.querySelector('.ti-ico').textContent = '▼';
    subContainer.classList.remove('shut');
  } else {
    mainItem.classList.remove('folder-open');
    mainItem.querySelector('.ti-ico').textContent = '▶';
    subContainer.classList.add('shut');
  }

  const allItems = subContainer.querySelectorAll('.tree-item:not(.leaf)');
  const allSubs = subContainer.querySelectorAll('.tree-children');

  allItems.forEach(el => {
    if (expand) {
      el.classList.add('folder-open');
      el.querySelector('.ti-ico').textContent = '▼';
    } else {
      el.classList.remove('folder-open');
      el.querySelector('.ti-ico').textContent = '▶';
    }
  });

  allSubs.forEach(s => {
    if (expand) s.classList.remove('shut'); else s.classList.add('shut');
  });
}

function expandAll() {
  document.querySelectorAll('.tree-root-hdr, .tree-item').forEach(el => {
    if (!el.classList.contains('leaf')) {
      el.classList.add('open', 'folder-open');
      const ico = el.querySelector('.tr-icon, .ti-ico');
      if (ico) ico.textContent = '▼';
      const sub = el.nextElementSibling;
      if (sub && sub.classList.contains('tree-children')) sub.classList.remove('shut');
    }
  });
}

function collapseAll() {
  document.querySelectorAll('.tree-root-hdr, .tree-item').forEach(el => {
    if (!el.classList.contains('leaf')) {
      el.classList.remove('open', 'folder-open');
      const ico = el.querySelector('.tr-icon, .ti-ico');
      if (ico) ico.textContent = '▶';
      const sub = el.nextElementSibling;
      if (sub && sub.classList.contains('tree-children')) sub.classList.add('shut');
    }
  });
}

async function renderLibrary(fname) {
  document.getElementById('treeTools').style.display = 'none';
  const sc = document.getElementById('treeScroll');
  sc.innerHTML = '<div style="padding:12px;font-size:12px;color:var(--txt2)">Loading library…</div>';
  const r = await fetch('/api/library?file=' + encodeURIComponent(fname));
  const d = await r.json();
  if (d.error) { sc.innerHTML = `<div style="color:var(--rose);padding:12px;">${d.error}</div>`; return; }
  window._libLines = d.lines;
  sc.innerHTML = `<div style="padding:8px;border-bottom:1px solid var(--brd);"><input type="text" placeholder="Search prompts…" oninput="filterLib(this.value)" style="width:100%;padding:6px;border-radius:4px;border:1px solid var(--brd);background:var(--sur2);color:var(--txt);outline:none;"></div><div id="libList" style="padding:8px;"></div>`;
  filterLib('');
}

function filterLib(q) {
  const f = q ? window._libLines.filter(l => l.toLowerCase().includes(q.toLowerCase())) : window._libLines;
  document.getElementById('libList').innerHTML = f.map((l,i) => `<div style="padding:6px;border-radius:4px;cursor:pointer;font-size:11px;color:var(--txt2);margin-bottom:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;" onclick="document.getElementById('promptInput').value=window._libLines[${i}];toast('Loaded ✓')" onmouseover="this.style.background='var(--sur2)'" onmouseout="this.style.background='transparent'">${escHtml(l)}</div>`).join('');
}

function insertTag(tag, e) {
  if (e) e.stopPropagation();
  const ta = document.getElementById('promptInput');
  const start = ta.selectionStart, val = ta.value, before = val.substring(0, start), after = val.substring(start);
  const sep = document.querySelector('input[name="sep"]:checked')?.value ?? ', ';
  const ins = (before.length > 0 && !before.match(/[,\s]$/) ? sep : '') + tag + (after.length > 0 && !after.match(/^[,\s]/) ? sep : '');
  ta.value = before + ins + after; ta.selectionStart = ta.selectionEnd = start + ins.length; ta.focus(); toast('Tag inserted ✓');
}

async function process(count) {
  const prompt = document.getElementById('promptInput').value.trim();
  if (!prompt) return toast('Enter a prompt first', 'err');
  S.lastPrompt = prompt; document.getElementById('spin1').style.display='inline-block';
  document.getElementById('varSec').classList.toggle('hidden', count===1);
  try {
    const r = await fetch('/api/resolve', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ prompt, yaml_files: S.selYaml, count }) });
    const d = await r.json();
    if (d.error) return toast(d.error, 'err');
    if (count === 1) { showResult(d.results[0].result); showLog(d.results[0].log); } 
    else { document.getElementById('resultCard').innerHTML='<span>See variants below…</span>'; showVariants(d.results); }
  } catch(e) {}
  document.getElementById('spin1').style.display='none';
}

function showResult(text) { const c=document.getElementById('resultCard'); c.className='result-card has-result fade-in'; c._text=text; c.innerHTML=`${escHtml(text)}<div class="result-card-actions"><button class="rc-btn rc-regen" onclick="regen()">↻</button><button class="rc-btn rc-copy" onclick="copyResult()">📋</button></div>`; }
function showVariants(res) { document.getElementById('varGrid').innerHTML=res.map((r,i)=>`<div class="variant-card"><div class="variant-num"><span>Var ${i+1}</span><button class="v-copy" onclick="copyText(${JSON.stringify(r.result)})">📋</button></div>${escHtml(r.result)}</div>`).join(''); }
function showLog(log) { if (!log||!log.length) return; document.getElementById('logCard').classList.add('vis'); document.getElementById('logBody').innerHTML=log.map(l=>`<div class="lg-${l.t}"> ${escHtml(l.m)}</div>`).join(''); }
function clearAll() { document.getElementById('promptInput').value=''; document.getElementById('resultCard').className='result-card empty'; document.getElementById('resultCard').innerHTML='Result...'; document.getElementById('logCard').classList.remove('vis'); document.getElementById('varSec').classList.add('hidden'); }
function regen() { if (S.lastPrompt) process(1); }
function copyResult() { copyText(document.getElementById('resultCard')._text); }
function copyText(t) { navigator.clipboard.writeText(t).then(()=>toast('Copied! 📋')); }
function setStatus(m, ok) { document.getElementById('statusTxt').textContent=m; document.querySelector('.hdr-dot').style.background=ok?'var(--mint)':'var(--rose)'; }
function toggleSec(id, btn) { const b=document.getElementById(id==='secYaml'?'bodyYaml':'bodyTxt'); const o=btn.classList.toggle('open'); b.classList.toggle('collapsed', !o); btn.querySelector('.sb-arr').style.transform=o?'rotate(90deg)':'none'; }
function escHtml(s) { return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function toast(m, t='ok') { const e=document.getElementById('toast'); e.textContent=m; e.className=`toast show ${t}`; clearTimeout(e._t); e._t=setTimeout(()=>e.className='toast',2600); }
document.addEventListener('keydown', e=>{ if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();process(1);} });
init();
</script>
</body>
</html>"""

@app.route("/")
def index(): return render_template_string(HTML)

if __name__ == "__main__": app.run(host="127.0.0.1", port=7891, debug=False, use_reloader=False)