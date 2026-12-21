"""Generate a self-contained side-by-side reader for the recorded trials."""

import json
from html import escape
from pathlib import Path

import yaml

from .report import metrics, verify
from .run import LABELS, SKILLS


def render(text, graph):
    t, g = verify(text, "text"), verify(graph, "graph")
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SkillGraph · Paired runs</title>
<style>
*{box-sizing:border-box}body{margin:0 auto;padding:38px 5%;max-width:1210px;background:#f6f7fa;color:#14263f;font:16px/1.5 system-ui,sans-serif}
header{border-top:5px solid #14263f;padding-top:20px}h1{font-size:clamp(28px,5vw,52px);letter-spacing:-.04em;margin:12px 0}
h2{font-size:18px;margin:6px 0}h3{margin:0 0 10px}p{margin:10px 0}a{color:#17665b}
small,summary{font-weight:600}small{color:#59677c;text-transform:uppercase;letter-spacing:.08em}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
article{border:1px solid #dfe4ea;border-top:4px solid #956009;background:#fff;border-radius:8px;padding:18px;overflow-wrap:anywhere}
article+article{border-top-color:#107264}section{margin:32px 0;border-top:1px solid #c9d1db;padding-top:14px}
b{font-variant-numeric:tabular-nums}summary{cursor:pointer;padding:7px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;background:#eef2f6;padding:12px;border-radius:6px}
nav{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:24px 0}
select{font:inherit;padding:8px;background:white;border-radius:6px}label{cursor:pointer}
.good,.bad{font-size:14px;border-radius:5px;padding:4px 7px;display:inline-block;margin:2px 0}
.good{color:#125648;background:#e1f4ec}.bad{color:#822e25;background:#fce6e3}
.stats{display:flex;flex-wrap:wrap;gap:12px}.stats b{font-size:25px;display:block}
@media(max-width:620px){.grid{gap:7px}article{padding:10px}body{padding:18px 3%;font-size:14px}}
</style>
<header><small>SkillGraph / paired runs / v1</small><h1>Who chooses the next tool?</h1>
<p>20 synthetic cases · Qwen2.5-7B-Instruct-4bit · greedy decoding · one trial per arm</p>
<p>The same model gives a final label in both arms. Only the text arm uses model calls to route tools. Graph rules were hand-authored. Timings include model latency and local work.</p></header>
<div class="grid">"""
    for arm, rows in [("Text · model routing", t), ("Graph · YAML routing", g)]:
        m = metrics(list(rows.values()))
        page += f'<article><h3>{arm}</h3><div class="stats">'
        for v, label in zip(
            m[:4], ["Exact trace", "Right answer", "Both", "Model calls"]
        ):
            page += (
                f"<div><b>{v}{'/20' if label != 'Model calls' else ''}</b>{label}</div>"
            )
        page += f"</div><p>{m[4] + m[5]:,} tokens · {m[6]} s</p></article>"
    page += '</div><nav><select aria-label="Skill" id="skill"><option value="">All skills</option>'
    page += "".join(f"<option>{s}</option>" for s in LABELS)
    page += '</select><label><input id="diff" type="checkbox"> Only different outcomes or routes</label><span id="count"></span></nav>'

    def panel(title, r):
        steps = " → ".join(h["op"] for h in r["history"]) or "No tool completed"
        tags = " ".join(
            f'<span class="{"good" if r[k] else "bad"}">{s} {"✓" if r[k] else "×"}</span>'
            for k, s in [("trace_ok", "Route"), ("answer_ok", "Label")]
        )
        outputs = "".join("<li>" + escape(c["raw"]) + "</li>" for c in r["calls"])
        return f"<article><small>{title}</small><h2>{escape(r['label'])}</h2>{tags}<p>{escape(steps)}</p><p>{escape(r['status'])} · {len(r['calls'])} calls · {r['seconds']:.1f} s</p><details><summary>Model outputs</summary><ol>{outputs}</ol></details><details><summary>Observations</summary><pre>{escape(json.dumps(r['history'], indent=2))}</pre></details></article>"

    for s in LABELS:
        for c in yaml.safe_load((SKILLS / s / "cases.yaml").read_text()):
            key = s, c["id"]
            a, b = t[key], g[key]
            diff = any(a[k] != b[k] for k in ("history", "status", "label"))
            page += (
                f'<section data-skill="{s}" data-diff="{int(diff)}"><small>{s} · case {key[1]}</small><h2>Expected {escape(c["expected"])}</h2><details><summary>Input and expected trace</summary><pre>{escape(json.dumps(c, indent=2))}</pre></details><div class="grid">'
                + panel("Text", a)
                + panel("Graph", b)
                + "</div></section>"
            )
    return (
        page
        + """<footer><a href="https://github.com/tdesc/SkillGraph/blob/main/benchmarks/PROTOCOL.md">Protocol and limitations</a></footer>
<script>
function filter(){
let n=0;
const skill=document.querySelector('#skill').value, diff=document.querySelector('#diff').checked;
for(const s of document.querySelectorAll('section')){
s.hidden=!!((skill&&s.dataset.skill!==skill)||(diff&&s.dataset.diff==='0'));
if(!s.hidden)n++;
}
document.querySelector('#count').textContent=n+' of 20 cases';
}
document.querySelector('nav').addEventListener('change',filter);
filter();
</script></html>"""
    )


if __name__ == "__main__":
    root = Path(__file__).parent
    print(render(root / "text.jsonl", root / "graph.jsonl"))
