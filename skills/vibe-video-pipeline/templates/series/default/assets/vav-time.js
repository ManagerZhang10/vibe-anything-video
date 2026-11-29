// 共用计时工具。场景里所有动画时间都从 window.VAV_TIMING（由 materials/timing.json 生成）算出来，不在动画里写死：
// 配音后每句的时长会变，只改 timing.json 那一张表。
(function () {
  const T = window.VAV_TIMING;
  const S = window.VAV_SERIES || {};
  const PUNCT = /[，。？！；：]/; // 只认中文标点——「2.0」不能被拆开
  function cw(ch) {
    if (/[　-〿＀-￯]/.test(ch)) return 0.5; // 中文标点
    if (/[一-鿿]/.test(ch)) return 1;
    if (ch === " ") return 0.3;
    return 0.55; // 拉丁字母 / 数字
  }
  const weight = (s) => [...s].reduce((a, c) => a + cw(c), 0);
  const scene = (id) => T.scenes.find((s) => s.id === id);
  const linesOf = (id) => T.lines.filter((l) => l.scene === id);
  // 第 L 句里第 idx 个字大约在第几秒被念到（按字权重线性估计）
  function charTime(L, idx) {
    const pre = weight([...L.text].slice(0, idx).join(""));
    return L.t + ((L.end - L.t) * pre) / weight(L.text);
  }
  // 子串 sub 在第 L 句里大约在第几秒被念到（绝对秒）
  function at(L, sub) {
    const i = L.text.indexOf(sub);
    return i < 0 ? L.t : charTime(L, [...L.text.slice(0, i)].length);
  }
  // 字幕分组：在标点后断开，再贪心合并到 maxW；一条字幕只放一个分句（不把还没说的半句提前挂上来）
  function groups(L, maxW) {
    maxW = maxW || 17;
    const segs = [];
    let cur = "";
    [...L.text].forEach((c) => {
      cur += c;
      if (PUNCT.test(c)) { segs.push(cur); cur = ""; }
    });
    if (cur) segs.push(cur);
    // 一段还是太长：先在「、」处断，再在中间附近断（不断在拉丁词中间）
    const split = (seg) => {
      if (weight(seg) <= maxW) return [seg];
      const cs = [...seg];
      let best = -1, bestD = 1e9;
      cs.forEach((c, i) => {
        if (i === 0 || i === cs.length - 1) return;
        if (/[A-Za-z0-9.\- ]/.test(cs[i - 1] || "") && /[A-Za-z0-9.\-]/.test(c)) return;
        const d = Math.abs(weight(cs.slice(0, i).join("")) - weight(seg) / 2) - (cs[i - 1] === "、" ? 3 : 0);
        if (d < bestD) { bestD = d; best = i; }
      });
      return best < 0 ? [seg] : split(cs.slice(0, best).join("")).concat(split(cs.slice(best).join("")));
    };
    const pieces = segs.flatMap(split);
    const merged = [];
    pieces.forEach((s) => {
      const last = merged[merged.length - 1];
      if (last && !PUNCT.test([...last].pop()) && weight(last + s) <= maxW) merged[merged.length - 1] = last + s;
      else merged.push(s);
    });
    let k = 0;
    return merged.map((text) => {
      const start = k;
      const cs = [...text].map((c, j) => ({ c, t: charTime(L, start + j) }));
      k += [...text].length;
      return { text, t0: charTime(L, start), t1: charTime(L, k), chars: cs };
    });
  }
  // 画面尺寸取自 series.json 的 canvas
  const W = (S.canvas || [1080, 1440])[0], H = (S.canvas || [1080, 1440])[1];
  window.VAV = { T, S, W, H, weight, scene, linesOf, charTime, at, groups };
})();
