// 実在の路線（上越新幹線 東京〜新潟・ガーラ湯沢）のデータと走行の確認。  node --test tests/sim/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { bridges, topOf } from "../../site/sim/js/bridge.js";
import { Ground, inTunnel, setTerrain, structureAt, structures } from "../../site/sim/js/ground.js";
import { Network, deckAt, wallAt } from "../../site/sim/js/network.js";
import { RealTerrain } from "../../site/sim/js/terrain.js";
import { Train } from "../../site/sim/js/train.js";
import { Signals } from "../../site/sim/js/signals.js";
import { relocate } from "../../site/sim/js/relocate.js";
import { newcomers, places } from "../../site/sim/js/newcomers.js";
import { along, bounds, pointAt, project, stations, through, trace } from "../../site/sim/js/map-data.js";
import { VEHICLES, callName, stockName } from "../../site/sim/js/vehicles.js";

const root = new URL("../../", import.meta.url), dir = new URL("site/sim/routes/joetsu/", root);
const json = (f) => JSON.parse(readFileSync(new URL(f, dir)));
const bin = (f) => new Uint8Array(gunzipSync(readFileSync(new URL(f, dir))));
const route = json("route.json"), land = json("land.json"), scenery = json("scenery.json"), city = json("city.json"), map = json("map.json");
const terrain = new RealTerrain(land, async (name) => bin(`land/${name}.bin.gz`));
await Promise.all(terrain.sheets.map((s) => terrain.load(s)));
setTerrain(terrain);
const open = () => Network.fromJSON(json("route.json").net);
const net = open();
const near = (a, b, eps, msg) => assert.ok(Math.abs(a - b) <= eps, `${msg || ""} ${a} != ${b} (±${eps})`);
const stop = (name, kind) => [...net.stations.values()].find((s) => s.name === name && net.edges.get(s.edge).kind === kind);
const at = (st) => net.edges.get(st.edge).path.at(st.s, {});

const load = (d, n = net) => {
  const t = new Train(n, VEHICLES[d.model], { ...d, edge: n.edges.get(d.edge) });
  assert.ok(t.fitsTrack(), d.model);
  t.setAuto(true);
  return t;
};
/** 路線の列車を全部置く */
const all = () => {
  const n = open(), S = new Signals(), trains = route.trains.map((d) => Object.assign(load(d, n), { signals: S }));
  let now = 0;
  const step = (dt) => {
    S.now = now += dt;
    for (const t of trains) t.step(dt, trains);
    S.step(trains);
  };
  return { n, S, trains, step };
};
/** 大宮〜新潟の本線（複線の相手がある線路。両端の駅の先の、車両基地などへの線は除く） */
const main = (() => {
  const s = ["大宮", "新潟"].map((n) => at(stop(n, "slab")));
  return [...net.edges.values()].filter((e) => {
    const p = e.path.at(e.length / 2, {});
    return e.kind === "slab" && e.pair && p.z < s[0].z - 700 && p.x < s[1].x - 300;
  });
})();
/** 東京〜大宮の本線（大宮の駅の手前まで） */
const south = (() => {
  const z = at(stop("大宮", "slab")).z + 700;
  return [...net.edges.values()].filter((e) => e.kind === "slab" && e.pair && e.path.at(e.length / 2, {}).z > z);
})();
/** until(列車の出来事) が真になるまで走らせ、秒数を返す */
const ride = (t, max, until) => {
  for (let k = 0; k < max * 10; k++) {
    t.step(0.1, []);
    for (const e of t.events.splice(0)) if (until(e, k / 10)) return k / 10;
  }
  assert.fail(`${max} 秒走っても着かない`);
};

