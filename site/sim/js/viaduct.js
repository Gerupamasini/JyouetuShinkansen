// 高架橋の組み立て: 構造の種類（標準ラーメン・桁・箱桁・逆ランガーアーチ・斜張橋・トラス）と、橋脚・防音壁・消雪設備
//
// 部品は blender/wayside/viaduct.py。左半分だけの形なので、右は裏返して（turn）使う。
import { ARCH, bridges, topOf } from "./bridge.js";
import { clamp } from "./curve.js";
import { frameAt, frameMatrix } from "./kit.js";
import { FORMATION } from "./ground.js";
import { wallAt } from "./network.js";

const M = 2.5; // 部品 1 つの長さ
const GAP = 0.16; // 支承の高さ
const TIE = { from: 12, step: 6.5 }; // 中層梁を入れる高さと、その間隔 [推]
const WIDE = 3.75; // 塔の立つ橋脚の幅の倍率
const JACKET = 0.3; // 柱を鋼板で巻いた高架橋の割合 [推]

const mod4 = (k) => ((k % 4) + 4) % 4;
/** 整数 → 0〜1 の決まった乱数 */
const hash = (n) => {
  let v = Math.imul(n ^ 0x9e3779b9, 0x85ebca6b);
  v = Math.imul(v ^ (v >>> 13), 0xc2b2ae35);
  return ((v ^ (v >>> 16)) >>> 0) / 4294967296;
};

/** 遠く用: 全部の材質を 1 つにまとめ、透明な部品は省いたもの */
function plain(kit) {
  const mat = kit.materials.get("Way_Concrete");
  return (kit.plain ||= Object.fromEntries(Object.entries(kit.lod).map(([k, l]) => [k, l.filter((p) => !p.mat.transparent).map((p) => ({ ...p, mat }))])));
}

/**
 * 線路 e の高架橋 q のうち、a〜c を b に加える。
 * wide(s, side): 床版の端まで（-1 は壁のある端）、columns: 橋脚の位置 [{s, k: 物差しの番号, d: 番号の進む向き}]（c より少し先まで）、blocked(枠)
 */
