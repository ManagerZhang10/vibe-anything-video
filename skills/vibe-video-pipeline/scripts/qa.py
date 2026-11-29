#!/usr/bin/env python3
"""vk qa：成片的 L1 程序检查，一条命令出一份通过 / 提醒 / 不通过报告（06 的 A34）。不调模型、不花钱。

  vk qa <成片.mp4> [--project 目录] [--final] [--duration 10-600] [--size 1080x1440] [--fps 30] [--json] [--no-ocr]

查什么（编号对应 06-checklist.md）：
  A32 成片规格     能完整解码；有视频流和音频流；分辨率 = 声明画幅；帧率误差 ≤ 0.01；时长在声明区间内
  A02/A03/A04 …    第 0 秒开口、前 15 秒不自我介绍、第一帧非空、片尾、系列包（找得到项目时，复用 gate.py）
  A06/A40 A07      空屏、黑屏、字多（lint.py；字多要 OCR）
  A10 安全区       每 0.5 秒抽帧，连续 ≥ 2 帧压线才报
  A12/A14/A05      运动活跃度：每 0.5 秒一帧、80×45 灰度帧差，报最长冻结秒数和活跃帧占比；开场 0–5 秒不能整段静止
  A38 音轨/响度    峰值高于 −50 dBFS；响度 series.json 的 lufs ±1（默认 −16）；真峰值 ≤ −1 dBTP
  A39/A27 旁白     人声占比 ≥ 50%；除片尾外无人声空档 ≤ 20 秒；1–3 秒的空档列出来当「拖」提醒
  A17 确定性       index.html / compositions / assets 的脚本里不许有 Date.now、Math.random、performance.now
默认「未出片的人声版」响度只给提醒（还没配乐、没归一）；vk deliver 出片后用 --final，响度不达标算不通过。
退出码：有 ✗ = 1。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio  # noqa: E402
import gate  # noqa: E402
import lint  # noqa: E402
import safe_area  # noqa: E402
from common import (Report, decode_ok, find_project, fmt_t, gray_frames, load_series, load_timing, probe, read_audio, run)  # noqa: E402

# 阈值：以 06-checklist.md 为准（编号见各检查）
FREEZE_WARN, FREEZE_FAIL, FREEZE_DIFF = 3.0, 4.0, 0.15     # A12
ACTIVE_MIN = 0.70                                          # A14（推断）
VOICE_RATIO_MIN, MAX_SILENCE, PAUSE_DRAG = 0.50, 20.0, 1.0   # A39 / A27
PEAK_MIN_DB, TP_MAX = -50.0, -1.0                          # A38
FPS_TOL = 0.01                                             # A32
SAFE_CONSEC = 2                                            # A10
BAD_API = re.compile(r"\b(Date\.now|Math\.random|performance\.now)\b")   # A17


def check_spec(r, video, pr, cfg, size=None, fps=None, dur=None):
    err = decode_ok(video)
    if err:
        r.fail("A32", f"不能完整解码：{err}")
        return False
    if not pr.get("has_video"):
        r.fail("A32", "没有视频流")
        return False
    r.ok("A32", f"能完整解码，{pr['w']}×{pr['h']} @ {pr['fps']:.2f} fps，{pr['duration']:.1f} 秒")
    if not pr.get("has_audio"):
        r.fail("A32", "没有音频流（讲解视频要有配音音轨）")
    w, h = size or cfg["canvas"]
    if (pr["w"], pr["h"]) != (w, h):
        r.fail("A32", f"分辨率 {pr['w']}×{pr['h']} ≠ 声明的 {w}×{h}")
    f = fps or cfg["fps"]
    if abs(pr["fps"] - f) > FPS_TOL:
        r.fail("A32", f"帧率 {pr['fps']:.3f} 与声明的 {f} 误差 > {FPS_TOL}")
    lo, hi = dur or cfg["duration_range"]
    if not lo <= pr["duration"] <= hi:
        r.fail("A32", f"时长 {pr['duration']:.1f} 秒不在声明区间 {lo:g}–{hi:g} 秒（短 demo 用 --duration 调）")
    return True


def check_safe(r, video, pr, cfg, skip=()):
    qw, qh = pr["w"] // 4 // 2 * 2, pr["h"] // 4 // 2 * 2
    cmd = ["ffmpeg", "-v", "error", "-i", str(video), "-an", "-vf", f"fps=2,scale={qw}:{qh}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    n = len(raw) // (qw * qh * 3)
    if not n:
        return
    fr = np.frombuffer(raw[: n * qw * qh * 3], np.uint8).reshape(n, qh, qw, 3)
    cfgq = [v * qw / pr["w"] for v in cfg["safe_area"]] if cfg["safe_area"] else None
    hits = {k: [] for k in safe_area.NAMES}
    for i in range(n):
        if any(a - 0.25 <= i / 2 <= b + 0.25 for a, b in skip):     # 全屏真人出镜整屏都是人像，不按「压进安全区」查
            continue
        got = {nm for nm, _ in safe_area.scan(fr[i], cfgq, scale=1)}
        for k in hits:
            hits[k].append(k in got)
    bad = []
    for k, m in hits.items():
        for s, e in lint.runs(m, SAFE_CONSEC):
            bad.append(f"{safe_area.NAMES[k]} {fmt_t(s / 2)}–{fmt_t(e / 2)}")
    if bad:
        r.fail("A10", "内容压进安全区外：" + "；".join(bad[:6]) + ("…" if len(bad) > 6 else "") + "（范围见 safe_area.py / series.json 的 safe_area）")
    else:
        r.ok("A10", "要看清的内容都在安全区内")


def check_motion(r, video, pr, cfg):
    crop = lint.crop_filter(pr, cfg["content_crop"])
    fr = gray_frames(video, 80, 45, 2, vf_pre=crop)
    if len(fr) < 3:
        r.warn("A14", "视频太短，没法算运动活跃度")
        return
    diff = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))          # diff[i] = 第 i 帧到第 i+1 帧
    still = diff < FREEZE_DIFF
    runs_ = lint.runs(still, 1)
    longest = max(((e - s) * 0.5 for s, e in runs_), default=0.0)
    where = next(((s * 0.5, e * 0.5) for s, e in runs_ if (e - s) * 0.5 == longest), None)
    active = float((~still).mean())
    loc = f"（{fmt_t(where[0])}–{fmt_t(where[1])}）" if where and longest else ""
    if longest >= FREEZE_FAIL:
        r.fail("A12", f"最长冻结 {longest:.1f} 秒{loc} ≥ {FREEZE_FAIL:g} 秒：画面停着、口播在继续")
    elif longest >= FREEZE_WARN:
        r.warn("A12", f"最长冻结 {longest:.1f} 秒{loc}，≥ {FREEZE_WARN:g} 秒提前提醒")
    else:
        r.ok("A12", f"最长冻结 {longest:.1f} 秒（< {FREEZE_WARN:g} 秒）")
    msg = f"活跃帧占比 {active:.0%}"
    (r.ok if active >= ACTIVE_MIN else r.warn)("A14", msg + ("" if active >= ACTIVE_MIN else f" < {ACTIVE_MIN:.0%}：整体偏呆板"))
    # A05 开场：0–5 秒不能整段静止；第 10 秒前至少换一次画面（0–5 与 5–10 两窗的平均画面要有差别）
    k = int(5 / 0.5)
    if len(diff) >= k and (diff[:k] < FREEZE_DIFF).all():
        r.fail("A05", "0–5 秒整段静止：开场就该动起来")
    elif len(fr) >= 2 * k:
        a, b = fr[:k].mean(axis=0), fr[k:2 * k].mean(axis=0)
        if np.abs(a - b).mean() < 1.0:
            r.warn("A05", "第 10 秒前画面签名没变过（0–5 秒和 5–10 秒几乎一样）")
        else:
            r.ok("A05", "开场有运动，10 秒内换过画面")
    else:
        r.ok("A05", "开场有运动")


def voice_activity(video):
    """能量 VAD：30 ms 帧 RMS，阈值 = 90 分位 − 16 dB（配乐压低后仍在其下），短于 0.25 秒的空隙并入人声。返回 (起止区间列表, 总长秒数)。"""
    sr = 16000
    x = read_audio(video, sr)
    if not len(x):
        return [], 0.0
    hop = int(0.03 * sr)
    n = len(x) // hop
    rms = np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1)) + 1e-9
    db = 20 * np.log10(rms)
    thr = max(np.percentile(db, 90) - 16, -55.0)
    on = db > thr
    segs = [(s * 0.03, e * 0.03) for s, e in lint.runs(on, 1)]
    merged = []
    for s, e in segs:
        if merged and s - merged[-1][1] < 0.25:
            merged[-1] = (merged[-1][0], e)
        else:
            merged.append((s, e))
    return merged, n * 0.03


def check_narration(r, video, pr, project):
    segs, total = voice_activity(video)
    if not segs:
        r.fail("A39", "检测不到人声")
        return
    spoken = sum(e - s for s, e in segs)
    ratio = spoken / max(total, 1e-6)
    (r.ok if ratio >= VOICE_RATIO_MIN else r.fail)("A39", f"人声占比 {ratio:.0%}" + ("" if ratio >= VOICE_RATIO_MIN else f" < {VOICE_RATIO_MIN:.0%}：讲解视频没有旁白就不是讲解"))
    T = load_timing(project) if project else None
    outro0 = next((s["t0"] for s in T["scenes"] if s["id"] == "outro"), None) if T else None
    tail_free = outro0 if outro0 is not None else total - 6
    gaps = [(segs[i][1], segs[i + 1][0]) for i in range(len(segs) - 1)]
    gaps = [(s, e) for s, e in gaps if s < tail_free]               # 片尾不算
    longest = max(gaps, key=lambda g: g[1] - g[0], default=None)
    if longest and longest[1] - longest[0] > MAX_SILENCE:
        r.fail("A39", f"无人声空档 {longest[1] - longest[0]:.1f} 秒（{fmt_t(longest[0])}–{fmt_t(longest[1])}）> {MAX_SILENCE:g} 秒")
    else:
        r.ok("A39", f"最长无人声空档 {(longest[1] - longest[0]) if longest else 0:.1f} 秒（≤ {MAX_SILENCE:g} 秒）")
    drag = [(s, e) for s, e in gaps if PAUSE_DRAG < e - s <= 3.0]
    if drag:
        r.warn("A27", "停顿偏拖（1–3 秒）：" + "；".join(f"{fmt_t(s)}–{fmt_t(e)}" for s, e in drag[:5]) + "。>3 秒的当作故意留的空镜不报")
    else:
        r.ok("A27", "没有 1–3 秒的拖沓停顿")


def check_loudness(r, video, cfg, final):
    pk = audio.sample_peak_db(video)
    if pk <= PEAK_MIN_DB:
        r.fail("A38", f"音轨峰值只有 {pk:.1f} dBFS（≤ {PEAK_MIN_DB:g}）：基本是静音")
        return
    r.ok("A38", f"音轨峰值 {pk:.1f} dBFS（> {PEAK_MIN_DB:g}）")
    m = audio.measure(video)
    if not m:
        r.warn("A38", "测不出响度")
        return
    I, LRA, TP = m
    tgt = cfg["lufs"]
    bad = []
    if abs(I - tgt) > 1:
        bad.append(f"响度 {I:.1f} LUFS 偏离 {tgt:g} ±1")
    if TP > TP_MAX:
        bad.append(f"真峰值 {TP:.1f} dBTP > {TP_MAX:g}")
    if not bad:
        r.ok("A38", f"响度 {I:.1f} LUFS · LRA {LRA:.1f} · 真峰值 {TP:.1f} dBTP")
    elif final:
        r.fail("A38", "；".join(bad))
    else:
        r.warn("A38", "；".join(bad) + "（未出片版本，vk deliver 会归一；出片后再用 --final 查）")


def check_source(r, project):
    if not project:
        r.warn("A17", "没找到画面项目，没法检查源码里的 Date.now / Math.random")
        return
    files = [project / "index.html", *sorted((project / "compositions").glob("**/*.html")), *sorted((project / "assets").glob("*.js"))]
    files = [f for f in files if f.exists() and f.name != "timing.js" and "gsap" not in f.name]
    hits = []
    for f in files:
        txt = f.read_text(encoding="utf-8", errors="ignore")
        txt = re.sub(r"/\*.*?\*/|<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), txt, flags=re.S)
        txt = re.sub(r"(?<![:\"'])//[^\n]*", "", txt)
        for i, line in enumerate(txt.splitlines(), 1):
            for m in BAD_API.finditer(line):
                hits.append(f"{f.relative_to(project)}:{i} {m.group(1)}")
    if hits:
        r.fail("A17", "渲染必须可重复，源码里不许用时间戳和随机数：" + "；".join(hits[:6]) + "（需要随机请用固定种子的自写伪随机）")
    else:
        r.ok("A17", f"{len(files)} 个源码文件里没有 Date.now / Math.random / performance.now")


def avatar_full_range(project):
    """vk lipsync 写的 assets/avatar/avatar.json 里全屏出镜的起止（秒）。"""
    f = Path(project) / "assets/avatar/avatar.json" if project else None
    if not f or not f.exists():
        return []
    return [(c["t0"], c["t1"]) for c in json.loads(f.read_text(encoding="utf-8")).get("clips", {}).values() if c.get("mode") == "full"]


def outro_range(project):
    T = load_timing(project) if project else None
    s = next((s for s in (T or {}).get("scenes", []) if s["id"] == "outro"), None)
    return [(s["t0"], s["t0"] + s["dur"])] if s else []


def qa(video, project=None, final=False, size=None, fps=None, dur=None, ocr=True) -> Report:
    video = Path(video).resolve()
    proj = Path(project).resolve() if project else find_project(video.parent)
    cfg = load_series(proj)
    r = Report()
    if not video.exists():
        r.fail("A32", f"没有 {video}：上一步渲染多半失败了")
        return r
    pr = probe(video)
    if not check_spec(r, video, pr, cfg, size, fps, dur):
        return r
    if pr.get("has_audio"):
        sub = gate.check(video, proj)
        r.extend(sub)
        r.extend(lint.report(video, cfg["content_crop"], ocr=ocr, still=False, skip=outro_range(proj)))
        check_safe(r, video, pr, cfg, avatar_full_range(proj))
        check_motion(r, video, pr, cfg)
        check_narration(r, video, pr, proj)
        check_loudness(r, video, cfg, final)
    else:
        r.extend(lint.report(video, cfg["content_crop"], ocr=ocr, still=False))
        check_safe(r, video, pr, cfg, avatar_full_range(proj))
        check_motion(r, video, pr, cfg)
    check_source(r, proj)
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--project")
    ap.add_argument("--final", action="store_true", help="出片后的成片：响度不达标算不通过")
    ap.add_argument("--duration", help="时长区间，如 10-600")
    ap.add_argument("--size", help="声明画幅，如 1080x1440")
    ap.add_argument("--fps", type=float)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-ocr", action="store_true")
    ap.add_argument("--problems", action="store_true", help="只列提醒和不通过")
    a = ap.parse_args()
    dur = tuple(float(x) for x in a.duration.split("-")) if a.duration else None
    size = tuple(int(x) for x in a.size.lower().split("x")) if a.size else None
    r = qa(a.video, a.project, a.final, size, a.fps, dur, not a.no_ocr)
    if a.json:
        print(json.dumps({"video": str(a.video), "bad": r.bad, "items": r.as_json()}, ensure_ascii=False, indent=1))
    else:
        r.show(a.problems)
    sys.exit(1 if r.bad else 0)


if __name__ == "__main__":
    main()