test("駅の順・距離・標高が資料と合う", () => {
  // 実キロ（大宮から）と、駅のレール面の標高。越後湯沢・ガーラ湯沢・浦佐は駅の標高の資料、ほかは地形と高架の高さからの推定
  const line = trace(through(net, main.find((e) => e.pair > 0))), list = along(line, stations(net)).filter((q) => q.u !== null);
  assert.deepEqual(list.map((q) => q.name), ["東京", "上野", "大宮", "熊谷", "本庄早稲田", "高崎", "上毛高原", "越後湯沢", "浦佐", "長岡", "燕三条", "新潟"]);
  for (const [n, y] of [["越後湯沢", 367.6], ["浦佐", 130.3]]) near(list.find((q) => q.name === n).y, y, 0.1, `地図の ${n} の標高`);
  const at0 = list.find((q) => q.name === "大宮").u, want = { 東京: -31.3, 上野: -27.5, 熊谷: 36.5, 高崎: 77.3, 上毛高原: 119.1, 越後湯沢: 151.2, 浦佐: 181, 長岡: 213.9, 燕三条: 237.4, 新潟: 269.5 };
  for (const q of list) if (want[q.name]) near((q.u - at0) / 1000, want[q.name], 0.4, q.name);
  near(at(stop("越後湯沢", "slab")).y, 367.6, 0.1, "越後湯沢");
  near(at(stop("ガーラ湯沢", "slab")).y, 350.4, 0.1, "ガーラ湯沢");
  near(at(stop("浦佐", "slab")).y, 130.3, 0.1, "浦佐");
  near(Math.max(...line.y), 583.6, 2, "大清水トンネルのいちばん高い所");
  assert.ok(!line.loop && line.tun.length >= 15);
});

test("東京〜大宮: 地上の東京駅から地下の上野駅へ下り、線路が地面に埋まらない", () => {
  const spots = (n) => [...net.stations.values()].filter((s) => s.name === n);
  for (const [n, y, type] of [["東京", 10.9, "viaduct"], ["上野", -24.5, "box"]]) {
    const l = spots(n);
    assert.equal(l.length, 4, `${n} は 2 面 4 線`);
    for (const st of l) {
      const e = net.edges.get(st.edge), f = e.path.at(st.s, {});
      assert.equal(structureAt(e, st.s).type, type, n);
      near(f.y, y, 0.1, `${n} のレール面`);
      assert.equal(Boolean(st.turn), n === "東京", `${n} の終点の向き`);
      if (n === "上野") assert.ok(terrain.height(f.x, f.z) > f.y + 25, "上野駅は地下");
    }
  }
  const g = new Ground(), len = {}, f = {}, h = (o) => g.height(f.x - Math.sin(f.th) * o, f.z + Math.cos(f.th) * o);
  g.rebuild(net);
  let far = 0;
  for (const e of south) {
    for (const q of structures(e)) len[q.type] = (len[q.type] || 0) + q.s1 - q.s0;
    for (let s = 5; s < e.length; s += 10) {
      e.path.at(s, f);
      const { type } = structureAt(e, s), under = terrain.height(f.x, f.z);
      assert.ok(Math.abs(f.k) < 1 / 410 && Math.abs(f.g) < 0.0261, `${e.id} ${s} R${1 / f.k} ${f.g}`);
      assert.ok(e.limits.find((l) => s <= l.s1).v <= 130, `${e.id} ${s} の制限速度`);
      if (inTunnel(type)) far += under < f.y + 4;
      else for (const o of [-2, 0, 2]) assert.ok(h(o) < f.y - 0.3, `線路が埋まる ${e.id} ${s} ${h(o) - f.y}`);
      // 擁壁のある区間では、壁の外の地面は元の高さのまま
      if (type === "wall") near(h(-14 * e.pair), terrain.height(f.x + Math.sin(f.th) * 14 * e.pair, f.z - Math.cos(f.th) * 14 * e.pair), 0.6, `壁の外 ${e.id} ${s}`);
    }
  }
  assert.ok(far <= 4, `トンネルが地面から出る ${far}`);
  // 複線の両方を数えるので、実際の長さの 2 倍
  near(len.box / 2, 834, 20, "上野駅の箱");
  near(len.wall / 2, 730, 20, "出入口の掘割・盛土");
});

