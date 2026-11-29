// 把 HyperFrames 项目打成「一个自包含的 preview.html」（双击在 Chrome 里打开，不需要服务器）：
// gsap、timing、字体（base64）和每一幕都内联，带一个小播放器（播放/暂停、拖进度、跳幕、快捷键）。
// 用法：node tools/sync-timing.mjs && node tools/build-preview.mjs
// 这只是动效预览，不是渲染；成片以 vk render 为准。
import { readFileSync, writeFileSync, readdirSync, existsSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const rd = (p) => readFileSync(join(root, p), "utf8");
const timing = JSON.parse(rd("materials/timing.json"));
const index = rd("index.html");
const W = +index.match(/id="root"[^>]*data-width="(\d+)"/)[1];
const H = +index.match(/id="root"[^>]*data-height="(\d+)"/)[1];
const FPS = +(index.match(/data-fps="(\d+)"/) || [0, 30])[1];

const hosts = [...index.matchAll(/<div id="([\w-]+)" class="clip"([^>]*)>/g)].map(([, id, attrs]) => {
  const a = (n) => (attrs.match(new RegExp(`${n}="([^"]*)"`)) || [])[1];
  const scene = a("data-scene") && timing.scenes.find((s) => s.id === a("data-scene"));
  return {
    id, comp: a("data-composition-id") || id, src: a("data-composition-src"),
    start: scene ? scene.t0 : +a("data-start"),
    dur: scene ? scene.dur : a("data-span") === "total" ? timing.total : +a("data-duration"),
    z: +((attrs.match(/z-index:\s*(\d+)/) || [0, 0])[1]),
  };
}).filter((h) => h.src);

// gsap：优先项目 node_modules，没有就从 CDN 取一次（同 index.html 里钉的版本）
let gsapSrc;
const local = join(root, "node_modules/gsap/dist/gsap.min.js");
if (existsSync(local)) gsapSrc = readFileSync(local, "utf8");
else {
  const ver = (index.match(/gsap@([\d.]+)\//) || [0, "3.15.0"])[1];
  gsapSrc = await (await fetch(`https://cdn.jsdelivr.net/npm/gsap@${ver}/dist/gsap.min.js`)).text();
}

// 字体：assets/fonts.css 里的 url() 内联成 base64
let fontsCss = existsSync(join(root, "assets/fonts.css")) ? rd("assets/fonts.css") : "";
fontsCss = fontsCss.replace(/url\("([^"]+\.woff2)"\)/g, (_, p) => `url("data:font/woff2;base64,${readFileSync(join(root, "assets", p)).toString("base64")}")`);

// 小图（头像、插图）内联；视频留相对路径
const MIME = { svg: "image/svg+xml", png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", webp: "image/webp" };
const IMAGES = {};
const SCENE_TEXT = hosts.map((h) => rd(h.src)).join("\n") + rd("series.json");
for (const d of readdirSync(join(root, "assets"), { withFileTypes: true }).filter((d) => d.isDirectory() && !["fonts", "voice"].includes(d.name))) {
  for (const f of readdirSync(join(root, "assets", d.name))) {
    const ext = f.split(".").pop().toLowerCase();
    if (MIME[ext] && SCENE_TEXT.includes(f)) IMAGES[`assets/${d.name}/${f}`] = `data:${MIME[ext]};base64,${readFileSync(join(root, "assets", d.name, f)).toString("base64")}`;
  }
}
// 每一幕放进自己的 iframe：幕与幕之间的 id（#title、#bar……）互不干扰，和 HyperFrames 渲染时「每个子 composition 各管各的」一致
const SCENE_HTML = {};
for (const h of hosts) {
  let t = rd(h.src).match(/<template>([\s\S]*)<\/template>/)[1];
  t = t.replace(/src="(assets\/(?!fonts\/|voice\/)[^"]+)"/g, (m, p) => (IMAGES[p] ? `src="${IMAGES[p]}"` : m));
  SCENE_HTML[h.id] = t;
}
const js = (v) => JSON.stringify(v).replace(/<\//g, "<\\/");   // 嵌进 <script> 里的 JSON：把 </ 转义掉
const series = JSON.parse(rd("series.json"));
const total = timing.total;
const html = `<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>${(index.match(/<title>([^<]*)<\/title>/) || [0, "preview"])[1]} — preview</title>
<style>
  html,body{margin:0;height:100%;background:#000;color:#ddd;font-family:-apple-system,"PingFang SC",sans-serif;overflow:hidden}
  #wrap{position:absolute;left:0;right:0;top:0;bottom:64px;display:flex;align-items:center;justify-content:center}
  #stage{position:relative;width:${W}px;height:${H}px;overflow:hidden;background:var(--vav-bg);flex:none;transform-origin:50% 50%}
  .host{position:absolute;left:0;top:0;width:${W}px;height:${H}px;border:0;background:transparent;visibility:hidden}
  #bar{position:absolute;left:0;right:0;bottom:0;height:64px;display:flex;align-items:center;gap:14px;padding:0 18px;background:#0c0d10;border-top:1px solid #222;box-sizing:border-box}
  #bar button{width:44px;height:36px;border:1px solid #333;background:#16181c;color:#fff;border-radius:8px;font-size:16px;cursor:pointer}
  #seek{flex:1;min-width:120px;accent-color:var(--vav-accent)}
  #tc{font:13px/1 ui-monospace,Menlo,monospace;min-width:150px;text-align:right;color:#aaa}
  #hint{font-size:12px;color:#666}
  #jumps{display:flex;gap:6px;overflow-x:auto;min-width:0;flex-shrink:1}
  #jumps button{width:auto;padding:0 10px;font-size:12px;color:#ccc;white-space:nowrap}
  #jumps button.on{border-color:var(--vav-accent);color:var(--vav-accent)}
</style>
<style>${rd("assets/vav-vars.css")}</style>
<style>${fontsCss}</style>
<script>window.VAV_TIMING = ${JSON.stringify(timing)}; window.VAV_SERIES = ${JSON.stringify({ ...series, caption_top: (() => { const [w, h] = series.canvas; return (series.safe_area ? series.safe_area[3] : w / h >= 0.5 && w / h <= 0.6 ? Math.round(1480 * h / 1920) : h - Math.round(200 * w / 1080)) - 128; })() })};</script>
</head><body>
<div id="wrap"><div id="stage">
${hosts.map((h) => `<iframe class="host" id="${h.id}" style="z-index:${h.z}" scrolling="no"></iframe>`).join("\n")}
${(index.match(/<audio [^>]*><\/audio>/g) || []).join("\n")}
</div></div>
<div id="bar">
  <button id="pp" title="播放 / 暂停（空格）">▶</button>
  <input id="seek" type="range" min="0" max="${total}" step="${1 / FPS}" value="0">
  <span id="tc">00:00.00 / ${total.toFixed(2)}</span>
  <span id="jumps"></span>
  <span id="hint">空格 播放/暂停 · → 快进 5 秒 · ← 后退 5 秒 · 按住 → 2 倍速 · 1–${timing.scenes.length} 跳幕</span>
</div>
<script>
(function(){
  const HOSTS = ${js(hosts.map(({ id, comp, start, dur }) => ({ id, comp, start, dur })))};
  const SCENE_HTML = ${js(SCENE_HTML)}, GSAP = ${js(gsapSrc)}, VAV_TIME = ${js(rd("assets/vav-time.js"))};
  const CSS = ${js(rd("assets/vav-vars.css") + "\n" + fontsCss)};
  window.__IMAGES = ${js(IMAGES)};
  const doc = (h) => "<!doctype html><html><head><meta charset=utf-8><style>html,body{margin:0;background:transparent;overflow:hidden}" + CSS + "</style>" +
    "<script>" + GSAP + "<\\/script><script>window.VAV_TIMING=parent.VAV_TIMING;window.VAV_SERIES=parent.VAV_SERIES;window.__timelines={};<\\/script>" +
    "<script>" + VAV_TIME + "<\\/script></head><body>" + SCENE_HTML[h.id] +
    "<script>document.querySelectorAll('img').forEach(function(im){var p=im.getAttribute('src');if(parent.__IMAGES[p])im.src=parent.__IMAGES[p];});<\\/script></body></html>";
  HOSTS.forEach((h) => { document.getElementById(h.id).srcdoc = doc(h); });
  const TOTAL = ${total};
  const SCENES = ${JSON.stringify(timing.scenes)};
  const AUDIO = [...document.querySelectorAll("#stage > audio.clip")].map((v) => { v.preload = "auto"; return { v, start: +v.dataset.start, dur: +v.dataset.duration }; });
  let t = 0, playing = false, last = 0, speed = 1;
  function syncAudio() {
    AUDIO.forEach((o) => {
      const on = t >= o.start && t < o.start + o.dur;
      if (!on) { if (!o.v.paused) o.v.pause(); return; }
      const want = t - o.start;
      if (o.v.playbackRate !== speed) o.v.playbackRate = speed;
      if (playing) { if (o.v.paused) { o.v.currentTime = want; o.v.play().catch(() => {}); } else if (Math.abs(o.v.currentTime - want) > 0.2) o.v.currentTime = want; }
      else if (!o.v.paused) o.v.pause();
    });
  }
  const jumps = document.getElementById("jumps");
  const jbtn = SCENES.map((sc, i) => { const b = document.createElement("button"); b.textContent = (i + 1) + " " + sc.name.split("：")[0].slice(0, 6); b.title = sc.name; b.onclick = () => render(sc.t0 + 0.001); jumps.appendChild(b); return b; });
  const stage = document.getElementById("stage"), seek = document.getElementById("seek"), pp = document.getElementById("pp"), tc = document.getElementById("tc");
  const fmt = (s) => String(Math.floor(s / 60)).padStart(2, "0") + ":" + (s % 60).toFixed(2).padStart(5, "0");
  function render(time) {
    t = Math.max(0, Math.min(TOTAL, time));
    HOSTS.forEach((h) => {
      const el = document.getElementById(h.id), w = el.contentWindow, tl = w && w.__timelines && w.__timelines[h.comp];
      const end = h.start + h.dur, on = t >= h.start && (t < end || (end >= TOTAL && t <= TOTAL));
      el.style.visibility = on ? "visible" : "hidden";
      if (tl && on) tl.seek(Math.min(t - h.start, h.dur), false);
    });
    syncAudio();
    jbtn.forEach((b, i) => b.classList.toggle("on", t >= SCENES[i].t0 && t < SCENES[i].t0 + SCENES[i].dur + (i === SCENES.length - 1 ? 1 : 0)));
    seek.value = t; tc.textContent = fmt(t) + " / " + fmt(TOTAL);
  }
  function loop(now) { if (!playing) return; render(t + ((now - last) / 1000) * speed); last = now; if (t >= TOTAL) { setPlaying(false); return; } requestAnimationFrame(loop); }
  function setPlaying(p) { playing = p; pp.textContent = p ? "❚❚" : "▶"; if (!p) syncAudio(); if (p) { if (t >= TOTAL) t = 0; last = performance.now(); requestAnimationFrame(loop); } }
  pp.onclick = () => setPlaying(!playing);
  seek.oninput = () => render(+seek.value);
  let holdTimer = null, held = false, wasPlaying = false;
  addEventListener("keydown", (e) => {
    if (/^Digit[1-9]$/.test(e.code) && SCENES[+e.code.slice(5) - 1]) { render(SCENES[+e.code.slice(5) - 1].t0 + 0.001); return; }
    if (e.code === "Space") { e.preventDefault(); setPlaying(!playing); }
    else if (e.code === "ArrowLeft") { e.preventDefault(); if (!e.repeat) render(t - 5); }
    else if (e.code === "ArrowRight") { e.preventDefault(); if (e.repeat || holdTimer || held) return;
      holdTimer = setTimeout(() => { holdTimer = null; held = true; wasPlaying = playing; speed = 2; if (!playing) setPlaying(true); syncAudio(); }, 300); }
  });
  addEventListener("keyup", (e) => {
    if (e.code !== "ArrowRight") return;
    if (holdTimer) { clearTimeout(holdTimer); holdTimer = null; render(t + 5); return; }
    if (held) { held = false; speed = 1; if (!wasPlaying) setPlaying(false); syncAudio(); }
  });
  function fit() { const w = document.getElementById("wrap"); stage.style.transform = "scale(" + Math.min(w.clientWidth / ${W}, w.clientHeight / ${H}) + ")"; }
  addEventListener("resize", fit); fit();
  const h0 = (location.hash.match(/t=([0-9.]+)/) || [])[1];
  render(h0 ? +h0 : 0);
  (document.fonts ? document.fonts.ready : Promise.resolve()).then(() => { render(t); document.body.dataset.ready = "1"; });
})();
</script>
</body></html>`;
writeFileSync(join(root, "preview.html"), html);
console.log("preview.html", (html.length / 1024).toFixed(0) + " KB", "hosts:", hosts.map((h) => `${h.id}@${h.start}+${h.dur}`).join(" "));
