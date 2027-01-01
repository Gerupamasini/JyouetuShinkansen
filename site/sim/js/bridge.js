// 高架橋の寸法: 桁の高さ、橋脚の一覧、防音壁の高さ（描画に依存しない）
import { clamp } from "./curve.js";
import { wallAt } from "./network.js";

/** 赤谷川橋梁の、補剛桁の高さ・アーチの骨の厚さ・頂部のすき間・鉛直材の間隔・起拱点の深さの範囲 (m) [推] */
export const ARCH = { girder: 3.4, rib: 1.3, crown: 0.5, step: 14, min: 18, max: 36 };

/**
 * 桁の高さ (m)。径間 at（橋脚の位置と両端）と形式から決める [推]
 *   beam 支間の 1/16、box 1/17、var 橋脚の上で 1/16・中央で 1/32（放物線）、arch 補剛桁の一定の高さ、stay（斜材で吊る桁）1/42、truss 床組の一定の高さ
 */
export function girderDepth(form, at) {
  const L = at.slice(1).map((v, i) => v - at[i]), max = Math.max(...L);
  if (form === "arch") return () => ARCH.girder;
  if (form === "stay") return () => clamp(max / 42, 2.2, 3.6);
  if (form === "truss") return () => 1.6;
  if (form === "beam") return () => clamp(max / 16, 1.5, 2.4);
  if (form !== "var") return () => clamp(max / 17, 1.8, 4.2);
  const low = clamp(max / 32, 2.2, 3.6);
  const top = at.map((_, i) => (i && i < L.length ? clamp(Math.max(L[i - 1], L[i]) / 16, low, 7.5) : low));
  return (s) => {
    let i = 0;
    while (i < L.length - 1 && s > at[i + 1]) i++;
    // 端の径間では、中間の橋脚の側から 65 % まで高さを変える
    const w = (d, end) => Math.max(0, 1 - d / (L[i] * (end ? 0.65 : 0.5))) ** 2;
    return low + (top[i] - low) * w(s - at[i], i === L.length - 1) + (top[i + 1] - low) * w(at[i + 1] - s, i === 0);
  };
}

/** 線路 e の長い径間の橋 {list: [{s0, s1, form, at, depth, tower: 塔の高さ}], piers: [{s, depth, tee, wide: 塔の立つ幅の広い橋脚, open: [ラーメンが続く側]}]} */
export function bridges(e) {
  if (e._br?.rev === e.rev) return e._br;
  const list = (e.spans || []).map(([s0, s1, l, form = "box", , tower = 0]) => {
    const at = [s0, ...l.filter((v) => v > s0 + 1 && v < s1 - 1), s1];
    return { s0, s1, form, at, tower, depth: girderDepth(form, at) };
  });
  const piers = [];
  for (const q of list) for (const s of q.at) {
    const d = q.depth(s), o = piers.find((p) => Math.abs(p.s - s) < 1.5); // 隣り合う橋は、端の橋脚を共用する
    if (o) (o.depth = Math.max(o.depth, d)), (o.tee &&= q.form === "beam");
    else piers.push({ s, depth: d, tee: q.form === "beam", wide: q.form === "stay" && s !== q.s0 && s !== q.s1 });
  }
  for (const p of piers) p.open = [-1, 1].filter((d) => !list.some((q) => p.s + d * 2 > q.s0 && p.s + d * 2 < q.s1));
  return (e._br = { rev: e.rev, list, piers });
}

/** 壁の種類 → 床版の上面からの高さ (m)。X: 部品キットの寸法（extras） */
export const topOf = (k, X) => (/[ck]/.test(k) ? X.fence_raised : k[0] === "l" ? X.fence_low : X.fence_top);

/** 線路 e の s・side 側の防音壁の上端の、床版の上面からの高さ (m)。X: 部品キットの寸法（extras） */
export const wallTop = (e, s, side, X) => topOf(wallAt(e, s, side), X);