test("東京〜大宮: 建物が線路にかからない", () => {
  const G = 64, grid = new Map(), f = {};
  for (const e of south) for (let s = 2; s < e.length; s += 5) {
    if (inTunnel(structureAt(e, s).type)) continue;
    e.path.at(s, f);
    const k = `${Math.floor(f.x / G)},${Math.floor(f.z / G)}`;
    if (!grid.has(k)) grid.set(k, []);
    grid.get(k).push([f.x, f.z]);
  }
  let n = 0;
  for (const [i, j, count] of city.tiles) {
    if (j * city.size < at(stop("大宮", "slab")).z) continue;
    const b = bin(`city/${i}_${j}.bin.gz`), v = new DataView(b.buffer, b.byteOffset), u = (k, q) => v.getUint16((k * count + q) * 2, true);
    assert.equal(b.length, count * 16, `${i}_${j}`);
    for (let q = 0; q < count; q++) {
      if (b[12 * count + q] >> 4 === 5) continue; // ホームなどの屋根は除く
      const x = i * city.size + u(0, q) / 32, z = j * city.size + u(1, q) / 32, l = u(2, q) / 40, w = u(3, q) / 40, t = (u(4, q) / 65535) * Math.PI, R = Math.hypot(l, w), c = Math.cos(t), d = Math.sin(t);
      n++;
      for (let a = Math.floor((x - R) / G); a <= Math.floor((x + R) / G); a++) for (let g = Math.floor((z - R) / G); g <= Math.floor((z + R) / G); g++) for (const [X, Z] of grid.get(`${a},${g}`) || []) {
        assert.ok(Math.abs((X - x) * c + (Z - z) * d) > l || Math.abs((Z - z) * c - (X - x) * d) > w, `線路の上の建物 ${x.toFixed(0)} ${z.toFixed(0)}`);
      }
    }
  }
  assert.ok(n > 60000, `${n}`);
});

test("東京を出た列車は、上野・大宮に止まる", () => {
  const t = load(route.trains[0]), go = (n, max) => ride(t, max, (e) => e.type === "arrive" && e.station.name !== "東京" && (assert.equal(e.station.name, n), near(e.error, 0, 0.5), true));
  assert.equal(net.stationsOn(net.edges.get(route.trains[0].edge))[0].name, "東京");
  const a = go("上野", 600);
  near(t.odo / 1000, 3.8, 0.1, "東京〜上野 km");
  const b = go("大宮", 1800);
  near(t.odo / 1000, 31.3, 0.2, "東京〜大宮 km");
  assert.ok(a > 180 && a < 400 && b > 900 && b < 1500, `所要 ${a} ${b} 秒`);
});

test("本線の急な曲線はごくわずかで、速く走る区間の曲線はゆるい。勾配は 20‰ 以下", () => {
  // 大宮のすぐ北と中山トンネルの迂回部、新潟の手前には、実物でも急な曲線がある
  let n = 0, tight = 0, all = 0;
  for (const e of main) {
    n++;
    for (let s = 0; s <= e.length; s += 20) {
      const f = e.path.at(s, {});
      all++;
      tight += Math.abs(f.k) > 1 / 3900;
      assert.ok(Math.abs(f.k) < 1 / 590, `${e.id} ${s} R${1 / f.k}`);
      assert.ok(Math.abs(f.g) < 0.0201, `${e.id} ${s} ${f.g}`);
    }
    for (const l of e.limits) if (l.v >= 240) for (let s = l.s0 + 1; s < l.s1; s += 50) assert.ok(Math.abs(e.path.at(s, {}).k) < 1 / 2400, `${e.id} ${s} ${l.v} km/h の曲線`);
  }
  assert.ok(n > 20 && tight / all < 0.05, `急な曲線 ${tight}/${all}`);
});

test("上下線の間隔は 4.3 m、高さは同じ（複線トンネルの左右がすき間なく合う）", () => {
  const pts = [];
  for (const e of main) if (e.pair < 0) for (let s = 0; s <= e.length; s += 5) pts.push({ ...e.path.at(s, {}) });
  const cell = (x, z) => `${Math.floor(x / 20)},${Math.floor(z / 20)}`, map = new Map();
  for (const p of pts) (map.get(cell(p.x, p.z)) || map.set(cell(p.x, p.z), []).get(cell(p.x, p.z))).push(p);
  let n = 0;
  for (const e of main) {
    if (e.pair < 0) continue;
    for (let s = 5; s < e.length; s += 400) {
      const f = e.path.at(s, {}), c = Math.cos(f.th), d = Math.sin(f.th);
      let best = null;
      for (const i of [-20, 0, 20]) for (const j of [-20, 0, 20]) for (const p of map.get(cell(f.x + i, f.z + j)) || []) {
        const al = c * (p.x - f.x) + d * (p.z - f.z);
        if (Math.abs(al) <= 2.51) best = { o: -d * (p.x - f.x) + c * (p.z - f.z), y: p.y - f.y - f.g * al };
      }
      if (!best) continue;
      n++;
      near(best.o, 4.3, 0.02, `${e.id} ${s} 間隔`);
      near(best.y, 0, 0.03, `${e.id} ${s} 高さ`);
    }
  }
  assert.ok(n > 300, `${n}`);
});