export function buildViaduct(b, kit, ground, { e, q, a, c, lod, wide, columns, blocked }) {
  const P = lod === 0 ? kit.parts : lod === 1 ? kit.lod : plain(kit), X = kit.extras, F = FORMATION[e.kind], B = bridges(e);
  const memo = new Map();
  const get = (s) => {
    const k = Math.round(s * 1000);
    let f = memo.get(k);
    if (!f) memo.set(k, (f = frameAt(e.path, s, false, -F)));
    return f;
  };
  const over = (s) => B.list.find((o) => s > o.s0 && s < o.s1);
  const fence = (s, side) => (s > q.s0 && s < q.s1 && wide(s, side) < 0 ? wallAt(e, s, side) : null);
  const depthTo = (f, z) => f[1] - ground.height(f[0] + f[9] * z, f[2] + f[11] * z);
  // 部品を枠 f に置く。x 前後、y 上下、z 右
  const put = (name, f, x, y, z, o) => b.put(P[name], frameMatrix(f, b.origin, x, y, z, o), true);
  /** y0 から下へ h だけ、同じ部品を積む */
  const stack = (name, f, x, y0, z, h, o) => {
    const n = lod === 2 ? 1 : Math.max(1, Math.round(h / X.unit));
    for (let i = 0; i < n; i++) put(name, f, x, y0 - (h * i) / n, z, { ...o, sy: h / n / X.unit });
  };
  /** 橋脚の部品の片側: 外側は外形のまま、複線の内側は中央まで */
  const half = (s, side) => {
    const w = wide(s, side);
    return w < 0 ? ["Outer", 1] : w <= 2.6 ? ["Inner", w / 2.15] : ["Outer", w / X.edge];
  };
  /** 床版の上面の点（y 上、z 右） */
  const point = (s, y, z, f = get(s)) => [0, 1, 2].map((j) => f[j] + f[6 + j] * y + f[9 + j] * z);
  /** 長さ 1 の部品を、2 点 A・B の間に渡す */
  const strut = (name, A, B, o) => {
    const d = B.map((v, j) => v - A[j]), L = Math.hypot(...d), [x, y, z] = d.map((v) => v / L);
    if (L < 0.05) return;
    const r = Math.abs(y) > 0.99 ? [0, 0, 1] : [-z / Math.hypot(x, z), 0, x / Math.hypot(x, z)]; // 右（水平）
    b.put(P[name], frameMatrix([...A, x, y, z, r[1] * z - r[2] * y, r[2] * x - r[0] * z, r[0] * y - r[1] * x, ...r], b.origin, 0, 0, 0, { ...o, sx: L }), true);
  };
  const wall = (f, s, x, y0, h, { sx = 1, sz = 1 } = {}) => {
    for (const side of [-1, 1]) {
      const [part, w] = half(s, side);
      if (w > 0.02) stack(`Wall${part}`, f, x, y0, 0, h, { turn: side > 0, sx, sz: part === "Outer" ? w * sz : w });
    }
  };

  // ---- 床版・桁・壁。桁の種類の変わり目で分けてから、部品の長さで割る ----
  const cuts = [a, ...B.list.flatMap((o) => [o.s0, o.s1]).filter((s) => s > a + 0.3 && s < c - 0.3).sort((p, r) => p - r), c];
  const last = [-1, 1].map((side) => fence(a - 1.2, side));
  const post = (s, side, k0, k1) => k0 !== k1 && lod < 2 && s > 0.01 && s < e.length - 0.01
    && put("FencePost", get(s), 0, X.curb, 0, { turn: side > 0, sy: Math.max(...[k0, k1].map((k) => (k ? topOf(k, X) : 0))) - X.curb });
  for (let g = 1; g < cuts.length; g++) {
    const from = cuts[g - 1], len = cuts[g] - from;
    if (len < 0.01) continue;
    const n = Math.max(1, Math.round(len / (lod === 2 ? 10 : M))), l = len / n;
    for (let i = 0; i < n; i++) {
      const s = from + i * l, mid = s + l / 2, o = over(mid);
      const fr = (x) => get(s + x), tag = (x, v) => Object.assign(get(s + x).slice(), v);
      const du = Math.floor(hash(Math.round(mid / M)) * 4) / 4; // 雨だれの模様の繰り返しを目立たなくする
      const deep = o && ((x) => tag(x, { h: o.depth(s + x) })), stretch = (v, f) => (v[1] = v[1] * f.h - X.slab);
      const rib = o?.form === "arch" && arch(o, ground, get);
      let inner = 0;
      for (const side of [-1, 1]) {
        const opt = { sx: l / M, turn: side > 0, len: M, du }, w = wide(mid, side), out = w < 0, j = side < 0 ? 0 : 1;
        if (out) b.bend(P.DeckOuter, fr, opt);
        else if (w > 0.02) {
          // 幅の変わる所は、両端の幅で台形にする
          const w0 = wide(s + 0.01, side), w1 = wide(s + l - 0.01, side), u0 = w0 < 0 ? w : w0, u1 = w1 < 0 ? w : w1;
          if (Math.abs(u1 - u0) < 0.01) b.bend(P.DeckInner, fr, { ...opt, sz: w / 2.15 });
          else b.bend(P.DeckInner, (x) => tag(x, { w: (u0 + ((u1 - u0) * x) / l) / 2.15 }), { ...opt, adjust: (v, f) => (v[2] *= f.w) });
          inner++;
        }
        const [part, sz] = half(mid, side);
        if (!o) {
          if (out) b.bend(P.Beam, fr, opt);
        } else if (o.form === "beam") b.bend(P.IBeam, deep, { ...opt, dz: side * X.ibeam_y, adjust: stretch });
        else if (sz > 0.02) b.bend(P[`Box${part}`], deep, { ...opt, sz, adjust: stretch });
        if (rib && sz > 0.02 && mid > rib.a && mid < rib.b) b.bend(P[`Rib${part}`], (x) => rib.frame(s + x), { ...opt, sz, sy: ARCH.rib });
        const k = out ? wallAt(e, mid, side) : null;
        post(s, side, last[j], k);
        last[j] = k;
        if (!k) continue;
        b.bend(P[`Fence_${k[0]}`], fr, opt);
        for (const t of k.slice(1)) if (lod < 2 || t !== "a") b.bend(P[`Fence_${t}`], fr, opt);
        if (e.snow && lod < 2) b.bend(P.SnowPipe, fr, opt);
      }
      if (!o && inner === 2) b.bend(P.Beam, fr, { sx: l / M, len: M, dz: X.beam_y }); // 両側とも床版が続く線路は、真下に梁と柱
    }
  }
  if (c > q.s1 - 0.01) for (const side of [-1, 1]) post(c, side, last[side < 0 ? 0 : 1], null);
  if (e.snow && lod === 0) {
    for (let i = Math.ceil(a / 5); i * 5 < c; i++) for (const side of [-1, 1]) if (fence(i * 5, side)) put("SnowHead", get(i * 5), 0, 0, 0, { turn: side > 0 });
  }

  // ---- 標準ラーメンの柱と梁 ----
  const near = (s) => B.list.some((o) => s > o.s0 - 3.5 && s < o.s1 + 3.5);
  const cols = columns.filter((p) => !near(p.s)).map((p) => ({ ...p, f: upright(get(p.s).slice()) })).filter((p) => !blocked(p.f));
  cols.forEach((p, i) => {
    if (p.s >= c) return;
    const { f, s, k, d } = p, w = [wide(s, -1), wide(s, 1)], under = X.beam_h, next = cols[i + 1];
    const shell = hash(Math.floor(k / 4) * 7 + 3) < JACKET ? "ColumnJacket" : "Column";
    const col = (z, y = under) => {
      const h = depthTo(f, z) - y;
      if (h > 0.2) stack(shell, f, 0, -y, z, h + 0.4, {});
    };
    if (w[0] >= 0 && w[1] >= 0 && w[0] + w[1] > 2) col(0);
    // 中層梁の段数。片側だけ広い床版（駅の構内など）では、相手の柱がなく途中で切れるので入れない
    const ties = (t) => ([-1, 1].some((side) => wide(t.s, side) > 2.6) ? 0 : Math.max(0, Math.floor((depthTo(t.f, 0) - TIE.from) / TIE.step) + 1)), high = ties(p);
    const same = next && next.s - s < X.pier_pitch * 1.3 && Math.floor(next.k / 4) === Math.floor(k / 4); // 次の柱も同じラーメン
    for (const side of [-1, 1]) {
      const turn = side > 0, x = w[turn ? 1 : 0];
      if (x < 0) {
        put("CapOuter", f, 0, 0, 0, { turn });
        col(side * X.beam_y);
        for (let t = 1; t <= high; t++) put("TieCross", f, 0, -TIE.step * t, 0, { turn, sz: X.beam_y });
        const lv = same ? Math.min(high, ties(next)) : 0, m = lod === 2 ? 1 : 4, l = same ? (next.s - s) / m : 0;
        for (let t = 1; t <= lv; t++) for (let j = 0; j < m; j++) b.bend(P.TieBeam, (r) => get(s + j * l + r), { sx: l / M, turn, len: M, dy: -TIE.step * t });
        if (lod === 2) continue;
        put("Haunch", f, 0, 0, 0, { turn });
        // 調整桁の受け口: ラーメンの端の柱の外側
        if (lod === 0) for (const g of [-1, 1]) {
          if (mod4(k) !== (g * d > 0 ? 3 : 0)) continue;
          const u = s + g * X.lap;
          if (u > q.s0 + 1 && u < q.s1 - 1 && !near(u + g * 6)) put((g > 0) !== turn ? "GerberA" : "GerberB", get(u), 0, 0, 0, { turn });
        }
        if (mod4(k) === 1) {
          const y = X.slab + 0.9, h = depthTo(f, side * X.beam_y) - y;
          put("DrainHead", f, 0, 0, 0, { turn });
          if (h > 0.2) stack("Drain", f, 0, -y, 0, h + 0.2, { turn });
        }
      } else if (x > 0.05) {
        put("CapInner", f, 0, 0, 0, { turn, sz: x / 2.15 });
        for (let t = 1; t <= high; t++) put("TieCross", f, 0, -TIE.step * t, 0, { turn, sz: x });
        if (x > 3.2 && (turn || !e.deck)) col(side * (x - 0.5), X.slab + X.cap_mid); // 広い床版（ホームの下）の中ほど
      }
    }
  });

  // ---- 塔と斜材、トラス。線路の外側だけに付ける ----
  /** 斜張橋（塔 1 本なら支間の端近くまで吊る）・エクストラドーズド橋 */
  const stays = (o, side) => {
    const z = side * (X.edge + X.pylon_y), at = o.at, N = at.length - 1, L = at.slice(1).map((v, i) => v - at[i]);
    for (let i = 1; i < N; i++) {
      const s = at[i], f = upright(get(s).slice());
      if (s >= a && s < c) {
        stack("Pylon", f, 0, o.tower, z, o.tower + X.slab + o.depth(s) + GAP + X.head_h + 1, {});
        put("PylonTop", f, 0, o.tower, z);
      }
      for (const d of [-1, 1]) {
        const reach = N === 2 ? L[d < 0 ? 0 : 1] * 0.94 : Math.min(Math.max(L[i - 1], L[i]) * 0.44, L[d < 0 ? i - 1 : i] * 0.9);
        const n = Math.max(5, Math.round(reach / (N === 2 ? 8 : 5)));
        for (let k = 0; k < n; k += lod === 2 ? 2 : 1) {
          const t = k / (n - 1), u = s + d * reach * (0.18 + 0.82 * t);
          if (u >= a && u < c) strut("Cable", point(s, o.tower * (0.5 + 0.46 * t), z, f), point(u, 0.1, side * (X.edge + 0.3)));
        }
      }
    }
  };
  /** 曲弦でない連続トラス: 斜材をジグザグに、格点ごとに垂直材を入れる */
  const truss = (o, side) => {
    const z = side * (X.edge + X.truss_y), H = X.truss_h, low = -0.7, node = [o.at[0]];
    for (let i = 1; i < o.at.length; i++) {
      const l = o.at[i] - o.at[i - 1], n = 2 * Math.max(1, Math.round(l / 22));
      for (let j = 1; j <= n; j++) node.push(o.at[i - 1] + (l * j) / n);
    }
    const N = node.length - 1, bottom = (i) => point(node[i], low, z), top = (i) => point(node[i], H, z), middle = (i) => point(node[i], H, (-side * 4.3) / 2);
    for (let i = 0; i <= N; i++) {
      if (node[i] < a || node[i] >= c) continue;
      if (i < N) {
        strut("Member", bottom(i), bottom(i + 1), { sy: 1.5 });
        if (i % 2) strut("Member", top(i), bottom(i + 1));
        else strut("Member", bottom(i), top(i + 1));
        if (i && i < N - 1) strut("Member", top(i), top(i + 1), { sy: 1.3 });
      }
      if (!i || i === N) continue;
      strut("Member", bottom(i), top(i), { sy: 0.6, sz: 0.6 });
      strut("Member", top(i), middle(i), { sz: 0.8 });
      if (lod < 2 && i < N - 1) strut("Member", i % 2 ? top(i) : middle(i), i % 2 ? middle(i + 1) : top(i + 1), { sy: 0.5, sz: 0.5 });
    }
  };

  // ---- 桁の橋脚 ----
  for (const p of B.piers) {
    if (p.s < a || p.s >= c || p.s < q.s0 + 0.5 || p.s > q.s1 - 0.5) continue;
    const f = upright(get(p.s).slice()), top = X.slab + p.depth + GAP, head = p.tee ? "Tee" : "Head", hh = p.tee ? X.tee_h : X.head_h;
    for (const side of [-1, 1]) {
      const turn = side > 0, [part, sz] = half(p.s, side);
      if (sz < 0.02) continue;
      put(head + part, f, 0, -top, 0, { turn, sz: p.wide && part === "Outer" ? WIDE * 0.84 : sz });
      if (lod === 2) continue;
      if (p.tee) put("Bearing", f, 0, -top, side * X.ibeam_y, {});
      else if (part === "Outer") put("Bearing", f, 0, -top, side * 0.5, {});
      if (top > X.beam_h + 0.3) for (const g of p.open) put("Seat", f, g * 0.7, -top, 0, { turn, sy: top - X.beam_h, sz: part === "Outer" ? 1.95 : 2.15 * sz });
    }
    const h = depthTo(f, 0) - top - hh;
    if (h > 0.2) wall(f, p.s, 0, -top - hh, h + 1.5, { sz: p.wide ? WIDE : 1 });
  }
  for (const o of B.list) {
    if (lod < 2 && o.form === "beam") {
      // 桁どうしをつなぐ横桁
      for (let i = 1; i < o.at.length; i++) {
        const L = o.at[i] - o.at[i - 1], n = Math.max(2, Math.round(L / 7.5));
        for (let j = 0; j <= n; j++) {
          const s = o.at[i - 1] + 0.5 + ((L - 1) * j) / n;
          if (s < a || s >= c) continue;
          for (const side of [-1, 1]) {
            const [part, w] = half(s, side);
            if (w > 0.02) put("Diaphragm", get(s), 0, -X.slab, 0, { turn: side > 0, sy: o.depth(s), sz: part === "Outer" ? X.ibeam_y : 2.15 * w });
          }
        }
      }
    }
    if (o.form === "stay" || o.form === "truss") for (const side of [-1, 1]) if (wide((o.s0 + o.s1) / 2, side) < 0) (o.form === "stay" ? stays : truss)(o, side);
    if (o.form !== "arch") continue;
    // アーチの骨と補剛桁をつなぐ鉛直材、起拱点のかたまり
    const r = arch(o, ground, get), n = Math.round((r.b - r.a) / ARCH.step);
    for (let i = 0; i <= n; i++) {
      const s = r.a + ((r.b - r.a) * i) / n;
      if (s < a || s >= c) continue;
      const f = upright(get(s).slice()), y = X.slab + ARCH.girder, h = r.depth(s) - ARCH.rib / 2 - y;
      if (i && i < n) h > 0.4 && wall(f, s, 0, -y, h + 0.2, { sx: 0.5, sz: 0.76 });
      else for (const side of [-1, 1]) {
        const [part, sz] = half(s, side);
        put(`Head${part}`, f, 0, 1.6 - r.depth(s), 0, { turn: side > 0, sx: 2, sy: 4.5, sz });
      }
    }
  }
}

