#!/usr/bin/env python3
"""生成单页 HTML 证据卡：结论、证据表、任务时间线、路线对比。

输入是一个 JSON，字段见 --help 或项目 reports/ 下的示例。
"""

import argparse
import html
import json
import os
import sys
from datetime import datetime

COLORS = {
    "upload_ms": "#4C78A8",
    "inference_ms": "#F58518",
    "return_ms": "#54A24B",
    "link_wait_ms": "#BAB0AC",
}
STAGE_LABELS = {
    "upload_ms": "上传",
    "inference_ms": "推理",
    "return_ms": "回传",
    "link_wait_ms": "链路等待",
}
BOTTLENECK_LABELS = {
    "upload_ms": "上传",
    "inference_ms": "推理",
    "return_ms": "回传",
    "link_wait_ms": "断链等待",
}

STYLE = """
:root { --ink:#1f2933; --muted:#616e7c; --line:#e4e7eb; --bg:#f7f9fb; }
* { box-sizing: border-box; }
body { margin:0; padding:40px 32px 56px; background:var(--bg); color:var(--ink);
       font-family: "Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif; line-height:1.65; }
.wrap { max-width: 980px; margin:0 auto; background:#fff; border:1px solid var(--line);
        border-radius:14px; padding:40px 44px; }
h1 { font-size:26px; margin:0 0 6px; }
.meta { color:var(--muted); font-size:13px; margin-bottom:24px; }
.conclusion { background:#eef4fb; border-left:4px solid #4C78A8; padding:16px 18px;
              border-radius:6px; font-size:15px; margin-bottom:28px; }
h2 { font-size:17px; margin:30px 0 12px; padding-bottom:6px; border-bottom:1px solid var(--line); }
table { width:100%; border-collapse:collapse; font-size:13.5px; }
th, td { text-align:left; padding:9px 10px; border-bottom:1px solid var(--line); vertical-align:top; }
th { background:#f2f5f8; font-weight:600; color:#3e4c59; }
.tag { display:inline-block; padding:1px 8px; border-radius:10px; background:#e4e7eb;
       font-size:12px; color:#3e4c59; }
.bar-row { display:flex; align-items:center; gap:10px; margin:8px 0; font-size:13px; }
.bar-label { width:64px; color:var(--muted); flex:none; }
.bar-track { flex:1; height:22px; background:#f0f2f4; border-radius:4px; display:flex; overflow:hidden; }
.seg { height:100%; }
.bar-value { width:96px; text-align:right; flex:none; color:var(--muted); }
.legend { display:flex; gap:18px; font-size:12.5px; color:var(--muted); margin-top:10px; }
.dot { display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:5px; }
.late { color:#c0392b; font-weight:600; }
.ok { color:#2f855a; }
ul { margin:8px 0 0 20px; padding:0; }
li { margin:4px 0; }
footer { margin-top:34px; color:var(--muted); font-size:12px; border-top:1px solid var(--line); padding-top:12px; }
"""


def esc(value) -> str:
    return html.escape("" if value is None else str(value))