test("線路は途中で途切れず、つなぎ目に段差や折れがない", () => {
  let off = 0;
  for (const e of net.edges.values()) {
    const b = net.nodes.get(e.b), p = e.path.at(e.length, {});
    const turn = Math.abs(Math.sin((p.th - (b.th + (e.bSide > 0 ? Math.PI : 0))) / 2)) * 2;
    if (Math.hypot(p.x - b.x, p.z - b.z) > 0.05 || Math.abs(p.y - b.y) > 0.01 || turn > 0.002) off++;
  }
  assert.ok(off <= 1, `ずれ ${off} か所`); // トンネルの中の折り返し線の 1 か所だけは、ごく小さなずれを許す
});

test("構造物と地形が食い違わない: トンネルは地中、高架は地上、駅前広場は地図の高さ", () => {
  let deck = 0, deckLow = 0, tun = 0, tunOut = 0;
  for (const e of main) {
    for (let s = 5; s < e.length; s += 60) {
      const f = e.path.at(s, {}), g = terrain.height(f.x, f.z), { type } = structureAt(e, s);
      if (type === "deck" || type === "viaduct") deck++, (deckLow += g > f.y - 1);
      else if (inTunnel(type)) tun++, (tunOut += g < f.y + 4);
    }
  }
  assert.ok(deck > 2000 && deckLow / deck < 0.02, `高架が地面に埋まる ${deckLow}/${deck}`);
  assert.ok(tun > 2000 && tunOut / tun < 0.03, `トンネルが地面から出る ${tunOut}/${tun}`);
  const f = at(stop("越後湯沢", "slab"));
  // 駅の西 45 m（広場）と東 100 m（東口）の地盤
  const h = (o) => terrain.height(f.x - Math.sin(f.th) * o, f.z + Math.cos(f.th) * o);
  const w = [h(-50), h(50)].sort((a, b) => a - b);
  assert.ok(w[1] > 358 && w[1] < 363 && w[0] < 357, `西 / 東 ${w}`);
});

/** GLB の部品の名前と、いちばん上の節点の値（部品の寸法） */
const parts = (f) => {
  const b = readFileSync(new URL(f, root)), g = JSON.parse(b.subarray(20, 20 + b.readUInt32LE(12)));
  return { names: new Set(g.nodes.map((n) => n.name.replace(/_LOD1/, "").replace(/([._]\d+)+$/, ""))), extras: g.nodes.find((n) => n.extras?.module)?.extras };
};

/** 複線の新幹線の線路。両端の駅の先も含む */
const doubles = [...net.edges.values()].filter((e) => e.kind === "slab" && e.pair);

test("高架橋の種類: 橋は高架の区間にあり、橋脚が順に並ぶ。長い橋は上下線とも同じ形", () => {
  const forms = {}, named = new Map();
  for (const e of net.edges.values()) for (const [s0, s1, at, form, name] of e.spans || []) {
    assert.ok(["beam", "box", "var", "arch"].includes(form), form);
    assert.ok(s0 > -0.1 && s1 < e.length + 0.1 && s1 - s0 > 20, `${e.id} ${s0}`);
    assert.ok(at.every((v, i) => v >= s0 - 0.1 && v <= s1 + 0.1 && (!i || v > at[i - 1] + 5)), `${e.id} 橋脚 ${at}`);
    assert.ok(structures(e).some((q) => q.type === "viaduct" && q.s0 < s1 && q.s1 > s0), `${e.id} ${s0} は高架でない`);
    forms[form] = (forms[form] || 0) + 1;
    if (name && e.pair) named.set(name, [...(named.get(name) || []), form]);
  }
  assert.ok(forms.beam > 20 && forms.box > 30 && forms.var > 10 && forms.arch === 2, JSON.stringify(forms));
  assert.ok(named.size > 30);
  for (const [name, l] of named) assert.equal(new Set(l).size, 1, name);
  // 赤谷川橋梁: 橋長 298 m、中央径間 126 m。谷は深く、アーチが入る
  const e = doubles.find((q) => q.spans?.some((o) => o[3] === "arch")), q = e.spans.find((o) => o[3] === "arch"), p = e.path.at((q[0] + q[1]) / 2, {});
  near(q[1] - q[0], 298, 1);
  near(Math.max(...q[2].slice(1).map((v, i) => v - q[2][i])), 126, 0.5);
  assert.ok(p.y - terrain.height(p.x, p.z) > 35);
  assert.equal(bridges(e).piers.filter((o) => o.s > q[0] - 1 && o.s < q[1] + 1).length, 6);
});

