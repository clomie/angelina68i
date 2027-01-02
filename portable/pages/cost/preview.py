"""費用のページを、単体で開ける HTML にする。引数に dark を付けると暗い配色にする。

page.html は Claude のアーティファクト (Data 型) の中で動くように書いてある。その中で使える dash の関数と配色を、このページが使う分だけまねる。
"""

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parents[1] / 'output/pages/cost'
D = {n: json.loads((OUT / f'{n}.json').read_text())['rows'] for n in ('options', 'boards', 'parts', 'shopping', 'extra', 'items', 'drawing')}
dark = 'dark' in sys.argv
css = (
    '--color-bg:#191919;--color-fg:#efefef;--color-fg-muted:#9c9c9c;--color-border-line:#383838;--cds-chart-muted:#5e5e5e;--cds-surface-popover:#303030;--cds-border:#ffffff22;'
    if dark
    else '--color-bg:#fff;--color-fg:#1b1b1b;--color-fg-muted:#666;--color-border-line:#ddd;--cds-chart-muted:#c2c2c2;--cds-surface-popover:#fff;--cds-border:#00000022;'
) + '--cds-shadow-popover:0 8px 24px #0000001f;--font-anthropic-serif:Georgia,serif;'
css += ''.join(f'--chart-{i}:{c};' for i, c in enumerate(['#338ced', '#e76624', '#00a888'] if dark else ['#257de0', '#f47230', '#00b894']))
colors = [f'var(--chart-{i})' for i in range(3)]
stub = """const draws={},calcs={};window.dash={colors:COLORS,data:k=>({status:'ok',data:calcs[k]?calcs[k].fn(...calcs[k].inputs.map(i=>D[i])):D[k]}),calc(n,c){calcs[n]=c},
draw(n,f){if(f)draws[n]=f;document.querySelectorAll(`[data-draw="${n}"]`).forEach(e=>draws[n](e))}};
window.check=()=>{const bad=[];document.querySelectorAll('[data-where]').forEach(e=>{const rows=dash.data(e.dataset.source).data,[c,v]=e.dataset.where.split('=').map(decodeURIComponent),hit=rows.filter(r=>String(r[c])===v);
if(hit.length!==1||String(hit[0][e.dataset.field]).replace(/[, ]/g,'')!==e.textContent.replace(/[, ]/g,''))bad.push(e.outerHTML)});return {marks:document.querySelectorAll('[data-where]').length,bad,wide:document.documentElement.scrollWidth-innerWidth}};""".replace(
    'COLORS', json.dumps(colors)
)
(OUT / 'index.html').write_text(
    '<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><title>3分割キーボードの費用</title><meta name="viewport" content="width=device-width"><style>:root{'
    + css
    + '}body{margin:0;padding:20px;font-family:sans-serif;background:var(--color-bg);color:var(--color-fg)}</style><script src="https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js"></script><script>const D='
    + json.dumps(D, ensure_ascii=False).replace('</', '<\\/')
    + ';'
    + stub
    + '</script></head><body><div id="dash-root">'
    + (HERE / 'page.html').read_text(encoding='utf-8')
    + '</div></body></html>'
)
