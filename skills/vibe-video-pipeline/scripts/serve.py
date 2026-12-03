#!/usr/bin/env python3
"""工作台的本地服务和收件箱：作者在网页里点「发给 Claude」，agent 不用回终端粘贴就能收到。

    vk serve [项目] [--port 8765]      # 只监听 127.0.0.1；用 http://127.0.0.1:端口/workbench.html 打开工作台
    vk inbox [项目] --wait [--timeout 秒] [--apply]   # 阻塞到有新的未读消息，打印内容并标记已读
    vk inbox [项目] --reply "一句话回执"               # 处理完告诉页面（pages/inbox/reply.json）

流程：工作台「发给 Claude」→ POST /api/send → 服务把这次导出（和「复制给 Claude」同格式的 JSON）写到
pages/inbox/<时间戳>.json → `vk inbox --wait` 返回并把它移到 pages/inbox/done/ → agent 处理 → `vk inbox --reply …`
→ 页面轮询 /api/reply，显示「Claude：…」和刷新按钮。

接口（都只在本机）：
  GET  /api/ping    服务在不在（页面据此决定按钮是「发给 Claude」还是退回「复制给 Claude」）
  POST /api/send    收一次导出，写进 pages/inbox/
  GET  /api/reply   读 pages/inbox/reply.json
  POST /api/rebuild 跑 vk preview（顺带刷新工作台），改完稿子后重建预览用
  其他 GET          只读项目目录里的文件（workbench.html、pages/、preview.html、renders/ …），不列目录

--apply：消息里的口播、画面描述、备注和 timing.json 对不上时，自动走 `vk pages script --apply` 的逻辑写回；
风格选择、分镜意见、动效备注原样打印给 agent，不自动处理。
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import find_project  # noqa: E402

HERE = Path(__file__).resolve().parent
MAX_BODY = 8 * 1024 * 1024


def inbox_dir(proj):
    return proj / "pages/inbox"


def unread(proj):
    d = inbox_dir(proj)
    return sorted(f for f in d.glob("*.json") if f.name != "reply.json") if d.exists() else []


def make_handler(proj):
    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(proj), **k)

        def log_message(self, *a):
            pass

        def _json(self, obj, code=200):
            b = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def end_headers(self):
            if self.path.endswith((".html", "/")) or "?" in self.path:
                self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def list_directory(self, path):
            self.send_error(404)
            return None

        def guess_type(self, path):
            t = super().guess_type(path)
            return t + "; charset=utf-8" if t in ("text/html", "text/plain", "text/css", "application/javascript", "text/javascript") else t

        def do_GET(self):
            p = self.path.split("?")[0]
            if p == "/api/ping":
                return self._json({"ok": True, "project": proj.name})
            if p == "/api/reply":
                f = inbox_dir(proj) / "reply.json"
                return self._json(json.loads(f.read_text(encoding="utf-8")) if f.exists() else {})
            if p.startswith("/pages/inbox") or p.startswith("/.") or "/." in p:
                return self.send_error(404)
            return super().do_GET()

        def do_POST(self):
            p = self.path.split("?")[0]
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                return self._json({"ok": False, "error": "too large"}, 413)
            body = self.rfile.read(n) if n else b""
            if p == "/api/send":
                try:
                    data = json.loads(body.decode("utf-8"))
                except Exception:
                    return self._json({"ok": False, "error": "不是 JSON"}, 400)
                d = inbox_dir(proj)
                d.mkdir(parents=True, exist_ok=True)
                now = time.time()
                sid = time.strftime("%Y%m%d-%H%M%S", time.localtime(now)) + f"-{int(now * 1000) % 1000:03d}"
                (d / f"{sid}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                return self._json({"ok": True, "id": sid, "at": now})
            if p == "/api/rebuild":
                r = subprocess.run([sys.executable, str(HERE / "vk"), "preview", str(proj)], capture_output=True, text=True, timeout=600)
                return self._json({"ok": r.returncode == 0, "tail": (r.stdout + r.stderr)[-400:]})
            self.send_error(404)
    return H


def serve(a):
    proj = find_project(a.project, need_index=False)
    if not proj:
        sys.exit(f"{a.project} 不是画面项目（要有 materials/timing.json）")
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(proj))
    except OSError as e:
        sys.exit(f"端口 {a.port} 起不来（{e.strerror}）：换一个 --port，或者已经有一个 vk serve 在跑了")
    print(f"工作台：http://127.0.0.1:{a.port}/workbench.html（只监听本机；Ctrl-C 停）", flush=True)
    print(f"收件箱：{inbox_dir(proj)}；agent 用 vk inbox --wait 等消息", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


def lines_differ(proj, data):
    cur = json.loads((proj / "materials/timing.json").read_text(encoding="utf-8"))
    body = [l for l in cur["lines"] if l.get("scene") != "outro"]
    a = [(l.get("scene"), l["text"], l.get("shot", ""), l.get("note", "")) for l in body]
    b = [(x["scene"], x["text"], x.get("shot", ""), x.get("note", "")) for x in data.get("lines", [])]
    return a != b


def show(proj, f, apply):
    txt = f.read_text(encoding="utf-8")
    print(f"=== 新消息 {f.name} ===")
    print(txt.rstrip())
    done = inbox_dir(proj) / "done"
    done.mkdir(exist_ok=True)
    shutil.move(str(f), str(done / f.name))
    if apply:
        try:
            data = json.loads(txt)
        except Exception:
            data = {}
        if data.get("vk") == "script-desk" and isinstance(data.get("lines"), list) and (lines_differ(proj, data) or data.get("voice_adjust")):   # 配音 tab 的调整也要写回
            import script_desk
            script_desk.apply(proj, str(done / f.name))
        else:
            print("（文案没变，不用写回 timing.json）")
    sys.stdout.flush()


def inbox(a):
    proj = find_project(a.project, need_index=False)
    if not proj:
        sys.exit(f"{a.project} 不是画面项目")
    if a.reply is not None:
        d = inbox_dir(proj)
        d.mkdir(parents=True, exist_ok=True)
        (d / "reply.json").write_text(json.dumps({"text": a.reply, "at": time.time()}, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"-> {d / 'reply.json'}")
        return
    end = time.time() + a.timeout if a.wait else 0
    while True:
        fs = unread(proj)
        if fs:
            for f in fs:
                show(proj, f, a.apply)
            return
        if not a.wait:
            print("没有未读消息")
            return
        if a.timeout and time.time() > end:
            print(f"等了 {a.timeout:g} 秒，没有新消息")
            sys.exit(3)
        time.sleep(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("serve")
    p.add_argument("project", nargs="?", default=".")
    p.add_argument("--port", type=int, default=8765)
    p.set_defaults(f=serve)
    p = sp.add_parser("inbox")
    p.add_argument("project", nargs="?", default=".")
    p.add_argument("--wait", action="store_true", help="没有未读消息就一直等")
    p.add_argument("--timeout", type=float, default=0, help="--wait 最多等几秒（默认一直等；超时退出码 3）")
    p.add_argument("--apply", action="store_true", help="文案有改动就写回 timing.json（同 vk pages script --apply）")
    p.add_argument("--reply", metavar="文字", help="不读消息，写一句回执给页面显示")
    p.set_defaults(f=inbox)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