test("防音壁: 高架の外側はすべて種類が決まっていて、測定地点の種類と県内の延長が資料と合う", () => {
  const X = parts("models/wayside/game/wayside_viaduct.glb").extras, len = {};
  const north = at(stop("越後湯沢", "slab")).z;
  let gap = 0, raise = 0, absorb = 0, total = 0;
  for (const e of doubles) for (const q of structures(e)) for (let s = q.s0 + 5; s < q.s1; s += 10) {
    if (q.type !== "viaduct" || deckAt(e, s)[e.pair > 0 ? 0 : 1] >= 0) continue;
    const k = wallAt(e, s, -e.pair), p = e.path.at(s, {});
    assert.match(k, /^[lwh]a?[ck]?$/);
    if (!e.walls?.some(([a, b]) => s >= a && s < b)) gap += 10;
    len[k[0]] = (len[k[0]] || 0) + 10;
    total += 10;
    if (p.z < north) (raise += /[ck]/.test(k) ? 10 : 0), (absorb += k.includes("a") ? 10 : 0);
  }
  assert.ok(gap < total * 0.01, `種類のない所 ${gap} m`);
  for (const k of ["l", "w", "h"]) assert.ok(len[k] > total * 0.1, `${k} ${len[k]}`);
  near(raise, 9727, 1000, "嵩上げ");
  near(absorb, 13921, 1400, "吸音板");
  assert.deepEqual(["l", "h", "wa", "hak"].map((k) => topOf(k, X)), [1.65, 2.6, 2.6, 3.7]); // 埼玉県の測定結果の壁の高さ
  // 測定地点（大宮からの距離 km）の下り側の壁
  const line = trace(through(net, doubles.find((e) => e.pair > 0))), u0 = along(line, stations(net)).find((q) => q.name === "大宮").u;
  for (const [km, k] of [[17.5, "h"], [32.0, "hk"], [37.7, "h"], [43.1, "h"], [58.6, "h"]]) {
    const p = pointAt(line, u0 + km * 1000), n = net.nearestEdge(p.x, p.z, 12, (e) => e.kind === "slab" && e.pair > 0);
    assert.equal(wallAt(n.edge, n.s, -1), k, `${km} km`);
  }
  // 消雪の散水設備は、上毛高原から北の高架橋だけ
  const jomo = at(stop("上毛高原", "slab")).z;
  for (const e of doubles) if (e.length > 3000 && structures(e).some((q) => q.type === "viaduct")) assert.equal(Boolean(e.snow), e.path.at(e.length / 2, {}).z < jomo, `${e.id} の消雪設備`);
});

