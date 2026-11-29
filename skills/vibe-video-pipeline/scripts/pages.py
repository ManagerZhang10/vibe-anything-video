#!/usr/bin/env python3
"""每道工序交给人看的页面。都是单文件 HTML（图片内嵌），写到 <项目>/pages/，双击就能看。

    vk pages overview   [项目] [--title 片名]       # ①② 选题概览：一句话主线、事实表、幕列表、预计时长、逐句稿子
    vk pages storyboard [项目] [--video 成片.mp4]   # ③ 分镜页：每句一行，左边该句中点的真实画面，右边口播原文
    vk pages panel      [项目]                       # ④ 试映报告：vk viewer panel 存下的各角色原话 + 「哪句被几个人点名」

数据从哪来：
- overview：BRIEF.md 的「- 主题：」「- 主线：」两行，series.json 的 viewer_persona，materials/facts.md 的第一张表，
  materials/timing.json 的幕和句（② 定稿时重出一次，页尾列逐句稿子）。
- storyboard：默认用 `hyperframes snapshot --at <每句中点>` 从项目里的真实 composition 截图（不用先渲染）；
  给 --video 就改从成片取帧。timing.json 每句可选写 "shot"（这一屏怎么动），会显示在口播下面。
  每句原图另存 pages/frames/NNN.png，试映直接用：vk viewer panel materials/timing.json --png pages/frames/*.png
- panel：先跑 `vk viewer panel materials/timing.json [--video …]`，它会把各角色的原话存到 pages/panel.json。
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import TEMPLATES, find_project, hf_cmd, load_series  # noqa: E402

TPL = TEMPLATES / "pages"
CPS = 4.5   # 没配音时按每秒约 4.5 字估时长（和 viewer_check 一致）
E = html.escape


def page(name, title, body):
    css = (TPL / "page.css").read_text(encoding="utf-8")
    return (f'<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>{E(title)}</title>'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><style>{css}</style></head>'
            f'<body class="{name}"><div class="w">{body}</div></body></html>\n')


def write(proj, name, title, body):
    f = proj / "pages" / f"{name}.html"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(page(name, title, body), encoding="utf-8")
    print(f"-> {f}")
    return f


def brief_field(proj, key):
    f = proj / "BRIEF.md"
    if not f.exists():
        return ""
    m = re.search(rf"^- {key}：(.+)$", f.read_text(encoding="utf-8"), re.M)
    v = m.group(1).strip() if m else ""
    return "" if "{" in v else v          # 还是模板占位就当没写


def load_lines(proj):
    d = json.loads((proj / "materials/timing.json").read_text(encoding="utf-8"))
    lines, cur = [], 0.0
    for l in (x for x in d["lines"] if x.get("scene") != "outro"):
        if "t" in l and "end" in l:
            t, end, est = float(l["t"]), float(l["end"]), False
        else:
            n = sum(1 for c in l["text"] if not c.isspace() and not re.match(r"[，。！？、；：,.!?;:]", c))
            t, end, est = cur, cur + max(1.0, n / CPS), True
        cur = end
        lines.append({**l, "n": len(lines) + 1, "t": t, "end": end, "est": est})
    return d, lines


def header(proj, cfg, title, kind):
    W, H = cfg.get("canvas", [1080, 1440])
    tag = " · ".join(x for x in (kind, f"{cfg.get('name', '')} 第 {cfg.get('episode', '')} 期".strip(), f"{W}×{H}") if x)
    return f'<h1>{E(title)}</h1><div class="tag">{E(tag)}</div>'


def md_inline(s):
    s = E(s.strip())
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    # 网址缩成域名，可点
    return re.sub(r"https?://([^/\s）)]+)[^\s）)]*", lambda m: f'<a href="{m.group(0)}">{m.group(1)}</a>', s)


def parse_facts(f):
    """返回 (表头, 行, 表外的段落)。只取第一张表。"""
    if not f.exists():
        return [], [], []
    head, rows, notes, in_tab, done = [], [], [], False, False
    for ln in f.read_text(encoding="utf-8").splitlines():
        if ln.startswith("|") and not done:
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if not in_tab:
                head, in_tab = cells, True
            elif not set("".join(cells)) <= set("-: "):
                if any(c for c in cells[1:]):
                    rows.append(cells)
            continue
        if in_tab:
            done = True
        if ln.strip() and not ln.startswith("#") and done:
            notes.append(ln.strip())
    return head, rows, notes


# ---------------------------------------------------------------- ① 选题概览
def overview(proj, a):
    cfg = load_series(proj)
    d, lines = load_lines(proj)
    title = a.title or brief_field(proj, "主题") or cfg.get("title") or proj.name
    main = brief_field(proj, "主线")
    head, rows, notes = parse_facts(proj / "materials/facts.md")
    est = any(l["est"] for l in lines)
    total = lines[-1]["end"] if est and lines else d.get("total", 0)
    b = header(proj, cfg, title, "选题概览")
    b += (f'<div class="main"><b>一句话主线：</b>{E(main)}</div>' if main
          else '<div class="main warn">主线还没写：在 BRIEF.md 的「- 主线：」那一行写一句话。</div>')
    persona = cfg.get("viewer_persona", "")
    if persona:
        b += f'<div class="sub"><b>观众：</b>{E(persona)}</div>'
    b += '<div class="cols"><div><h2>事实表（口播和上屏只用这些）</h2>'
    if rows:
        b += "<table><tr>" + "".join(f"<th>{E(h)}</th>" for h in head) + "</tr>"
        b += "".join("<tr>" + "".join(f"<td>{md_inline(c)}</td>" for c in r) + "</tr>" for r in rows) + "</table>"
        b += "".join(f'<p class="note">{md_inline(n)}</p>' for n in notes)
    else:
        b += '<p class="warn">materials/facts.md 还是空的：每个上屏和进口播的数字先在这里登记出处。</p>'
    b += "</div><div><h2>幕列表</h2><div class=\"sc\">"
    for i, s in enumerate(x for x in d["scenes"] if x["id"] != "outro"):
        n = sum(1 for l in lines if l.get("scene") == s["id"])
        dur = sum(l["end"] - l["t"] for l in lines if l.get("scene") == s["id"]) if est else s.get("dur", 0)
        b += f'<div><span>{i + 1} {E(s.get("name", s["id"]))}<i>{n} 句</i></span><b>{dur:.1f} s</b></div>'
    b += (f'</div><div class="tot">预计总时长 <span>{total:.1f}</span> 秒'
          f'{"<em>（还没配音，按每秒 4.5 字估）</em>" if est else ""}</div></div></div>')
    if lines and not getattr(a, "no_script", False):   # ② 审稿时同一页再看一遍逐句稿子
        b += '<h2>逐句稿子</h2><table class="script"><tr><th>#</th><th>幕</th><th>时间</th><th>口播</th></tr>'
        b += "".join(f'<tr><td>{l["n"]}</td><td>{E(l.get("scene", ""))}</td><td>{l["t"]:.1f}–{l["end"]:.1f} s</td>'
                     f'<td>{E(l["text"])}</td></tr>' for l in lines) + "</table>"
    return write(proj, "overview", f"选题概览 · {title}", b)


# ---------------------------------------------------------------- ③ 分镜页
def snap(proj, mids, td):
    """用 hyperframes snapshot 从真实 composition 截图；返回和 mids 一一对应的 png 路径。"""
    cmd = [*hf_cmd(proj), "snapshot", str(proj), "--at", ",".join(f"{t:.2f}" for t in mids),
           "--no-end", "--keep", "-o", td, "--json"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"hyperframes snapshot 失败：\n{r.stdout[-1200:]}\n{r.stderr[-1200:]}")
    pngs = sorted(Path(td).glob("at-*.png"), key=lambda p: float(p.stem[3:-1]))
    if len(pngs) != len(mids):
        sys.exit(f"snapshot 只出了 {len(pngs)} 张，要 {len(mids)} 张；看 {td}")
    return pngs


def grab(video, mids, td):
    out = []
    for i, t in enumerate(mids):
        f = Path(td) / f"g{i:03d}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", str(f)], check=True)
        out.append(f)
    return out


def thumb(png, w=480):
    """缩成 jpg 内嵌，页面单文件、不太大。"""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(png), "-vf", f"scale={w}:-2", "-q:v", "4", "-f", "image2pipe",
                        "-vcodec", "mjpeg", "-"], capture_output=True, check=True)
    return "data:image/jpeg;base64," + base64.b64encode(r.stdout).decode()


def storyboard(proj, a):
    cfg = load_series(proj)
    _, lines = load_lines(proj)
    title = a.title or brief_field(proj, "主题") or proj.name
    mids = [round((l["t"] + l["end"]) / 2, 2) for l in lines]
    with tempfile.TemporaryDirectory() as td:
        pngs = grab(a.video, mids, td) if a.video else snap(proj, mids, td)
        imgs = [thumb(p) for p in pngs]
        fd = proj / "pages/frames"            # 原图留一份，试映时直接喂给 vk viewer panel --png
        shutil.rmtree(fd, ignore_errors=True)
        fd.mkdir(parents=True)
        for l, p in zip(lines, pngs):
            shutil.copy(p, fd / f"{l['n']:03d}.png")
    src = f"成片 {Path(a.video).name}" if a.video else "项目里的真实 composition（hyperframes snapshot）"
    b = header(proj, cfg, f"分镜页：{title}", "分镜")
    b += f'<div class="sub">每句一行 · 左边是这句中点的画面，取自{E(src)} · 共 {len(lines)} 句 · 哪里不对直接说「第几句」</div>'
    for l, img in zip(lines, imgs):
        shot = l.get("shot", "")
        b += (f'<div class="r"><img src="{img}" alt="第 {l["n"]} 句"><div>'
              f'<div class="m">第 {l["n"]} 句 · {E(l.get("scene", ""))} · {l["t"]:.1f}–{l["end"]:.1f} s{"（估算）" if l["est"] else ""}</div>'
              f'<div class="t">{E(l["text"])}</div>'
              + (f'<div class="h">这一屏怎么动：{E(shot)}</div>' if shot else "") + "</div></div>")
    return write(proj, "storyboard", f"分镜页 · {title}", b)


# ---------------------------------------------------------------- ④ 试映报告
SECTIONS = ("一句话结论", "头 3 秒", "我在哪里会划走", "我没听懂的地方", "最有价值的 3 个瞬间", "画面问题", "给作者的 3 条最该改的建议")


def split_sections(text):
    """按 panel-output.md 里的小标题切；切不出来就整段原样显示。"""
    pat = re.compile(r"^\s*(?:#+\s*)?\**(" + "|".join(map(re.escape, SECTIONS)) + r"|行为预测|你这个身份还要额外回答)[^\n：:]*[：:]?\**\s*", re.M)
    ms = list(pat.finditer(text))
    if not ms:
        return [("", text.strip())]
    out = [("", text[:ms[0].start()].strip())] if text[:ms[0].start()].strip() else []
    for i, m in enumerate(ms):
        out.append((m.group(1), text[m.end(): ms[i + 1].start() if i + 1 < len(ms) else len(text)].strip()))
    return out


def flagged(body):
    return {int(n) for n in re.findall(r"第\s*(\d+)\s*句", body)}


def panel(proj, a):
    f = proj / "pages/panel.json"
    if not f.exists():
        sys.exit(f"没有 {f}：先跑 vk viewer panel materials/timing.json [--video 成片]（要模型；见 references/10-观众模拟.md）")
    data = json.loads(f.read_text(encoding="utf-8"))
    cfg = load_series(proj)
    title = a.title or brief_field(proj, "主题") or proj.name
    lines, roles = data["lines"], data["roles"]
    marks = {}   # 句号 -> {"划走": [角色], "没听懂": [角色]}
    parsed = []
    for r in roles:
        secs = split_sections(r["output"])
        parsed.append((r, secs))
        for k, body in secs:
            kind = "划走" if k == "我在哪里会划走" else "没听懂" if k == "我没听懂的地方" else None
            if kind:
                for n in flagged(body):
                    marks.setdefault(n, {"划走": [], "没听懂": []})[kind].append(r["name"])
    b = header(proj, cfg, f"试映报告：{title}", "观众试映")
    b += (f'<div class="sub">{len(roles)} 个角色各看一遍、互相看不到对方的结论 · 看的是'
          f'{"逐句口播 + 每句一张画面" if data.get("with_frames") else "逐句口播（没给画面）"}'
          f'{" · 模型 " + E(data["model"]) if data.get("model") else ""}</div>')
    b += ('<div class="main">先看下面这张表：<b>被两个以上角色点名的句子</b>才值得先改；只有一个人提的先放着。'
          '各角色给的概率和打分只用来定位是哪一句，不是流量预测。</div>')
    b += '<h2>哪句被点名</h2><table class="heat"><tr><th>#</th><th>口播</th><th>想划走</th><th>没听懂</th></tr>'
    for l in lines:
        m = marks.get(l["n"], {"划走": [], "没听懂": []})
        k = len(set(m["划走"]) | set(m["没听懂"]))
        b += (f'<tr class="k{min(k, 2)}"><td>{l["n"]}</td><td>{E(l["text"])}</td>'
              f'<td>{E("、".join(dict.fromkeys(m["划走"])))}</td><td>{E("、".join(dict.fromkeys(m["没听懂"])))}</td></tr>')
    b += "</table><div class=\"roles\">"
    for r, secs in parsed:
        b += f'<div class="role"><h2>{E(r["name"])}</h2>'
        if r.get("persona"):
            b += f'<div class="persona">{E(r["persona"])}</div>'
        for k, body in secs:
            b += (f"<h3>{E(k)}</h3>" if k else "") + f"<pre>{E(body)}</pre>"
        b += "</div>"
    b += "</div>"
    return write(proj, "panel", f"试映报告 · {title}", b)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["overview", "storyboard", "panel"])
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--title", help="页面标题；默认读 BRIEF.md 的「- 主题：」，再没有用项目名")
    ap.add_argument("--no-script", action="store_true", help="overview：不列逐句稿子（只定选题时用）")
    ap.add_argument("--video", help="storyboard：从这个成片取帧，而不是用 snapshot 截 composition")
    a = ap.parse_args()
    proj = find_project(a.project, need_index=a.kind == "storyboard" and not a.video)
    if not proj:
        sys.exit(f"{a.project} 不是画面项目（要有 materials/timing.json；分镜页还要 index.html）")
    {"overview": overview, "storyboard": storyboard, "panel": panel}[a.kind](proj, a)


if __name__ == "__main__":
    main()
