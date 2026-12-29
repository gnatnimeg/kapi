"""Writes preview.html: every state of Kapi, drawn by the mod's own sprite.js."""
import pathlib
import re

root = pathlib.Path(__file__).resolve().parent.parent
hooks = root / 'kapi' / 'hooks'
js = (hooks / 'frames.js').read_text(encoding='utf-8') + '\n' + (hooks / 'sprite.js').read_text(encoding='utf-8')
js = re.sub(r'^import .*$', '', js, flags=re.M)
js = re.sub(r'^export ', '', js, flags=re.M)

page = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Kapi - preview sprite</title>
<style>
 body{margin:0;padding:24px;font:14px/1.4 system-ui,sans-serif;background:#f4f1ea;color:#2a2420}
 h1{font-size:18px;margin:0 0 4px} p{margin:0 0 16px;color:#6a5f55}
 .row{display:flex;flex-wrap:wrap;gap:14px}
 .card{border-radius:12px;padding:12px 12px 8px;text-align:center;min-width:150px}
 .light{background:#fff;border:1px solid #e4ddd2}
 .dark{background:#26262b;color:#ddd;border:1px solid #3a3a40}
 .card b{display:block;margin-top:6px} .card span{font-size:12px;opacity:.7}
 h2{font-size:14px;margin:18px 0 8px}
 .sizes{display:flex;gap:18px;align-items:flex-end}
 .sizes div{text-align:center;font-size:12px}
 img{image-rendering:pixelated;display:block;margin:0 auto}
</style></head><body>
<h1>Kapi &mdash; preview of every state</h1>
<p>Drawn directly by the mod's own code (one SVG pixel at a time). The animations play by themselves.</p>
<div id="app"></div>
<script>
__JS__
const LABEL = {
  idle: ['Idle', 'slow breathing + blinking'],
  working: ['Working', 'typing on the calculator, "..."'],
  success: ['Success', 'little jump + stars'],
  error: ['Error', 'sitting and sulking + rain'],
  roam: ['Roam', 'walks left and right after a long idle'],
};
const url = s => 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(s);
let html = '';
for (const theme of ['light', 'dark']) {
  html += `<h2>${theme === 'light' ? 'Light' : 'Dark'} background</h2><div class="row">`;
  for (const st of STATES) {
    html += `<div class="card ${theme}"><img src="${url(kapiSvg(st, theme === 'light' ? 3 : 2))}" alt="${st}">` +
      `<b>${LABEL[st][0]}</b><span>${LABEL[st][1]}</span></div>`;
  }
  html += '</div>';
}
html += '<h2>Sizes (small / medium / large)</h2><div class="sizes">';
for (const [name, s] of Object.entries(SIZES)) {
  html += `<div><img src="${url(kapiSvg('idle', s))}" alt="${name}">${name}</div>`;
}
html += '</div>';
document.getElementById('app').innerHTML = html;
</script>
</body></html>
"""
out = root / 'preview.html'
out.write_text(page.replace('__JS__', js), encoding='utf-8')
print(out)