def render(cfg: dict) -> str:
    tasks = cfg.get("tasks", [])
    max_total = max([float(t.get("total_ms", 0)) for t in tasks] or [1.0]) or 1.0

    bars = []
    for t in tasks:
        segs = []
        for key in ("upload_ms", "inference_ms", "link_wait_ms", "return_ms"):
            value = float(t.get(key, 0))
            if value <= 0:
                continue
            width = value / max_total * 100
            segs.append(f'<div class="seg" style="width:{width:.3f}%;background:{COLORS[key]}"></div>')
        status = '<span class="ok">按时</span>' if t.get("on_time") else '<span class="late">超时</span>'
        bottleneck = BOTTLENECK_LABELS.get(t.get("bottleneck_stage"), t.get("bottleneck_stage", ""))
        bars.append(
            '<div class="bar-row">'
            f'<div class="bar-label">{esc(t.get("id"))}</div>'
            f'<div class="bar-track">{"".join(segs)}</div>'
            f'<div class="bar-value">{float(t.get("total_ms", 0)):.0f} ms</div>'
            f'<div style="width:120px;flex:none">{status} · 瓶颈 {esc(bottleneck)}</div>'
            '</div>'
        )

    legend = "".join(
        f'<span><span class="dot" style="background:{COLORS[k]}"></span>{STAGE_LABELS[k]}</span>'
        for k in ("upload_ms", "inference_ms", "link_wait_ms", "return_ms")
    )

    evidence_rows = "".join(
        f'<tr><td><span class="tag">{esc(e.get("id"))}</span></td>'
        f'<td>{esc(e.get("claim"))}</td><td>{esc(e.get("source"))}</td>'
        f'<td>{esc(e.get("boundary"))}</td></tr>'
        for e in cfg.get("evidence", [])
    ) or '<tr><td colspan="4">未提供证据条目</td></tr>'

    route_cols = cfg.get("route_columns") or ["路线", "按时送达", "断链恢复", "部署成本", "主要风险"]
    route_rows = "".join(
        "<tr>" + "".join(f"<td>{esc(r.get(c, ''))}</td>" for c in cfg.get("route_keys") or []) + "</tr>"
        for r in cfg.get("routes", [])
    )
    if not route_rows:
        route_rows = f'<tr><td colspan="{len(route_cols)}">未提供路线对比</td></tr>'

    assumptions = "".join(f"<li>{esc(a)}</li>" for a in cfg.get("assumptions", []))

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(cfg.get('title', cfg.get('case_id', '证据卡')))}</title>
<style>{STYLE}</style></head>
<body><div class="wrap">
<h1>{esc(cfg.get('title', '低空链路证据卡'))}</h1>
<div class="meta">案例编号：{esc(cfg.get('case_id', ''))} ｜ 生成时间：{esc(cfg.get('generated_at', ''))}</div>
<div class="conclusion">{esc(cfg.get('conclusion', '尚未给出结论'))}</div>

<h2>证据</h2>
<table><thead><tr><th>编号</th><th>事实</th><th>来源</th><th>不能被用来证明</th></tr></thead>
<tbody>{evidence_rows}</tbody></table>

<h2>任务时间线</h2>
{''.join(bars) if bars else '<p>未提供任务。</p>'}
<div class="legend">{legend}</div>

<h2>路线对比</h2>
<table><thead><tr>{''.join(f'<th>{esc(c)}</th>' for c in route_cols)}</tr></thead>
<tbody>{route_rows}</tbody></table>

<h2>假设与边界</h2>
<ul>{assumptions or '<li>未列出</li>'}</ul>

<footer>{esc(cfg.get('footer', '本卡片由确定性工具生成；数字来自输入参数与公式，不代表现场实测。'))}</footer>
</div></body></html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="生成单页 HTML 证据卡")
    parser.add_argument("--input", required=True)
    parser.add_argument("--out", required=True, help="输出目录（必须不存在）")
    args = parser.parse_args()

    if os.path.exists(args.out):
        print(f"错误：输出目录已存在，请换一个新目录：{args.out}", file=sys.stderr)
        return 2

    with open(args.input, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)

    timeline_file = cfg.get("timeline_file")
    if timeline_file:
        with open(timeline_file, "r", encoding="utf-8") as fh:
            timeline = json.load(fh)
        cfg["tasks"] = timeline.get("tasks", [])
        cfg.setdefault("case_id", timeline.get("case_id", ""))

    cfg.setdefault("generated_at", datetime.now().strftime("%Y-%m-%d %H:%M"))

    os.makedirs(args.out)
    out_path = os.path.join(args.out, "casecard.html")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(render(cfg))

    print(json.dumps({"case_id": cfg.get("case_id"), "html": os.path.abspath(out_path)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