test("高架橋の組み立てに使う部品が、詳細版と軽量版の両方にある", () => {
  const src = readFileSync(new URL("site/sim/js/viaduct.js", root), "utf8"), want = new Set(["ColumnJacket", "Column", "GerberA", "GerberB"]);
  for (const m of src.matchAll(/\bP\.([A-Z]\w+)|(?:put|stack)\("(\w+)"/g)) want.add(m[1] || m[2]);
  for (const k of ["Box", "Rib", "Wall", "Head", "Tee"]) for (const s of ["Outer", "Inner"]) want.add(k + s);
  for (const k of "lwhack") want.add(`Fence_${k}`);
  for (const lod of ["", "_lod1"]) {
    const { names, extras } = parts(`models/wayside/game/wayside_viaduct${lod}.glb`);
    for (const k of want) assert.ok(names.has(k), k + lod);
    for (const m of src.matchAll(/\bX\.(\w+)/g)) assert.ok(Number.isFinite(extras[m[1]]), `寸法 ${m[1]}${lod}`);
  }
});

test("置いてある部品の GLB がすべてあり、軽量版もある", () => {
  assert.ok(scenery.length > 80);
  for (const q of scenery) {
    for (const lod of ["", "_lod1"]) assert.ok(existsSync(new URL(`models/${q.model}/game/${q.model}_${q.key}${lod}.glb`, root)), q.key + lod);
    assert.ok(q.near < q.far && q.r > 0 && [q.x, q.y, q.z].every(Number.isFinite), q.key);
  }
  for (const k of ["yuzawa", "yuzawa_east", "gala", "urasa", "omiya", "kumagaya", "honjo", "takasaki", "jomo", "nagaoka", "tsubame", "niigata", "tokyo", "tokyo_west", "tokyo_maru", "tokyo_east", "cut_s", "ueno", "cut_n"]) assert.ok(scenery.some((q) => q.key === k), k);
  assert.deepEqual(scenery.filter((q) => q.inside).map((q) => q.key), ["ueno"]); // 地下の駅だけ、日光を当てない
});

test("地形・写真・建物・地図のファイルが、一覧のとおりにそろっている", () => {
  for (const L of land.photo) for (const [i, j] of L.tiles) assert.ok(existsSync(new URL(`photo/${L.size}/${i}_${j}.webp`, dir)), `${L.size}/${i}_${j}`);
  for (const [i, j] of city.tiles) assert.ok(existsSync(new URL(`city/${i}_${j}.bin.gz`, dir)), `city ${i}_${j}`);
  for (const q of map.images) assert.ok(existsSync(new URL(q.file, dir)), q.file);
  // 線路に沿って、細かい地形・写真・地図の図がとぎれない
  const has = new Set(land.near.tiles.map((t) => t.join())), photo = new Set(land.photo[0].tiles.map((t) => t.join())), n = land.near.size, im = map.images[1];
  for (const e of [...south, ...main]) for (let s = 0; s < e.length; s += 200) {
    const f = e.path.at(s, {}), { type } = structureAt(e, s);
    assert.ok(f.x > im.x && f.z > im.z && f.x < im.x + 2133 * im.mpp && f.z < im.z + 4500 * im.mpp, `地図の外 ${e.id} ${s}`);
    if (inTunnel(type)) continue;
    assert.ok(has.has([Math.floor(f.x / n), Math.floor(f.z / n)].join()), `細かい地形がない ${e.id} ${s}`);
    assert.ok(photo.has([Math.floor(f.x / 1024), Math.floor(f.z / 1024)].join()), `写真がない ${e.id} ${s}`);
  }
  const b = bounds(net);
  for (const q of map.places) if (q.t === "station") assert.ok(q.x > b.x0 - 9500 && q.x < b.x1 + 9500 && q.z > b.z0 - 9500 && q.z < b.z1 + 9500, q.n);
});

test("地形は、まわりの分だけを読み、離れたら捨てる", async () => {
  const t = new RealTerrain(land, async (name) => bin(`land/${name}.bin.gz`));
  const p = { x: 0, z: 0, far: 9000, near: 3000 };
  let k = 0;
  while (t.want([p]) > 0 && k++ < 100) await Promise.all(t.sheets.filter((s) => s.state === 1).map((s) => s.job));
  assert.ok(t.ready(0, 0) && t.sheets.filter((s) => s.state === 2).length < t.sheets.length / 4);
  near(t.height(30, -40), terrain.height(30, -40), 1e-9, "読んだ所の高さ");
  t.want([{ ...p, z: 90000 }]);
  assert.ok(!t.ready(0, 0) && t.levels.every((L) => L.map.size === 0 || L.size > 0));
});

test("とき: 越後湯沢から浦佐まで 29.7 km を走り、停止位置に止まる", () => {
  const t = load(route.trains[4]);
  const sec = ride(t, 1200, (e) => e.type === "arrive" && e.station.name === "浦佐" && (near(e.error, 0, 0.5), true));
  near(t.odo / 1000, 29.7, 0.2, "距離 km");
  assert.ok(sec > 480 && sec < 780, `所要 ${sec} 秒`);
});

test("ガーラ湯沢の列車は、支線の急な下り坂を上って越後湯沢に着く", () => {
  const t = load(route.trains[12]);
  ride(t, 600, (e) => e.type === "arrive" && e.station.name === "越後湯沢");
  near(t.odo / 1000, 1.85, 0.12, "距離 km");
});

test("普通列車は終端で折り返して戻ってくる", () => {
  const n = open(), t = load(route.trains[13], n);
  assert.ok(t.shuttle && t.toJSON().shuttle);
  const seen = [];
  ride(t, 3000, (e) => e.type === "arrive" && (seen.push(e.station.name), seen.filter((q) => q === "浦佐").length === 2));
  assert.deepEqual([...new Set(seen)], ["越後湯沢", "石打", "塩沢", "六日町", "浦佐"]);
});

test("全部の列車が 1 時間、重ならずに走り、停車駅にだけ止まる", () => {
  const { trains, step } = all(), hit = (a, b) => a.some(([e, p, q]) => b.some(([f, r, s]) => e === f && p < s && q > r));
  const calls = new Map(trains.map((t) => [t, []]));
  for (let k = 0; k < 3600 / 0.2; k++) {
    step(0.2);
    for (const t of trains) for (const e of t.events.splice(0)) {
      assert.notEqual(e.type, "bump");
      if (e.type === "arrive") calls.get(t).push(e.station.name);
    }
    if (k % 50 === 0) trains.forEach((t, i) => trains.slice(i + 1).forEach((o) => assert.ok(!hit(t.spans(), o.spans()), `重なり ${t.service} ${o.service} ${k / 5} 秒`)));
  }
  for (const [t, l] of calls) {
    assert.ok(l.length >= 2, `${t.service} ${l}`);
    for (const n of l) assert.ok(t.stopsAt(n), `${t.service} が ${n} に停車`);
  }
});

test("表示のために先を見るだけでは、進路を開かない", () => {
  const { S, trains } = all();
  trains[0].scan(120000);
  assert.equal(S.open.size, 0);
});

test("列車を駅へ移す: 向きと停止位置が合い、そこから発車できる", () => {
  const { n, S, trains, step } = all(), t = trains[0], f = {};
  for (const name of ["新潟", "上毛高原", "熊谷", "ガーラ湯沢", "長岡", "大宮", "上野", "東京"]) {
    const r = relocate(n, trains, S, t, name);
    assert.equal(typeof r, "object", `${name}: ${r}`);
    const l = t.route.locate(t.u), st = n.stationsOn(l.edge).find((q) => q.name === name);
    assert.ok(st && Math.abs(st.s - l.s) < 0.01 && t.v === 0 && t.doors, name);
    assert.ok(n.flows(l.edge, l.dir * t.heading), `${name} の向き`);
    if (st.turn) assert.equal(l.dir * t.heading, -st.turn, `${name}（終点）では、出発する向き`);
    const o = t.odo;
    for (let k = 0; k < 5 * 900 && Math.abs(t.odo - o) < 300; k++) step(0.2); // 上野の上り列車は、東京のホームがあくのを信号で待つことがある
    assert.ok(Math.abs(t.odo - o) > 200, `${name} から発車しない`);
    t.route.frame(t.lead(), f);
    assert.ok(Number.isFinite(f.x));
  }
  assert.match(relocate(n, trains, S, t, "塩沢"), /線路がありません/);
  assert.match(relocate(n, trains, S, trains[13], "高崎"), /線路がありません/);
});

test("地図の通しの経路に、すべての新幹線の列車と、地面の縦断が乗る", () => {
  const line = trace(through(net, main[0])), g = map.ground;
  for (const d of route.trains.filter((q) => VEHICLES[q.model].gauge === "standard" && q.auto)) {
    const p = net.edges.get(d.edge).path.at(d.s, {});
    assert.ok(project(line, p.x, p.z).d < 60, d.service);
  }
  // 駅の副本線は本線の経路、本線の下をくぐるガーラ湯沢支線は支線の経路になる
  const ends = (e) => along(trace(through(net, e)), stations(net)).filter((q) => q.u !== null).map((q) => q.name);
  for (const name of ["東京", "上野", "大宮", "高崎", "新潟"]) for (const st of net.stations.values()) if (st.name === name) assert.ok(ends(net.edges.get(st.edge)).includes("長岡"), `${name} ${st.id}`);
  const gala = load(route.trains[12]);
  for (let u = 0; u < 1500; u += 100) {
    gala.route.reach(u);
    const e = gala.route.locate(u).edge;
    assert.ok(ends(e).includes("ガーラ湯沢"), `支線 ${e.id}`);
  }
  let over = 0, under = 0;
  for (let i = 0; i < g.p.length; i += 30) {
    const q = project(line, g.p[i], g.p[i + 1]);
    assert.ok(q.d < 6, `${i} ${q.d}`);
    if (line.tun.some(([a, b]) => q.u > a + 200 && q.u < b - 200)) g.p[i + 2] / 10 > line.y[q.i] + 3 ? over++ : under++;
  }
  assert.ok(over > 80 && under < 3, `トンネルの上の地面 ${over} / ${under}`);
});

test("列車の呼び名: E1 系・E4 系だけに Max が付き、使用車両と両数が分かる", () => {
  for (const d of route.trains) {
    const t = load(d), max = ["e1", "e4"].includes(d.model);
    assert.equal(callName(t), `${max ? "Max" : ""}${d.service}`);
    assert.equal(stockName(t), `${VEHICLES[d.model].name} ${d.units} 両`);
  }
  assert.equal(callName({ def: VEHICLES.e4, service: "Maxたにがわ" }), "Maxたにがわ"); // 前に保存した路線の名前
  assert.equal(callName({ def: VEHICLES.e4, service: "" }), VEHICLES.e4.name);
});

test("保存した路線を開く: あとから加わった形式だけを 1 度足し、撤去した列車は戻さない", () => {
  const start = route.trains, added = ["e5", "e6", "e1", "e129", "s200"], old = start.filter((d) => !added.includes(d.model)), ids = (l) => l.map((d) => d.model);
  assert.deepEqual(ids(newcomers(start, old)), added);
  assert.deepEqual(newcomers(start, start), []);
  assert.deepEqual(ids(newcomers(start, old, ["e4", "e2", "ec115", "e5", "e6"])), ["e1", "e129", "s200"]); // E5 系・E6 系を撤去したあとに、E1 系・E129 系・200 系が加わった
  assert.deepEqual(newcomers(start, old, ["e4", "e2", "ec115", ...added]), []); // 全部撤去したあと
  assert.deepEqual(ids(newcomers(start, [])), added); // 前からある形式を全部撤去していた
});

test("保存した路線に足した列車（あとから加わった形式）は、ほかの列車と重ならず、30 分のうちにどの列車も駅に着く", () => {
  const hit = (a, b) => a.some(([e, p, q]) => b.some(([f, r, s]) => e === f && p < s + 2 && q > r - 2));
  for (const after of [0, 420, 1500]) { // 保存するまでに走った秒数
    const n0 = open(), S0 = new Signals(), before = route.trains.slice(0, 14).map((d) => Object.assign(load(d, n0), { signals: S0 }));
    for (let k = 0; k < after / 0.2; k++) {
      S0.now += 0.2;
      for (const t of before) t.step(0.2, before);
      S0.step(before);
    }
    const saved = JSON.parse(JSON.stringify({ net: n0.toJSON(), trains: before.map((t) => t.toJSON()) }));
    const n = Network.fromJSON(saved.net), S = new Signals(), trains = saved.trains.map((d) => Object.assign(load(d, n), { signals: S, cab: d.cab }));
    for (const d of newcomers(route.trains, saved.trains)) {
      let t = null;
      for (const p of places(n, VEHICLES[d.model], d)) {
        t = load(p, n);
        if (!trains.some((o) => hit(t.spans(), o.spans()))) break;
        t = null;
      }
      assert.ok(t, `${d.model} を置けない`);
      trains.push(Object.assign(t, { signals: S }));
    }
    const calls = new Map(trains.map((t) => [t, 0]));
    for (let k = 0; k < 1800 / 0.2; k++) {
      S.now += 0.2;
      for (const t of trains) t.step(0.2, trains);
      S.step(trains);
      for (const t of trains) for (const e of t.events.splice(0)) if (e.type === "arrive") calls.set(t, calls.get(t) + 1);
      if (k % 50 === 0) trains.forEach((t, i) => trains.slice(i + 1).forEach((o) => assert.ok(!hit(t.spans(), o.spans()), `重なり ${t.model} ${o.model} ${k / 5} 秒`)));
    }
    for (const [t, c] of calls) assert.ok(c >= 1, `${after} 秒後の保存: ${t.model} ${t.service} がどの駅にも着かない`);
  }
});
