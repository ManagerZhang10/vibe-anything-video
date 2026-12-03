#!/usr/bin/env python3
"""整稿配音 + 按真实时长重排 materials/timing.json。

    vk voice [项目目录] [--engine edge|minimax] [--voice 声音] [--rate +12%] [--only 幕id,幕id] [--force] [--yes]

做什么：
  1. 先跑 tools/sync-timing.mjs（series.json 里 outro 为 true 时会补上片尾幕和签名句）；
  2. 每句要念的话 = materials/say.json 里的覆盖（键 <幕id>_<第几句>）→ 句子自己的 say → text；再套发音表 terms.json；
  3. 合成到 assets/voice/<幕id>_<第几句>.mp3，按「引擎|声音|语速|文字」哈希缓存在 .vav/tts_cache/，没改的句子不重复合成；
  4. 逐句校准（默认开，--no-calibrate 关）：每句量「嘴上语速」（音节 ÷ 扣掉停顿的发声时长，见 voice_qa.py），
     本机保音高变速到目标（series.json 的 voice.target_rate，默认 6.2 音节/秒；单句系数限 0.75–1.3）；
     再把句内 0.15–0.3 秒的停顿延长到 voice.comma_pause（默认 0.35 秒）。不重新合成、不花钱；
  5. 用真实时长重排 timing.json，按「说完到开口」排停顿：同一幕 voice.sent_pause（默认 0.7 秒），换幕 voice.scene_pause
     （默认 1.0 秒）；每句音频自带的首尾静音先量出来扣掉；第一幕第 0 秒开口，最后一句后留 2.5 秒；
  6. 再跑一次 sync-timing，让配音按新时间挂进 index.html。出片前 vk deliver 会按合格线验收（vk voice-qa）。

引擎：
  edge     默认。edge-tts（pip install edge-tts），微软 Edge 的在线朗读声音，免费、不要 key、要联网。
           男声 zh-CN-YunxiNeural（默认）、zh-CN-YunjianNeural、zh-CN-YunyangNeural；女声 zh-CN-XiaoxiaoNeural。
  minimax  经 fal 调 MiniMax speech-2.8-hd。要环境变量 FAL_KEY；VAV_MINIMAX_VOICE 指定 voice_id（默认 Wise_Woman）。
           收费（估算约 $0.1 / 千字），所以要加 --yes 才真的合成。克隆声音自己的 voice_id 填进 VAV_MINIMAX_VOICE。
           这个引擎我没有在本仓库里联调过，第一次用先只配一两句（--only）听效果。
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import terms  # noqa: E402
import voice_qa  # noqa: E402
from common import find_project, load_env, load_series, probe  # noqa: E402

TAIL_LAST = 2.5
VOICE_DEFAULT = {"target_rate": 6.2, "comma_pause": 0.35, "sent_pause": 0.7, "scene_pause": 1.0}
USD_PER_1K_CHARS = 0.1   # minimax 粗估；以 fal 官网当前报价为准


def plausible(s):
    cjk, words = len(re.findall(r"[㐀-鿿]", s)), len(re.findall(r"[A-Za-z0-9.]+", s))
    return max(1.2, 0.6 + 0.17 * cjk + 0.3 * words)


async def edge_one(text, voice, rate):
    import edge_tts
    audio = bytearray()
    async for ch in edge_tts.Communicate(text, voice, rate=rate).stream():
        if ch["type"] == "audio":
            audio += ch["data"]
    if not audio:
        raise RuntimeError("没有返回音频")
    return bytes(audio)


def minimax_one(text, voice_id, speed, pitch=0, emotion=None):
    key = os.environ.get("FAL_KEY")
    if not key:
        sys.exit("minimax 引擎要环境变量 FAL_KEY（见 .env.example）")
    body = {"prompt": text, "output_format": "url", "language_boost": "Chinese",
            "voice_setting": {"voice_id": voice_id, "speed": speed, "vol": 1, "pitch": int(pitch), **({"emotion": emotion} if emotion else {})},
            "audio_setting": {"format": "mp3", "sample_rate": 44100, "bitrate": 256000, "channel": 1}}
    req = urllib.request.Request("https://fal.run/fal-ai/minimax/speech-2.8-hd", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Key {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        url = json.loads(r.read())["audio"]["url"]
    with urllib.request.urlopen(url, timeout=300) as r:
        return r.read()


def trim_silence(path, tail=0.12):
    """edge-tts 每句前有约 0.2 秒、后有约 0.8 秒的静音，会把句间停顿撑得很拖，也让第 0 秒开口晚了。
    去掉首尾静音（-45 dB 以下），结尾留 tail 秒的自然收音；重新编码成 mp3。"""
    tmp = Path(str(path) + ".trim.mp3")
    flt = ("silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
           "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
           f"apad=pad_dur={tail}")
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-af", flt, "-c:a", "libmp3lame", "-b:a", "96k", str(tmp)],
                       capture_output=True, text=True)
    if r.returncode == 0 and tmp.exists() and tmp.stat().st_size > 0:
        tmp.replace(path)
    elif tmp.exists():
        tmp.unlink()


def mp3_seconds(path):
    return probe(path).get("duration", 0.0)


def calibrate(src, dst, text, target, comma_pause):
    """单句：变速到目标嘴上语速，再延长句内短停顿。返回 (原语速, 系数)。太短的句子（< 8 音节）只做停顿。"""
    import numpy as np
    sr = 44100
    a = voice_qa.load(src, sr)
    c, v = voice_qa.count(text), voice_qa.voiced_seconds(a, sr)
    rate = c / v if v else 0.0
    k = min(1.3, max(0.75, target / rate)) if (c >= 8 and v >= 0.8) else 1.0
    if abs(k - 1) >= 0.01:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-filter:a", f"atempo={k:.3f}", "-ac", "1", "-ar", str(sr),
                              "-f", "s16le", "-"], capture_output=True, check=True).stdout
        a = np.frombuffer(raw, np.int16).astype(float) / 32768
    a = voice_qa.stretch_pauses(a, sr, to=comma_pause)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(sr), "-ac", "1", "-i", "-", "-c:a", "libmp3lame", "-b:a", "128k", str(dst)],
                   input=(np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes(), check=True)
    return rate, k


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--engine", choices=["edge", "minimax"], default="edge")
    ap.add_argument("--voice", help="edge：声音名；minimax：voice_id")
    ap.add_argument("--rate", default="+12%", help="edge 语速，如 +0%%、+12%%、-10%%（minimax 按 1+rate 折成倍速）")
    ap.add_argument("--only", help="只重配这些幕（逗号分隔的幕 id）")
    ap.add_argument("--force", action="store_true", help="忽略缓存全部重配")
    ap.add_argument("--yes", action="store_true", help="收费引擎确认")
    ap.add_argument("--no-sync", action="store_true", help="不跑 sync-timing（排查用）")
    ap.add_argument("--no-calibrate", action="store_true", help="不做逐句校准和句内停顿延长（只重排时间）")
    a = ap.parse_args()
    load_env()
    proj = find_project(a.project)
    if not proj:
        sys.exit(f"{a.project} 里找不到画面项目（要有 materials/timing.json 和 index.html）")
    cfg = load_series(proj)
    sync = proj / "tools/sync-timing.mjs"

    def run_sync():
        if not a.no_sync and sync.exists():
            r = subprocess.run(["node", str(sync)], cwd=proj, capture_output=True, text=True)
            if r.returncode:
                sys.exit(f"sync-timing 失败：\n{r.stdout}{r.stderr}")
            if r.stdout.strip():
                print(r.stdout.strip())

    run_sync()
    tpath = proj / "materials/timing.json"
    d = json.loads(tpath.read_text(encoding="utf-8"))
    say_map = {}
    sf = proj / "materials/say.json"
    if sf.exists():
        say_map = {k: v for k, v in json.loads(sf.read_text(encoding="utf-8")).items() if not k.startswith("_")}
    table = terms.table()
    count = {}
    for l in d["lines"]:
        i = count[l["scene"]] = count.get(l["scene"], -1) + 1
        l["_key"] = f"{l['scene']}_{i}"
    voice_dir = proj / "assets/voice"
    voice_dir.mkdir(parents=True, exist_ok=True)
    cache = proj / ".vav/tts_cache"
    cache.mkdir(parents=True, exist_ok=True)
    only = set(a.only.split(",")) if a.only else None

    if a.engine == "edge":
        voice = a.voice or "zh-CN-YunxiNeural"
        tag = f"edge|{voice}|{a.rate}"
    else:
        voice = a.voice or os.environ.get("VAV_MINIMAX_VOICE", "Wise_Woman")
        speed = round(1 + int(a.rate.strip("%+")) / 100, 2) if re.fullmatch(r"[+-]?\d+%", a.rate) else 1.0
        tag = f"minimax|{voice}|{speed}"

    jobs = []
    for l in d["lines"]:
        text = terms.apply(say_map.get(l["_key"]) or l.get("say") or l["text"], table)
        if a.engine == "edge":
            text = re.sub(r"<#[\d.]+#>", "", text)
        vs = l.get("voice") or {}          # 工作台「配音」tab 写的逐句设置：tempo / pitch / emotion / pause
        extra = ""
        if a.engine == "minimax":          # 音调、情绪只有 minimax 支持，要重新合成；默认值不进哈希，旧缓存照用
            extra = (f"|p{int(vs['pitch'])}" if vs.get("pitch") else "") + (f"|e{vs['emotion']}" if vs.get("emotion") else "")
        name = hashlib.sha1(f"{tag}|{text}{extra}".encode()).hexdigest()[:12] + ".mp3"
        l["_cache"] = cache / f"{l['_key']}_{name}"
        l["_say"] = text
        if (only is None or l["scene"] in only) and (a.force or not l["_cache"].exists()):
            jobs.append(l)
    print(f"{len(d['lines'])} 句，需要新合成 {len(jobs)} 句（{tag}）")
    if jobs and a.engine == "minimax":
        chars = sum(len(l["_say"]) for l in jobs)
        print(f"minimax 估算 ≈ ${chars / 1000 * USD_PER_1K_CHARS:.2f}（{chars} 字，粗估，以官网报价为准）")
        if not a.yes:
            sys.exit("收费引擎：确认后加 --yes 再跑")

    if jobs and a.engine == "edge":
        try:
            import edge_tts  # noqa: F401
        except ImportError:
            sys.exit("没装 edge-tts：pip install edge-tts")

        async def one(sem, l):
            async with sem:
                for k in range(4):
                    try:
                        audio = await edge_one(l["_say"], voice, a.rate)
                        l["_cache"].write_bytes(audio)
                        trim_silence(l["_cache"])
                        if mp3_seconds(l["_cache"]) < 0.3 * plausible(l["_say"]):    # 服务偶尔只回前几个音节
                            l["_cache"].unlink()
                            raise RuntimeError("音频被截断")
                        print(f"  ✓ {l['_key']:12} {mp3_seconds(l['_cache']):5.1f}s  {l['_say'][:24]}")
                        return
                    except Exception as e:
                        if k == 3:
                            sys.exit(f"edge-tts 失败：{e}\n  先 pip install -U edge-tts（微软改接口后旧版会 403），再检查网络")
                        await asyncio.sleep(2 * (k + 1))

        async def go():
            sem = asyncio.Semaphore(4)
            await asyncio.gather(*(one(sem, l) for l in jobs))
        asyncio.run(go())
    elif jobs:
        for l in jobs:
            vs = l.get("voice") or {}
            l["_cache"].write_bytes(minimax_one(l["_say"], voice, speed, vs.get("pitch", 0), vs.get("emotion")))
            print(f"  ✓ {l['_key']:12} {mp3_seconds(l['_cache']):5.1f}s  {l['_say'][:24]}")

    vc = {**VOICE_DEFAULT, **(cfg.get("voice") or {})}
    for l in d["lines"]:
        if l["_cache"].exists():
            if a.no_calibrate:
                shutil.copy(l["_cache"], voice_dir / f"{l['_key']}.mp3")
                continue
            cal = l["_cache"].with_name(l["_cache"].stem + f"_cal{vc['target_rate']}_{vc['comma_pause']}.mp3")
            if a.force or not cal.exists():
                rate, k = calibrate(l["_cache"], cal, l["text"], vc["target_rate"], vc["comma_pause"])
                if k in (0.75, 1.3):
                    print(f"  ⚠ {l['_key']} 嘴上 {rate:.1f} 音节/秒，变速到边界 {k}；这句考虑改稿（太碎或太长）")
            shutil.copy(cal, voice_dir / f"{l['_key']}.mp3")
        elif (only is None or l["scene"] in only):
            sys.exit(f"缺少 {l['_key']} 的配音")
    for l in d["lines"]:   # 工作台「配音」tab 设的逐句倍速：在校准后的配音上再快/慢一点（本机变速、不变调、不花钱）
        tp = float((l.get("voice") or {}).get("tempo") or 1)
        out = voice_dir / f"{l['_key']}.mp3"
        if abs(tp - 1) >= 0.005 and out.exists() and l["_cache"].exists():
            tmp = out.with_suffix(".tmp.mp3")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-filter:a", f"atempo={tp:.3f}", "-c:a", "libmp3lame", "-b:a", "128k", str(tmp)], check=True)
            tmp.replace(out)

    # 有配音的句子用真实时长，没有的保持原长；停顿按「上一句最后发声 → 这一句开口」排
    t, spoke, after, prev_end = 0.0, None, None, 0.0   # after：上一句设的「到下一句停」（文件末尾 → 下一句文件开头，秒）
    for si, s in enumerate(d["scenes"]):
        s["t0"] = round(t, 2)
        ls = [l for l in d["lines"] if l["scene"] == s["id"]]
        for j, l in enumerate(ls):
            f = voice_dir / f"{l['_key']}.mp3"
            length = mp3_seconds(f) if f.exists() else (l["end"] - l["t"])
            head, tail = voice_qa.edges(f) if f.exists() else (0.0, 0.0)
            if spoke is None:
                start = 0.0                                   # 第一幕第 0 秒就开口
            else:
                gap = (s.get("pause", vc["scene_pause"]) if j == 0 else vc["sent_pause"])   # 大章节转折的幕可在 timing.json 写 "pause"
                start = max(t if j == 0 else 0.0, prev_end + after if after is not None else spoke + gap - head)
            l["t"], l["end"] = round(start, 2), round(start + length, 2)
            spoke = start + length - tail
            after, prev_end = (l.get("voice") or {}).get("pause"), start + length
        end = (ls[-1]["end"] if ls else t) + (TAIL_LAST if si == len(d["scenes"]) - 1 else 0)
        s["dur"] = round(end - t, 2)
        t = end
    d["total"] = round(t, 2)
    for l in d["lines"]:
        for k in ("_key", "_cache", "_say"):
            l.pop(k, None)
    tpath.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"timing.json 已按真实时长重排：总长 {d['total']} 秒")
    run_sync()
    print(f"✓ 配音在 {voice_dir}/；下一步：npx hyperframes check，再 vk render")


if __name__ == "__main__":
    main()