/** 逆ランガーアーチの骨。いちばん長い径間に、両岸の地面のすぐ上から補剛桁の下まで上がる放物線を描く */
function arch(o, ground, get) {
  if (o.arch) return o.arch;
  let i = 1;
  for (let j = 1; j < o.at.length; j++) if (o.at[j] - o.at[j - 1] > o.at[i] - o.at[i - 1]) i = j;
  const a = o.at[i - 1], b = o.at[i], low = (s) => get(s)[1] - ground.height(get(s)[0], get(s)[2]);
  const top = 0.3 + ARCH.girder + ARCH.crown, foot = clamp(Math.min(low(a), low(b)) - 1, ARCH.min, ARCH.max);
  const u = (s) => (2 * (s - a)) / (b - a) - 1, depth = (s) => top + (foot - top) * u(s) ** 2;
  const frame = (s) => {
    const f = get(s).slice(), g = f.slice(), d = depth(s), k = (-4 * (foot - top) * u(s)) / (b - a), t = 1 / Math.hypot(1, k);
    for (let j = 0; j < 3; j++) {
      g[j] = f[j] - f[6 + j] * d;
      g[3 + j] = (f[3 + j] + f[6 + j] * k) * t;
      g[6 + j] = (f[6 + j] - f[3 + j] * k) * t;
    }
    return g;
  };
  return (o.arch = { a, b, depth, frame });
}

/** 上の向きを鉛直に直す（橋脚・柱） */
function upright(f) {
  const l = Math.hypot(f[3], f[5]) || 1;
  f[3] /= l;
  f[5] /= l;
  f[4] = f[6] = f[8] = 0;
  f[7] = 1;
  return f;
}
