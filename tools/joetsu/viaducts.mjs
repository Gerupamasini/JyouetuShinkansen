#!/usr/bin/env node
// 高架橋の種類と防音壁を決めて、route.json の spans（橋）と walls（防音壁）に書く。
//
//   node tools/joetsu/viaducts.mjs            route.py と city.py のあとに実行する。何度実行しても同じ結果になる
//   node tools/joetsu/viaducts.mjs hokuriku   ほかの路線（tools/<路線>/spans.mjs の値を使う）
//
// 線形・地形・建物は site/ にあるデータをそのまま読む（ほかのファイルの取得は要らない）。
//   [資] 資料の値、[推] 推定。出典は models/wayside/REFERENCES.md
import { readFileSync, writeFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { deckAt, Network } from "../../site/sim/js/network.js";
import { structures } from "../../site/sim/js/ground.js";
import { RealTerrain } from "../../site/sim/js/terrain.js";

const { route: ID, first, KNOTS, POSTS, BRIDGES, PC_BEAM = [0, 0], MEASURED, WALLS, wall, snow, SPECIAL } = await import(`../${process.argv[2] || "joetsu"}/spans.mjs`);
const REACH = 0.2; // MEASURED の種類を当てはめる範囲 (km)
const DIR = new URL(`../../site/sim/routes/${ID}/`, import.meta.url);
const json = (f) => JSON.parse(readFileSync(new URL(f, DIR)));
const bin = (f) => new Uint8Array(gunzipSync(readFileSync(new URL(f, DIR))));

// ---- 線路 -------------------------------------------------------------------

const route = json("route.json"), city = json("city.json");
const terrain = new RealTerrain(json("land.json"), async (n) => bin(`land/${n}.bin.gz`));
await Promise.all(terrain.sheets.map((s) => terrain.load(s)));
const net = Network.fromJSON(route.net), raw = new Map(route.net.edges.map((e) => [e.id, e]));

// 下り線を始めから終わりまでたどる
const line = [];
{
  let e = net.edges.get(first), dir = 1, u = 0;
  for (let i = 0; e && i < 200; i++) {
    line.push({ e, u });
    u += e.length;
    const n = net.next(e, dir);
    if (!n || n.dir < 0) break;
    e = n.edge;
  }
}
// 距離標と、下り線の始めからの距離の組。KNOTS がなければ、下り線の駅から作る
const knots = KNOTS || line.flatMap(({ e, u }) => net.stationsOn(e).filter((s) => s.name in POSTS).map((s) => [POSTS[s.name], u + s.s]));
if (knots.length !== Object.keys(POSTS).length) throw new Error(`下り線の駅が ${knots.length} しかない`);
const lerp = (l, v, a, b) => {
  let i = 0;
  while (i < l.length - 2 && l[i + 1][a] < v) i++;
  const [p, q] = [l[i], l[i + 1]];
  return p[b] + ((q[b] - p[b]) * (v - p[a])) / (q[a] - p[a]);
};
const post = (km) => lerp(knots, km * 1000, 0, 1), kmAt = (u) => lerp(knots, u, 1, 0) / 1000;
const main = (u) => {
  const q = line.findLast((q) => q.u <= u) || line[0];
  return { e: q.e, s: u - q.u, ...q.e.path.at(u - q.u, {}) };
};
const typeAt = (e, s) => structures(e).find((q) => s <= q.s1)?.type;
const slabs = [...net.edges.values()].filter((e) => e.kind === "slab" && structures(e).some((q) => q.type === "viaduct"));

/** 下り線の点 u を、並んで走る線路 e へ移す。横に離れていれば null */
const boxes = new Map(slabs.map((e) => [e, net.bounds(e)]));
function beside(e, u, far = 26) {
  const p = main(u), b = boxes.get(e);
  if (p.e === e) return p.s;
  if (p.x < b.x0 - far || p.x > b.x1 + far || p.z < b.z0 - far || p.z > b.z1 + far) return null;
  const n = e.path.nearest(p.x, p.z);
  if (n.d > far || Math.abs(Math.cos(e.path.at(n.s, {}).th - p.th)) < 0.98) return null;
  const q = e.path.at(n.s, {}), along = (q.x - p.x) * Math.cos(p.th) + (q.z - p.z) * Math.sin(p.th);
  return Math.abs(along) < 1.5 ? n.s : null; // 端より先は、並んでいるとはみなさない
}

// ---- 橋 ---------------------------------------------------------------------

/** 水面、なければいちばん低い所を、橋の中央に合わせる（距離標の誤差は 200 m ほどまで） */
function centre(b) {
  const c = post(b.km);
  if (/橋$/.test(b.name)) return c;
  const at = [];
  for (let d = -220; d <= 220; d += 5) {
    const p = main(c + d);
    let wet = 0;
    for (const o of [-8, 0, 8]) wet = Math.max(wet, terrain.land(p.x - Math.sin(p.th) * o, p.z + Math.cos(p.th) * o).water);
    at.push({ d, wet: wet > 0.5, h: p.y - terrain.height(p.x, p.z), open: typeAt(p.e, p.s) === "viaduct" });
  }
  const w = at.filter((q) => q.wet);
  if (w.length > 1) {
    const mid = (w[0].d + w.at(-1).d) / 2, room = b.len / 2 - (w.at(-1).d - w[0].d) / 2 - 10;
    return c + (Math.abs(mid) > room ? mid - Math.sign(mid) * Math.max(0, room * 0.4) : 0); // 水面が橋の中に収まる分だけ動かす
  }
  const deep = at.filter((q) => Math.abs(q.d) <= 130 && q.open).reduce((a, q) => (q.h > a.h ? q : a)), here = at.find((q) => q.d === 0);
  return c + (deep.h - here.h > 1.2 ? deep.d : 0);
}

/** 橋脚の割り付け: 中央の径間を最大支間にし、残りを等分する。支間の資料がない橋は 34 m 以下の桁 [推] */
function piers(b, a, z) {
  const L = z - a, M = b.max || 34;
  if (SPECIAL[b.name]?.piers) return SPECIAL[b.name].piers(a, z);
  let n = Math.max(1, Math.ceil(L / M - 0.03));
  if (!b.max || n > 6) return Array.from({ length: n + 1 }, (_, i) => a + (L * i) / n);
  for (n = 3; (L - M) / (n - 1) > M * 1.03; n++);
  const k = (n - 1) >> 1, side = (L - M) / (n - 1), out = [a];
  for (let i = 0; i < n; i++) out.push(out.at(-1) + (i === k ? M : side));
  return out;
}
/** stay・truss など（SPECIAL）のほかは、var 桁高の変わる箱桁（最大支間 70 m 以上 [推]）、box 桁高の一定な箱桁、beam PC・RC の桁を並べた橋 */
const form = (b) => (SPECIAL[b.name]?.form || (!b.max ? "beam" : b.max >= 70 ? "var" : "box"));

const r1 = (v) => Math.round(v * 10) / 10;
const plan = BRIDGES.map((b) => {
  const c = centre(b), p = main(c), open = structures(p.e).find((q) => p.s <= q.s1);
  // トンネルの坑口にかかる橋は、明かり区間に収まるよう寄せる
  let a = c - b.len / 2, z = c + b.len / 2;
  const lo = c - p.s + open.s0, hi = c - p.s + open.s1;
  if (hi - lo > b.len && hi < c + 5000 && z > hi && typeAt(p.e, open.s1 + 1) === "tunnel") (a -= z - hi), (z = hi);
  if (hi - lo > b.len && a < lo && typeAt(p.e, open.s0 - 1) === "tunnel") (z += lo - a), (a = lo);
  return { ...b, a, z, form: form(b), at: piers(b, a, z), shift: c - post(b.km) };
}).sort((p, q) => p.a - q.a);
for (let i = 1; i < plan.length; i++) if (plan[i].a < plan[i - 1].z) { // 隣り合う橋は、端の橋脚を共用する
  plan[i].at[0] = plan[i].a = plan[i - 1].z;
  if (plan[i].at[1] - plan[i].a < 8) plan[i].at.splice(1, 1);
}

let named = 0;
for (const e of slabs) {
  const J = raw.get(e.id), auto = (J.spans || []).filter((q) => !q[4]), out = []; // 5 つめの値（名前）があるのは、前にここで書いたもの
  for (const b of plan) {
    const s = [b.a, b.z, ...b.at].map((u) => beside(e, u));
    if (s[0] === null && s[1] === null) continue;
    const at = s.slice(2).filter((v) => v !== null).sort((p, q) => p - q);
    if (at.length < 2) continue;
    let [p, q] = [at[0], at.at(-1)];
    const V = structures(e).filter((t) => t.type === "viaduct" && t.s1 > p + 20 && t.s0 < q - 20);
    if (!V.length) continue;
    p = Math.max(p, V[0].s0);
    q = Math.min(q, V.at(-1).s1);
    out.push([r1(p), r1(q), at.filter((v) => v > p - 0.05 && v < q + 0.05).map(r1), b.form, b.name, ...(SPECIAL[b.name]?.tower ? [SPECIAL[b.name].tower] : [])]);
    named++;
  }
  for (const [a, z, at] of auto) {
    if (z - a < 20) continue; // 線路の切れ目にかかって残った、ごく短い区間
    if (out.some((q) => q[4] && q[1] > a && q[0] < z)) {
      // 名前のある橋の外にはみ出した長い区間は、残りを別の橋にする
      const free = out.filter((q) => q[1] > a && q[0] < z).sort((p, q) => p[0] - q[0]);
      let from = a;
      for (const q of [...free, [z, z]]) {
        if (q[0] - from > 60) out.push([r1(from), r1(q[0]), split(from, q[0]), "box"]);
        from = Math.max(from, q[1]);
      }
      continue;
    }
    const p = e.path.at((a + z) / 2, {}), km = kmAt(nearest(p.x, p.z).u);
    out.push([a, z, at, km > PC_BEAM[0] && km < PC_BEAM[1] ? "beam" : "box"]);
  }
  if (out.length) J.spans = out.sort((p, q) => p[0] - q[0]);
  else delete J.spans;
}
function split(a, z) {
  const n = Math.max(1, Math.round((z - a) / 40));
  return Array.from({ length: n - 1 }, (_, i) => r1(a + ((z - a) * (i + 1)) / n));
}

// ---- 防音壁 -----------------------------------------------------------------

/** 点にいちばん近い下り線の距離（200 m ごとの点で探し、その前後だけを細かく見る） */
function nearest(x, z) {
  nearest.pts ||= Array.from({ length: Math.floor(line.at(-1).u / 200) }, (_, i) => ({ u: i * 200, ...main(i * 200) }));
  let best = { d: Infinity };
  for (const p of nearest.pts) {
    const d = Math.hypot(p.x - x, p.z - z);
    if (d < best.d) best = { u: p.u, d };
  }
  for (let u = best.u - 200; u <= best.u + 200; u += 20) {
    const p = main(Math.max(0, u)), d = Math.hypot(p.x - x, p.z - z);
    if (d < best.d) best = { u: Math.max(0, u), d };
  }
  return best;
}

// 建物を 64 m の升目に入れる
const grid = new Map(), G = 64;
for (const [i, j] of city.tiles) {
  const b = bin(`city/${i}_${j}.bin.gz`), n = b.length / 16, u = (k) => new Uint16Array(b.buffer.slice(b.byteOffset + k * n * 2, b.byteOffset + (k + 1) * n * 2));
  const X = u(0), Z = u(1), L = u(2), W = u(3);
  for (let k = 0; k < n; k++) {
    const kind = b[12 * n + k] >> 4;
    if (kind > 2) continue; // 住宅と集合住宅だけを数える
    const x = i * city.size + X[k] / 32, z = j * city.size + Z[k] / 32, c = `${Math.floor(x / G)},${Math.floor(z / G)}`;
    if (!grid.has(c)) grid.set(c, []);
    grid.get(c).push([x, z, Math.min(L[k], W[k]) / 40, Math.min(3, (L[k] * W[k]) / 400 / 120)]);
  }
}
/** 線路の片側の家の近さと多さ: {dense: 60 m 以内の重みの和, any: 100 m 以内の数} */
function homes(p, side) {
  const c = Math.cos(p.th), s = Math.sin(p.th), R = 110;
  let dense = 0, any = 0;
  for (let i = Math.floor((p.x - R) / G); i <= Math.floor((p.x + R) / G); i++) for (let j = Math.floor((p.z - R) / G); j <= Math.floor((p.z + R) / G); j++) {
    for (const [x, z, r, w] of grid.get(`${i},${j}`) || []) {
      const al = Math.abs((x - p.x) * c + (z - p.z) * s), o = ((z - p.z) * c - (x - p.x) * s) * side - 3.4 - r;
      if (o < 0 || al > 60 || o > 100) continue;
      any++;
      if (al < 40 && o < 60) dense += Math.max(0.4, w) * (1 - o / 60);
    }
  }
  return { dense, any };
}

const STEP = 10, runs = []; // {e, side, c: [{s, km, dense, any, pin}]}
for (const e of slabs) for (const side of e.pair ? [-e.pair] : [-1, 1]) for (const q of structures(e)) {
  if (q.type !== "viaduct" || q.s1 - q.s0 < 5) continue;
  const n = Math.max(1, Math.round((q.s1 - q.s0) / STEP)), l = (q.s1 - q.s0) / n, c = [], down = line.some((p) => p.e === e) && side < 0;
  for (let i = 0; i < n; i++) {
    const s = q.s0 + (i + 0.5) * l, p = e.path.at(s, {}), km = kmAt(nearest(p.x, p.z).u);
    c.push({ s, l, km, ...homes(p, side), wall: deckAt(e, s)[side < 0 ? 0 : 1] < 0, pin: down && MEASURED.find(([k]) => Math.abs(k - km) < REACH)?.[1] });
  }
  const box = (k, w) => c.map((_, i) => {
    const a = c.slice(Math.max(0, i - w), i + w + 1);
    return a.reduce((t, q) => t + q[k], 0) / a.length;
  });
  const d = box("dense", 7), y = box("any", 5);
  c.forEach((q, i) => Object.assign(q, { dense: d[i], any: y[i] }));
  runs.push({ e, side, c });
}
/** 印 v の並びから、短い切れ目 (gap m) を埋め、短い区間 (len m) を消す */
function tidy(v, l, gap, len) {
  const out = v.slice();
  for (const [want, m] of [[false, gap], [true, len]]) {
    for (let i = 0; i < out.length; ) {
      let j = i;
      while (j < out.length && out[j] === out[i]) j++;
      if (out[i] === want && (j - i) * l < m && (want || (i > 0 && j < out.length))) out.fill(!want, i, j);
      i = j;
    }
  }
  return out;
}
const flag = (r, t) => tidy(r.c.map((q) => q.dense > t), r.c[0].l, 90, 120);
/** 資料のある区間の本線で、延長の合計が want になる密度のしきい値 */
function level(want) {
  const N = runs.filter((r) => r.e.pair);
  const total = (t) => N.reduce((a, r) => a + flag(r, t).reduce((b, v, i) => b + (v && r.c[i].wall && r.c[i].km > WALLS.from ? r.c[i].l : 0), 0), 0);
  let a = 0, b = 60;
  for (let i = 0; i < 24; i++) total((a + b) / 2) > want ? (a = (a + b) / 2) : (b = (a + b) / 2);
  return { t: b, m: total(b) };
}
const [raise, absorb] = WALLS.at ? WALLS.at.map((v) => ({ t: v })) : [level(WALLS.raise), level(WALLS.absorb)];
const sum = {};
const walls = new Map();
for (const r of runs) {
  const l = r.c[0].l, up = flag(r, raise.t), ab = flag(r, absorb.t), town = tidy(r.c.map((q) => q.any > 0.5), l, 200, 150);
  const kind = r.c.map((q, i) => {
    if (q.pin) return q.pin;
    const base = !town[i] && !up[i] && !ab[i] ? "l" : wall(q.km); // 家のない所と、山あいは、低い直壁 [推]
    return base + (ab[i] ? "a" : "") + (up[i] ? (q.dense > raise.t * 1.35 ? "c" : "k") : "");
  });
  // 透明板と不透明の板が細かく入れ替わらないよう、ひと続きの嵩上げは多い方にそろえる
  for (let i = 0; i < kind.length; ) {
    let j = i;
    while (j < kind.length && up[j] === up[i]) j++;
    if (up[i]) {
      const c = kind.slice(i, j).filter((k) => k.endsWith("c")).length * 2 > j - i ? "c" : "k";
      for (let k = i; k < j; k++) if (!r.c[k].pin) kind[k] = kind[k].slice(0, -1) + c;
    }
    i = j;
  }
  const out = [];
  kind.forEach((k, i) => {
    const s0 = r1(r.c[i].s - l / 2), s1 = r1(r.c[i].s + l / 2);
    if (r.c[i].wall && r.e.pair) sum[k] = (sum[k] || 0) + l;
    if (out.at(-1)?.[2] === k && out.at(-1)[1] === s0) out.at(-1)[1] = s1;
    else out.push([s0, s1, k]);
  });
  if (!walls.has(r.e.id)) walls.set(r.e.id, {});
  (walls.get(r.e.id)[r.side] ||= []).push(...out);
}
for (const [id, w] of walls) {
  const J = raw.get(id);
  // 複線の相手のない線路は、[左側の一覧, 右側の一覧]。相手のある線路は、外側だけの一覧
  J.walls = J.pair ? w[-J.pair] : [w[-1], w[1]];
}

// 消雪の散水設備
for (const e of slabs) {
  const p = e.path.at(e.length / 2, {}), J = raw.get(e.id);
  if (snow(kmAt(nearest(p.x, p.z).u))) J.snow = 1;
  else delete J.snow;
}

writeFileSync(new URL("route.json", DIR), JSON.stringify(route));
for (const b of plan) console.log(`${b.name.padEnd(9, "　")} ${b.form.padEnd(4)} 補正 ${String(Math.round(b.shift)).padStart(5)} m  径間 ${b.at.slice(1).map((v, i) => r1(v - b.at[i])).join("+")}`);
console.log(`橋 ${plan.length} か所（線路ごとに数えて ${named}）`);
console.log(`密度のしきい値 嵩上げ ${raise.t.toFixed(2)}、吸音板 ${absorb.t.toFixed(2)}`, WALLS.at ? "" : `延長 ${raise.m.toFixed(0)} / ${absorb.m.toFixed(0)} m（資料 ${WALLS.raise} / ${WALLS.absorb} m）`);
console.log("防音壁の延長（本線の片側ずつ、km）", Object.fromEntries(Object.entries(sum).sort((a, b) => b[1] - a[1]).map(([k, v]) => [k, +(v / 1000).toFixed(1)])));
