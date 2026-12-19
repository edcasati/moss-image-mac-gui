#!/usr/bin/env python3
"""Simple browser GUI for moss-image-mac.

Put this file in the moss-image-mac folder (next to generate.sh) and run:
    python3 moss_gui.py
Your browser opens at http://127.0.0.1:8765. Ctrl-C in Terminal to stop.
Uses only the Python standard library.
"""
import json
import os
import re
import signal
import subprocess
import threading
import time
import urllib.request
import webbrowser
import random
import struct
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
OUTPUTS = HERE / "outputs"
GENERATE = HERE / "generate.sh"
HISTORY = HERE / "moss_gui_times.json"   # past run times, used for estimates
PORT = 8765
BACKEND_PORT = 18765
QUALITY_STEPS = {"draft": 3, "standard": 4, "high": 50}   # generate.sh's fixed step counts
# "|=====| 3/4 - 1.2s/it" from sd-cli, "sampling step 3/50" from moss_client.py
STEP_RE = re.compile(r"(?:step |\|\s*)(\d+)/(\d+)")

PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>MOSS Image</title>
<style>
  body { font-family: -apple-system, system-ui, sans-serif; margin: 0; background: #1e1e1e; color: #ddd; }
  .wrap { display: flex; gap: 20px; padding: 20px; height: 100vh; box-sizing: border-box; }
  .side { width: 320px; flex: none; display: flex; flex-direction: column; gap: 12px; overflow-y: auto; }
  label { font-size: 13px; color: #aaa; }
  textarea, input, select { width: 100%; box-sizing: border-box; background: #2b2b2b; color: #eee;
    border: 1px solid #444; border-radius: 6px; padding: 8px; font-size: 15px; }
  textarea { height: 160px; resize: vertical; }
  input[type=range] { padding: 0; border: 0; background: none; }
  .row { display: flex; gap: 10px; align-items: center; }
  .row > div { flex: 1; }
  button { background: #3a7afe; color: white; border: 0; border-radius: 6px; padding: 12px;
    font-size: 16px; cursor: pointer; }
  button:disabled { background: #555 !important; color: #999; cursor: default; }
  .small { background: #333; font-size: 13px; padding: 6px 10px; }
  .presets { display: flex; flex-wrap: wrap; gap: 6px; }
  #stop { background: #a33; }
  #status { font-size: 13px; color: #aaa; white-space: pre-wrap; }
  .main { flex: 1; display: flex; flex-direction: column; gap: 10px; min-width: 0; }
  .view { flex: 1; position: relative; background: #111; border-radius: 8px; overflow: auto; min-height: 0; }
  .view.fit { display: flex; align-items: center; justify-content: center; overflow: hidden; }
  .view.fit img { max-width: 100%; max-height: 100%; object-fit: contain; }
  .view.zoomed img { display: block; margin: auto; max-width: none; max-height: none; }
  .view.zoomed { cursor: grab; }
  .view.dragging { cursor: grabbing; }
  #progress { display: none; position: absolute; inset: 0; align-items: center; justify-content: center;
    background: rgba(0,0,0,0.6); }
  #progress pre { font-family: ui-monospace, Menlo, monospace; font-size: 18px; line-height: 1.6;
    color: #eee; background: #222; padding: 20px 28px; border-radius: 10px; margin: 0; }
  #path { font-family: ui-monospace, Menlo, monospace; font-size: 13px; color: #ccc;
    word-break: break-all; user-select: all; min-height: 1.2em; }
  .nav { display: flex; gap: 8px; align-items: center; }
  .nav .del { background: #a33; margin-left: auto; }
  #count, #zoomLabel { font-size: 13px; color: #aaa; }
  #zoom { width: 200px; }
  #zoomLabel { width: 44px; }
</style></head><body>
<div class="wrap">
  <div class="side">
    <div><label>Description</label>
      <textarea id="prompt" placeholder="Describe the image..."></textarea></div>
    <div class="row">
      <div><label>Width</label><input id="w" type="number" value="768" step="16" min="256" max="1536"></div>
      <div><label>Height</label><input id="h" type="number" value="432" step="16" min="256" max="1536"></div>
    </div>
    <div class="presets">
      <button class="small" data-s="768x432">768×432</button>
      <button class="small" data-s="1024x576">1024×576</button>
      <button class="small" data-s="768x768">768×768</button>
      <button class="small" data-s="1024x1024">1024×1024</button>
      <button class="small" data-s="576x1024">576×1024</button>
    </div>
    <div><label>Quality</label>
      <select id="q">
        <option value="draft">Draft (fastest, 3 steps)</option>
        <option value="standard" selected>Standard (4 steps)</option>
        <option value="high">High (full model, 50 steps, slow)</option>
      </select></div>
    <div><label>Seed (-1 = random)</label>
      <input id="seed" type="number" value="-1" min="-1" step="1"></div>
    <div class="row">
      <button id="go" style="flex:1">Generate</button>
      <div style="flex:none;width:90px"><label>Images</label>
        <input id="count" type="number" min="1" max="50" value="1"></div>
    </div>
    <button id="stop" disabled>Stop</button>
    <div id="status"></div>
  </div>
  <div class="main">
    <div class="view fit" id="view"><img id="img" alt="">
      <div id="progress"><pre id="progText"></pre></div></div>
    <div id="path"></div>
    <div id="metaRow" style="display:none" class="row">
      <div id="meta" style="font-size:14px;color:#ddd;white-space:pre-wrap"></div>
      <button class="small" id="useSeed" style="flex:none">Reuse seed</button>
      <button class="small" id="usePrompt" style="flex:none">Reuse prompt</button>
      <button class="small" id="reuse" style="flex:none">Reuse settings</button>
    </div>
    <div class="nav">
      <button class="small" id="prev">◀ Previous</button>
      <button class="small" id="next">Next ▶</button>
      <span id="count"></span>
      <span style="margin-left:16px" id="zl">Zoom</span>
      <input id="zoom" type="range" min="10" max="500" value="10">
      <span id="zoomLabel">Fit</span>
      <button class="small del" id="del">Delete</button>
    </div>
  </div>
</div>
<script>
const $ = id => document.getElementById(id);
// every command carries this header; other web pages can't add it, so they can't send commands
async function call(u, obj) {
  const opt = obj === undefined ? {} : { method: 'POST', body: JSON.stringify(obj),
    headers: { 'Content-Type': 'application/json', 'X-Moss-GUI': '1' } };
  let r;
  try { r = await fetch(u, opt); } catch (e) { return { error: 'GUI server not reachable: ' + e }; }
  const text = await r.text();
  try { return JSON.parse(text); }
  catch (e) { return { error: 'Server said ' + r.status + ': ' + text.slice(0, 200) +
    (r.status === 403 ? '\n(Reload this page: it may be an old copy.)' : '') }; }
}
let files = [], idx = -1;   // files: oldest -> newest
let zoomPct = 0;            // 0 = fit
let fitPct = 100;

document.querySelectorAll('.presets button').forEach(b => b.onclick = () => {
  const [w, h] = b.dataset.s.split('x'); $('w').value = w; $('h').value = h;
});

// ---------- zoom ----------
function computeFit() {
  const img = $('img'), v = $('view');
  if (!img.naturalWidth) return;
  fitPct = Math.min(100 * v.clientWidth / img.naturalWidth, 100 * v.clientHeight / img.naturalHeight);
  fitPct = Math.max(1, Math.min(500, Math.floor(fitPct)));
  $('zoom').min = fitPct;
  if (zoomPct && zoomPct <= fitPct) zoomPct = 0;
  applyZoom();
}
function applyZoom(keepCenter) {
  const img = $('img'), v = $('view');
  let cx = 0.5, cy = 0.5;
  if (keepCenter && v.scrollWidth > v.clientWidth)
    cx = (v.scrollLeft + v.clientWidth / 2) / v.scrollWidth;
  if (keepCenter && v.scrollHeight > v.clientHeight)
    cy = (v.scrollTop + v.clientHeight / 2) / v.scrollHeight;
  if (!zoomPct) {
    v.className = 'view fit'; img.style.width = ''; img.style.height = '';
    $('zoom').value = fitPct; $('zoomLabel').textContent = 'Fit';
    return;
  }
  v.className = 'view zoomed';
  img.style.width = (img.naturalWidth * zoomPct / 100) + 'px';
  img.style.height = (img.naturalHeight * zoomPct / 100) + 'px';
  // vertical centering when the zoomed image is shorter than the view
  img.style.marginTop = Math.max(0, (v.clientHeight - img.naturalHeight * zoomPct / 100) / 2) + 'px';
  $('zoom').value = zoomPct; $('zoomLabel').textContent = zoomPct + '%';
  v.scrollLeft = cx * v.scrollWidth - v.clientWidth / 2;
  v.scrollTop = cy * v.scrollHeight - v.clientHeight / 2;
}
$('zoom').oninput = () => {
  const z = +$('zoom').value;
  zoomPct = z <= fitPct ? 0 : z;
  applyZoom(true);
};
$('img').onload = computeFit;
window.onresize = computeFit;
// drag to pan when zoomed
(() => {
  const v = $('view'); let drag = null;
  v.onmousedown = e => { if (!zoomPct) return;
    drag = { x: e.clientX, y: e.clientY, l: v.scrollLeft, t: v.scrollTop };
    v.classList.add('dragging'); e.preventDefault(); };
  window.onmousemove = e => { if (!drag) return;
    v.scrollLeft = drag.l - (e.clientX - drag.x); v.scrollTop = drag.t - (e.clientY - drag.y); };
  window.onmouseup = () => { drag = null; v.classList.remove('dragging'); };
})();

// ---------- files ----------
function show() {
  if (idx < 0 || !files.length) {
    $('img').removeAttribute('src'); $('path').textContent = ''; $('count').textContent = 'No images';
    $('metaRow').style.display = 'none';
  } else {
    const f = files[idx];
    $('img').src = '/outputs/' + encodeURIComponent(f.name) + '?t=' + f.mtime;
    $('path').textContent = f.path;
    loadMeta(f.name);
    $('count').textContent = (idx + 1) + ' of ' + files.length;
  }
  $('prev').disabled = idx <= 0;
  $('next').disabled = idx < 0 || idx >= files.length - 1;
  $('del').disabled = idx < 0;
  $('useSeed').disabled = idx < 0;
}
let curMeta = null;
async function loadMeta(name) {
  const m = await call('/meta?name=' + encodeURIComponent(name));
  if (files[idx] && files[idx].name !== name) return;   // user moved on
  curMeta = m;
  if (!m.prompt) {
    $('meta').textContent = 'No prompt saved in this image.';
    $('reuse').style.display = 'none'; $('usePrompt').style.display = 'none';
  } else {
    const bits = [];
    if (m.width) bits.push(m.width + '×' + m.height);
    if (m.quality) bits.push(m.quality);
    if (m.steps) bits.push(m.steps + ' steps');
    if (m.seed != null) bits.push('seed ' + m.seed);
    if (m.created) bits.push(m.created);
    $('meta').textContent = 'Prompt: ' + m.prompt + (bits.length ? '\n' + bits.join(' · ') : '');
    $('reuse').style.display = ''; $('usePrompt').style.display = '';
  }
  $('metaRow').style.display = 'flex';
}
$('useSeed').onclick = () => {
  if (idx < 0) return;
  if (!curMeta || curMeta.seed == null) {
    $('status').textContent = 'No seed saved in ' + files[idx].name; return;
  }
  $('seed').value = curMeta.seed;
  $('status').textContent = 'Seed ' + curMeta.seed + ' loaded from ' + files[idx].name;
};
$('usePrompt').onclick = () => {
  if (!curMeta || !curMeta.prompt) return;
  $('prompt').value = curMeta.prompt;
  $('prompt').focus();
  $('status').textContent = 'Prompt loaded from ' + files[idx].name;
};
$('reuse').onclick = () => {
  const m = curMeta; if (!m) return;
  if (m.width) { $('w').value = m.width; $('h').value = m.height; }
  let q = m.quality;
  if (!q && m.steps) q = m.steps === 3 ? 'draft' : m.steps === 4 ? 'standard' : 'high';
  if (q) $('q').value = q;
  $('status').textContent = 'Settings loaded from ' + files[idx].name;
};
async function refresh(selectName) {
  files = await call('/list');
  if (!Array.isArray(files)) { $('status').textContent = files.error; files = []; }
  if (selectName) idx = files.findIndex(f => f.name === selectName);
  if (idx < 0 || idx >= files.length) idx = files.length - 1;
  show();
}
$('prev').onclick = () => { if (idx > 0) { idx--; show(); } };
$('next').onclick = () => { if (idx < files.length - 1) { idx++; show(); } };
$('del').onclick = async () => {
  const f = files[idx];
  if (!f || !confirm('Move this image to the Trash?\n\n' + f.path)) return;
  const d = await call('/delete', { name: f.name });
  if (d.error) { $('status').textContent = 'Delete failed:\n' + d.error; return; }
  $('status').textContent = 'Moved to Trash: ' + f.name;
  const keep = idx;
  files = await call('/list');
  if (!Array.isArray(files)) { $('status').textContent = files.error; files = []; }
  idx = Math.min(keep, files.length - 1);
  show();
};

// ---------- generate / progress / stop ----------
function fmt(s) {
  if (s == null) return '?';
  s = Math.max(0, Math.round(s));
  return s >= 60 ? Math.floor(s / 60) + ' min ' + String(s % 60).padStart(2, '0') + ' s' : s + ' s';
}
let polling = null;
function setRunning(on) {
  $('go').disabled = on; $('stop').disabled = !on;
  $('progress').style.display = on ? 'flex' : 'none';
  if (on) {
    zoomPct = 0; applyZoom();              // overlay needs the unscrolled view
    $('img').removeAttribute('src');       // clear the old picture while the new one is made
    $('path').textContent = ''; $('count').textContent = '';
    $('metaRow').style.display = 'none';
  }
}
async function poll() {
  let p;
  p = await call('/progress'); if (p.error && p.running === undefined) return;
  const multi = (p.count || 1) > 1;
  const lines = [];
  if (multi) lines.push('Image ' + (p.index || 1) + ' of ' + p.count + '   (' + p.done + ' finished)');
  lines.push((p.detail || '') + (p.seed != null ? ', seed ' + p.seed : ''));
  lines.push('Phase:      ' + (p.phase || ''));
  if (p.step != null && p.total) lines.push('Step:       ' + p.step + ' / ' + p.total);
  const rem = r => r > 0 ? '~' + fmt(r) : 'any moment (past estimate)';
  if (multi) {
    lines.push('', 'This image');
    lines.push('  Elapsed:    ' + fmt(p.img_elapsed));
    if (p.img_est_total != null) {
      lines.push('  Est. total: ' + fmt(p.img_est_total));
      lines.push('  Remaining:  ' + rem(p.img_remaining));
    }
    lines.push('', 'All ' + p.count + ' images');
  }
  const ind = multi ? '  ' : '';
  lines.push(ind + 'Elapsed:    ' + fmt(p.elapsed));
  if (p.est_total != null) {
    lines.push(ind + 'Est. total: ' + fmt(p.est_total));
    lines.push(ind + 'Remaining:  ' + rem(p.remaining));
  } else {
    lines.push(ind + 'Est. total: no estimate yet (first run at this setting)');
  }
  if (p.basis) lines.push('', p.basis);
  $('progText').textContent = lines.join('\n');
  if (!p.running) {
    clearInterval(polling); polling = null; setRunning(false);
    const n = p.done || 0;
    if (p.error) {
      $('status').textContent = (p.stopped ? 'Stopped.' : 'Error:\n' + p.error) +
        (n ? '\n' + n + ' image(s) finished before that.' : '');
    } else {
      $('w').value = p.result.width; $('h').value = p.result.height;
      $('status').textContent = 'Done: ' + n + ' image(s) in ' + fmt(p.elapsed) + ' (' + p.detail + ')';
    }
    if (n) await refresh(p.result.name); else show();
  }
}
$('go').onclick = async () => {
  const prompt = $('prompt').value.trim();
  if (!prompt) { $('status').textContent = 'Type a description first.'; return; }
  const d = await call('/generate', ({ prompt, width: +$('w').value, height: +$('h').value,
                           quality: $('q').value, seed: parseInt($('seed').value),
                           count: +$('count').value || 1 }));
  if (d.error) { $('status').textContent = 'Error:\n' + d.error; return; }
  $('status').textContent = '';
  $('progText').textContent = 'Starting...';
  setRunning(true);
  polling = setInterval(poll, 500);
};
$('stop').onclick = async () => {
  $('stop').disabled = true;
  $('status').textContent = 'Stopping...';
  const d = await call('/stop', {}); if (d.error) $('status').textContent = d.error;
};

refresh();
// if a job is already running (page reloaded), pick it up
call('/progress').then(p => {
  if (p.running) { setRunning(true); polling = setInterval(poll, 500); }
});
</script></body></html>"""


# ---------------- helpers ----------------
def snap(v):
    """MOSS needs multiples of 16, 256-1536 px."""
    v = int(round(int(v) / 16) * 16)
    return max(256, min(1536, v))


def backend_running():
    try:
        url = f"http://127.0.0.1:{BACKEND_PORT}/sdcpp/v1/capabilities"
        with urllib.request.urlopen(url, timeout=2) as r:
            return b"MOSS-Image-SFT" in r.read()
    except Exception:
        return False


def list_images():
    OUTPUTS.mkdir(exist_ok=True)
    fs = sorted(OUTPUTS.glob("*.png"), key=lambda f: f.stat().st_mtime)
    return [{"name": f.name, "path": str(f), "mtime": int(f.stat().st_mtime)} for f in fs]


def safe_output(name):
    f = OUTPUTS / Path(str(name)).name
    if not (f.is_file() and f.suffix.lower() == ".png" and f.parent == OUTPUTS):
        raise ValueError(f"not an image in outputs/: {name}")
    return f


def move_to_trash(f):
    # Finder puts it in the Trash (recoverable). macOS may ask once to let Terminal control Finder.
    script = f'tell application "Finder" to delete (POSIX file "{f}" as alias)'
    p = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip() or "Finder refused to move the file")


# ---------------- prompt stored inside the PNG ----------------
META_KEY = "moss_gui"   # our own iTXt chunk: JSON with prompt and settings


def png_texts(path):
    """Return {keyword: text} for tEXt / zTXt / iTXt chunks."""
    out = {}
    with open(path, "rb") as fh:
        data = fh.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return out
    i = 8
    while i + 8 <= len(data):
        n, typ = struct.unpack(">I4s", data[i:i + 8])
        body = data[i + 8:i + 8 + n]
        i += 12 + n
        try:
            if typ == b"tEXt":
                k, v = body.split(b"\0", 1)
                out[k.decode("latin-1")] = v.decode("latin-1")
            elif typ == b"zTXt":
                k, v = body.split(b"\0", 1)
                out[k.decode("latin-1")] = zlib.decompress(v[1:]).decode("latin-1")
            elif typ == b"iTXt":
                k, rest = body.split(b"\0", 1)
                comp, rest = rest[0], rest[2:]
                _lang, rest = rest.split(b"\0", 1)
                _tk, v = rest.split(b"\0", 1)
                out[k.decode("latin-1")] = (zlib.decompress(v) if comp else v).decode("utf-8", "replace")
        except Exception:
            pass
        if typ == b"IEND":
            break
    return out


def png_add_text(path, key, text):
    """Insert a UTF-8 iTXt chunk just before IEND (replacing an older one with the same key)."""
    with open(path, "rb") as fh:
        data = fh.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return
    chunks, i = [], 8
    while i + 8 <= len(data):
        n, typ = struct.unpack(">I4s", data[i:i + 8])
        raw = data[i:i + 12 + n]
        if not (typ == b"iTXt" and data[i + 8:i + 8 + n].split(b"\0", 1)[0] == key.encode()):
            chunks.append((typ, raw))
        i += 12 + n
    body = key.encode("latin-1") + b"\0\0\0\0\0" + text.encode("utf-8")
    new = struct.pack(">I", len(body)) + b"iTXt" + body + struct.pack(">I", zlib.crc32(b"iTXt" + body))
    parts = [data[:8]]
    for typ, raw in chunks:
        if typ == b"IEND":
            parts.append(new)
        parts.append(raw)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(b"".join(parts))
    os.replace(tmp, path)


def read_meta(path):
    """Prompt and settings for an image: ours first, else sd-cli's 'parameters' text."""
    t = png_texts(path)
    if META_KEY in t:
        try:
            m = json.loads(t[META_KEY])
            m["source"] = "moss_gui"
            return m
        except Exception:
            pass
    par = t.get("parameters")
    if par:
        m = {"source": "parameters", "raw": par}
        lines = par.split("\n")
        prompt_lines = []
        for ln in lines:
            if ln.startswith("Negative prompt:") or re.match(r"^Steps: \d+", ln):
                break
            prompt_lines.append(ln)
        m["prompt"] = re.sub(r"<lora:[^>]*>", "", "\n".join(prompt_lines)).strip()
        for key, rx in (("steps", r"Steps: (\d+)"), ("seed", r"Seed: (-?\d+)")):
            mm = re.search(rx, par)
            if mm:
                m[key] = int(mm.group(1))
        mm = re.search(r"Size: (\d+)x(\d+)", par)
        if mm:
            m["width"], m["height"] = int(mm.group(1)), int(mm.group(2))
        return m
    return {}


# ---------------- time estimates ----------------
def load_history():
    try:
        return json.loads(HISTORY.read_text())
    except Exception:
        return []


def save_run(rec):
    h = load_history()
    h.append(rec)
    try:
        HISTORY.write_text(json.dumps(h[-200:]))
    except Exception:
        pass


def estimate(quality, steps, mp, backend):
    """Estimate from past runs with the same quality family and backend mode.
    Model: total = pre + steps * mp * rate + post (pre/post from runs that reported steps)."""
    family = "high" if quality == "high" else quality
    runs = [r for r in load_history() if r["family"] == family and r["backend"] == backend][-8:]
    if not runs:
        return None, None
    rates = [(r["total"] - r.get("pre", 0) - r.get("post", 0)) / (r["steps"] * r["mp"]) for r in runs]
    rate = sorted(rates)[len(rates) // 2]
    pres = [r["pre"] for r in runs if "pre" in r]
    posts = [r["post"] for r in runs if "post" in r]
    pre = sorted(pres)[len(pres) // 2] if pres else 0
    post = sorted(posts)[len(posts) // 2] if posts else 0
    est = pre + steps * mp * rate + post
    return est, {"rate": rate, "pre": pre, "post": post, "n": len(runs)}


# ---------------- the job ----------------
class Job:
    def __init__(self):
        self.lock = threading.Lock()
        self.state = {"running": False}
        self.img = {}
        self.proc = None
        self.stopped = False

    def start(self, data):
        prompt = str(data["prompt"]).strip()
        if not prompt:
            raise ValueError("Type a description first.")
        w, h = snap(data["width"]), snap(data["height"])
        if w * h > 1_150_000:
            raise ValueError(f"{w}×{h} is too big. Keep width × height under about 1.1 megapixels.")
        quality = data.get("quality", "standard")
        if quality not in ("draft", "standard", "high"):
            raise ValueError("quality must be draft, standard or high")
        steps = QUALITY_STEPS[quality]
        count = max(1, min(50, int(data.get("count", 1))))
        seed = data.get("seed", -1)
        seed = -1 if seed in (None, "") else int(seed)
        if seed < -1 or seed > 2**31 - 1:
            raise ValueError("Seed must be -1 (random) or a whole number from 0 to 2147483647.")
        with self.lock:
            if self.state.get("running"):
                raise ValueError("Already generating. Wait, or press Stop.")
            self.stopped = False
            self.img = {}
            self.state = {"running": True, "phase": "starting", "start": time.time(),
                          "count": count, "index": 0, "done": [], "times": [],
                          "detail": f"{quality}, {steps} steps"}
        threading.Thread(target=self.run, args=(prompt, w, h, quality, steps, count, seed), daemon=True).start()

    def run(self, prompt, w, h, quality, steps, count, seed):
        st = self.state
        try:
            backend = backend_running()
            mp = w * h / 1e6
            est, model = estimate(quality, steps, mp, backend)
            st.update(steps=steps, est=est, model=model, backend=backend, width=w, height=h)
            OUTPUTS.mkdir(exist_ok=True)
            for i in range(1, count + 1):
                if self.stopped:
                    break
                st["index"] = i
                # random: pick the seed here so it's always known and saved; fixed: seed, seed+1, ...
                s_i = random.randint(0, 2**31 - 1) if seed < 0 else (seed + i - 1) % 2**31
                st["seed"] = s_i
                name = self.run_one(prompt, w, h, quality, steps, backend, mp, s_i)
                st["done"].append(name)
                st["result"] = {"name": name, "width": w, "height": h}
            if self.stopped:
                raise RuntimeError("stopped")
            st.update(phase="done", end=time.time())
        except Exception as e:
            st.update(error=str(e), stopped=self.stopped, phase="stopped" if self.stopped else "failed",
                      end=time.time())
        finally:
            self.proc = None
            st["running"] = False

    def run_one(self, prompt, w, h, quality, steps, backend, mp, seed):
        st = self.state
        img = self.img = {"start": time.time()}
        start = img["start"]
        st["phase"] = "loading model / encoding prompt" if not backend else "sending to backend"
        cmd = [str(GENERATE), prompt, str(w), str(h), str(seed), quality]
        env = dict(os.environ, PYTHONUNBUFFERED="1", MOSS_PORT=str(BACKEND_PORT),
                   MOSS_SERVER=f"http://127.0.0.1:{BACKEND_PORT}")   # never a remote server
        self.proc = subprocess.Popen(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     env=env, start_new_session=True)
        if self.stopped:          # Stop pressed between images
            self.stop()
        tail = b""
        buf = b""
        while True:
            chunk = self.proc.stdout.read1(4096) if hasattr(self.proc.stdout, "read1") \
                else self.proc.stdout.read(256)
            if not chunk:
                break
            tail = (tail + chunk)[-4000:]
            buf += chunk
            parts = re.split(rb"[\r\n]", buf)
            buf = parts.pop()
            for line in parts:
                self.parse(line.decode("utf-8", "replace"))
            if len(buf) > 2000:
                self.parse(buf.decode("utf-8", "replace"))
                buf = b""
        self.parse(buf.decode("utf-8", "replace"))
        rc = self.proc.wait()
        if self.stopped:
            raise RuntimeError("stopped")
        if rc != 0:
            raise RuntimeError(tail.decode("utf-8", "replace")[-2000:] or f"exit code {rc}")
        new = [f for f in OUTPUTS.glob("*.png")
               if f.stat().st_mtime >= start - 1 and f.name not in st["done"]]
        if not new:
            raise RuntimeError("Finished but no new PNG appeared in outputs/.\n"
                               + tail.decode("utf-8", "replace")[-1500:])
        f = max(new, key=lambda f: f.stat().st_mtime)
        end = time.time()
        st["times"].append(end - start)
        try:
            meta = {"prompt": prompt, "width": w, "height": h, "quality": quality, "steps": steps,
                    "seed": seed}
            meta["created"] = time.strftime("%Y-%m-%d %H:%M:%S")
            png_add_text(f, META_KEY, json.dumps(meta, ensure_ascii=False))
        except Exception:
            pass                                     # never lose the image over its label
        rec = {"family": quality, "backend": backend, "steps": steps, "mp": mp, "total": end - start}
        if img.get("first_step_t") and img.get("last_step_t") and img.get("step") == steps:
            per = img.get("live_rate") or 0
            rec["pre"] = max(0.0, img["first_step_t"] - start - per * img.get("first_step", 1))
            rec["post"] = max(0.0, end - img["last_step_t"])
        save_run(rec)
        return f.name

    def parse(self, line):
        st, img = self.state, self.img
        for m in STEP_RE.finditer(line):
            s, t = int(m.group(1)), int(m.group(2))
            if t != st.get("steps") or s < 1 or s < img.get("step", 0):
                continue  # ignore model-loading progress bars and stray numbers
            now = time.time()
            if "first_step_t" not in img:
                img["first_step_t"], img["first_step"] = now, s
            elif s > img["first_step"]:
                img["live_rate"] = (now - img["first_step_t"]) / (s - img["first_step"])
            if s != img.get("step"):
                img["last_step_t"] = now
            img["step"] = s
            st["phase"] = "sampling" if s < t else "decoding image"

    def progress(self):
        st, img = dict(self.state), dict(self.img)
        if "start" not in st:
            return {"running": False}
        running = st.get("running")
        now = st.get("end") or time.time()
        out = {k: st.get(k) for k in ("running", "phase", "detail", "error", "stopped", "result",
                                      "count", "index", "seed")}
        out["done"] = len(st.get("done", []))
        out["elapsed"] = now - st["start"]
        steps, model, est = st.get("steps"), st.get("model"), st.get("est")
        step = img.get("step")
        out["step"], out["total"] = step, steps
        times = st.get("times", [])
        # per-image estimate: this batch's finished images beat history
        per_image = sum(times) / len(times) if times else est
        img_elapsed = (now - img["start"]) if img.get("start") else 0
        out["img_elapsed"] = img_elapsed
        post = (model or {}).get("post", 0)
        img_rem = None
        if step and steps and img.get("live_rate"):
            since_last = time.time() - img["last_step_t"]
            img_rem = max(0.0, img["live_rate"] * (steps - step) - since_last) + post
            basis = f"From the live step rate ({img['live_rate']:.1f} s/step)"
            if not model and not times:
                basis += "; image decode time not known yet"
        elif per_image is not None:
            img_rem = per_image - img_elapsed
            basis = (f"From {len(times)} image(s) finished in this batch" if times
                     else f"From {model['n']} past run(s) at this setting")
        else:
            basis = "Times are recorded after each run; estimates start with the next one"
        if img_rem is not None:
            out["img_remaining"] = img_rem
            out["img_est_total"] = img_elapsed + max(0.0, img_rem)
            left = (st.get("count", 1) - st.get("index", 1))
            if per_image is None:
                per_image = out["img_est_total"]
            rem = max(0.0, img_rem) + left * per_image
            out["remaining"] = rem if img_rem > 0 or left else img_rem
            out["est_total"] = out["elapsed"] + rem
        out["basis"] = basis
        if not running:
            out["remaining"] = 0
            out["img_remaining"] = 0
        return out

    def stop(self):
        p = self.proc
        if not p:
            return
        self.stopped = True
        self.state["phase"] = "stopping"
        try:
            # SIGINT lets moss_client.py cancel its backend job before exiting
            os.killpg(p.pid, signal.SIGINT)
        except ProcessLookupError:
            return

        def force():
            time.sleep(5)
            if p.poll() is None:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        threading.Thread(target=force, daemon=True).start()


JOB = Job()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, obj):
        self.send(200, json.dumps(obj).encode(), "application/json")

    def body(self):
        return json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")

    def local_only(self, post=False):
        """Refuse anything not from this GUI's own page on this Mac."""
        ok_hosts = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
        if self.headers.get("Host") not in ok_hosts:          # blocks DNS-rebinding tricks
            return False
        origin = self.headers.get("Origin")
        if origin and origin not in {f"http://{h}" for h in ok_hosts}:
            return False
        if post and self.headers.get("X-Moss-GUI") != "1":      # other sites can't set this header
            return False
        return True

    def do_GET(self):
        if not self.local_only():
            return self.send(403, b"forbidden", "text/plain")
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            return self.send(200, PAGE.encode(), "text/html; charset=utf-8")
        if path == "/favicon.ico":
            return self.send(204, b"", "image/x-icon")
        if path == "/list":
            return self.send_json(list_images())
        if path == "/meta":
            from urllib.parse import parse_qs
            q = parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "")
            try:
                return self.send_json(read_meta(safe_output(q.get("name", [""])[0])))
            except ValueError as e:
                return self.send_json({"error": str(e)})
        if path == "/progress":
            return self.send_json(JOB.progress())
        if path.startswith("/outputs/"):
            try:
                f = safe_output(unquote(path[len("/outputs/"):]))
                return self.send(200, f.read_bytes(), "image/png")
            except ValueError:
                pass
        self.send(404, b"not found", "text/plain")

    def do_POST(self):
        if not self.local_only(post=True):
            return self.send(403, b"forbidden", "text/plain")
        try:
            if self.path == "/generate":
                JOB.start(self.body())
                return self.send_json({"ok": True})
            if self.path == "/stop":
                JOB.stop()
                return self.send_json({"ok": True})
            if self.path == "/delete":
                move_to_trash(safe_output(self.body()["name"]))
                return self.send_json({"ok": True})
            self.send(404, b"not found", "text/plain")
        except Exception as e:
            self.send_json({"error": str(e)})


if __name__ == "__main__":
    if not GENERATE.exists():
        raise SystemExit(f"generate.sh not found in {HERE}. Put moss_gui.py in the moss-image-mac folder.")
    srv = None
    for attempt in range(2):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
            break
        except OSError as e:
            if e.errno not in (48, 98) or attempt:   # 48 = in use (macOS), 98 = Linux
                raise SystemExit(f"Port {PORT} is still in use by another program. Close it and try again.")
            # An older copy of this GUI is probably still running: stop it, but nothing else.
            pids = subprocess.run(["lsof", "-ti", f"tcp:{PORT}", "-sTCP:LISTEN"],
                                  capture_output=True, text=True).stdout.split()
            killed = False
            for pid in pids:
                cmd = subprocess.run(["ps", "-o", "command=", "-p", pid],
                                     capture_output=True, text=True).stdout
                if "moss_gui.py" in cmd and int(pid) != os.getpid():
                    os.kill(int(pid), signal.SIGTERM)
                    killed = True
            if not killed:
                raise SystemExit(f"Port {PORT} is in use by another program (not moss_gui.py).")
            print("Stopped an older copy of the GUI that was still running.")
            time.sleep(1.5)
    url = f"http://127.0.0.1:{PORT}"
    print(f"MOSS GUI running at {url}  (Ctrl-C to stop)")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        JOB.stop()
