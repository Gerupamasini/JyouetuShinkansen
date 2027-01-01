// 実在の路線（北陸新幹線 高崎〜敦賀）のデータと走行の確認。  node --test tests/sim/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { bridges } from "../../site/sim/js/bridge.js";
import { inTunnel, setTerrain, structureAt, structures } from "../../site/sim/js/ground.js";
import { Network, deckAt, wallAt } from "../../site/sim/js/network.js";
import { RealTerrain } from "../../site/sim/js/terrain.js";
import { Train } from "../../site/sim/js/train.js";
import { Signals } from "../../site/sim/js/signals.js";
import { relocate } from "../../site/sim/js/relocate.js";
import { along, bounds, project, stations, through, trace } from "../../site/sim/js/map-data.js";
import { VEHICLES } from "../../site/sim/js/vehicles.js";

const root = new URL("../../", import.meta.url), dir = new URL("site/sim/routes/hokuriku/", root);
const json = (f) => JSON.parse(readFileSync(new URL(f, dir)));
const bin = (f) => new Uint8Array(gunzipSync(readFileSync(new URL(f, dir))));
const route = json("route.json"), land = json("land.json"), scenery = json("scenery.json"), city = json("city.json"), map = json("map.json");
const terrain = new RealTerrain(land, async (name) => bin(`land/${name}.bin.gz`));
await Promise.all(terrain.sheets.map((s) => terrain.load(s)));
setTerrain(terrain);
VEHICLES.e2.maxSpeed = Number(/hokuriku:[\s\S]*?maxSpeed: \{ e2: (\d+) \}/.exec(readFileSync(new URL("site/sim/js/routes.js", root), "utf8"))[1]);
const open = () => Network.fromJSON(json("route.json").net);
const net = open();
const near = (a, b, eps, msg) => assert.ok(Math.abs(a - b) <= eps, `${msg || ""} ${a} != ${b} (±${eps})`);
const at = (st) => net.edges.get(st.edge).path.at(st.s, {});
/** 駅の順と、高崎からの実キロ (km) */
const KM = {
  高崎: 0, 安中榛名: 18.5, 軽井沢: 41.8, 佐久平: 59.4, 上田: 84.2, 長野: 117.4, 飯山: 147.3, 上越妙高: 176.9, 糸魚川: 213.9, 黒部宇奈月温泉: 253.1, 富山: 286.9, 新高岡: 305.8,
  金沢: 345.4, 小松: 372.6, 加賀温泉: 387.1, 芦原温泉: 403.4, 福井: 421.4, 越前たけふ: 440.4, 敦賀: 470.6,
};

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
/** 高崎〜敦賀の本線（複線の相手がある線路） */
const main = [...net.edges.values()].filter((e) => e.kind === "slab" && e.pair);
const long = (pair) => main.filter((e) => Math.sign(e.pair) === pair).sort((a, b) => b.length - a.length)[0];

test("駅の順と距離が、時刻表の実キロと合う", () => {
  const line = trace(through(net, long(1))), list = along(line, stations(net)).filter((q) => q.u !== null);
  assert.deepEqual(list.map((q) => q.name), Object.keys(KM));
  const u0 = list[0].u;
  for (const q of list) near((q.u - u0) / 1000, KM[q.name], 0.25, q.name);
  for (const st of net.stations.values()) assert.equal(along(trace(through(net, net.edges.get(st.edge))), stations(net)).filter((q) => q.u !== null).length, 19, `${st.name} ${st.edge} の地図の経路`);
  assert.ok(!line.loop && line.tun.length >= 35, `トンネル ${line.tun.length}`);
  // 軽井沢は標高約 940 m。高崎は 100 m ほど、日本海側の糸魚川は 20 m ほど
  const y = Object.fromEntries(list.map((q) => [q.name, q.y]));
  near(y["軽井沢"], 940, 12, "軽井沢の標高");
  assert.ok(y["高崎"] < 120 && y["糸魚川"] < 35 && y["糸魚川"] > 10, `高崎 ${y["高崎"]} 糸魚川 ${y["糸魚川"]}`);
});

test("速く走る区間の曲線はゆるく、勾配は 30‰ 以下。碓氷峠は 30‰ で登る", () => {
  let steep = 0;
  for (const e of main) {
    for (let s = 0; s <= e.length; s += 20) {
      const f = e.path.at(s, {});
      assert.ok(Math.abs(f.k) < 1 / 400, `${e.id} ${s} R${1 / f.k}`); // 高崎の分岐と福井の手前には、実物でも急な曲線がある
      assert.ok(Math.abs(f.g) < 0.0302, `${e.id} ${s} ${f.g}`);
      steep += Math.abs(f.g) > 0.0295 ? 20 : 0;
    }
    for (const l of e.limits) if (l.v >= 260) for (let s = l.s0 + 1; s < l.s1; s += 50) assert.ok(Math.abs(e.path.at(s, {}).k) < 1 / 2400, `${e.id} ${s} ${l.v} km/h の曲線`);
  }
  assert.ok(steep > 20000 && steep < 90000, `30‰ の延長（上下線の計） ${steep}`);
});

test("上下線の間隔は 4.3 m、高さは同じ（複線トンネルの左右がすき間なく合う）", () => {
  const cell = (x, z) => `${Math.floor(x / 20)},${Math.floor(z / 20)}`, grid = new Map();
  for (const e of main) if (e.pair < 0) for (let s = 0; s <= e.length; s += 5) {
    const p = { ...e.path.at(s, {}) }, k = cell(p.x, p.z);
    (grid.get(k) || grid.set(k, []).get(k)).push(p);
  }
  let n = 0;
  const fukui = { ...at([...net.stations.values()].find((s) => s.name === "福井")) };
  for (const e of main) {
    if (e.pair < 0) continue;
    for (let s = 5; s < e.length; s += 200) {
      const f = e.path.at(s, {}), c = Math.cos(f.th), d = Math.sin(f.th);
      let best = null;
      for (const i of [-20, 0, 20]) for (const j of [-20, 0, 20]) for (const p of grid.get(cell(f.x + i, f.z + j)) || []) {
        const al = c * (p.x - f.x) + d * (p.z - f.z);
        if (Math.abs(al) <= 2.51) best = { o: -d * (p.x - f.x) + c * (p.z - f.z), y: p.y - f.y - f.g * al };
      }
      if (!best || Math.hypot(f.x - fukui.x, f.z - fukui.z) < 2500) continue; // 福井は島式ホーム 1 面で、上下線が離れる
      n++;
      near(best.o, 4.3, 0.03, `${e.id} ${s} 間隔`);
      near(best.y, 0, 0.03, `${e.id} ${s} 高さ`);
    }
  }
  assert.ok(n > 1500, `${n}`);
});

test("線路は途中で途切れず、つなぎ目に段差や折れがない", () => {
  for (const e of net.edges.values()) {
    const b = net.nodes.get(e.b), p = e.path.at(e.length, {});
    const turn = Math.abs(Math.sin((p.th - (b.th + (e.bSide > 0 ? Math.PI : 0))) / 2)) * 2;
    assert.ok(Math.hypot(p.x - b.x, p.z - b.z) < 0.05 && Math.abs(p.y - b.y) < 0.01 && turn < 0.002, `${e.id} ${Math.hypot(p.x - b.x, p.z - b.z)} ${p.y - b.y} ${turn}`);
  }
});

test("構造物と地形が食い違わない: トンネルは地中、高架は地上", () => {
  let deck = 0, low = 0, tun = 0, out = 0;
  for (const e of main) for (let s = 5; s < e.length; s += 60) {
    const f = e.path.at(s, {}), g = terrain.height(f.x, f.z), { type } = structureAt(e, s);
    if (type === "deck" || type === "viaduct") deck++, (low += g > f.y - 1);
    else if (inTunnel(type)) tun++, (out += g < f.y + 4);
  }
  assert.ok(deck > 5000 && low / deck < 0.02, `高架が地面に埋まる ${low}/${deck}`);
  assert.ok(tun > 5000 && out / tun < 0.03, `トンネルが地面から出る ${out}/${tun}`);
});

test("橋: 高架の区間にあり、橋脚が順に並ぶ。斜張橋とトラスは資料の形式のとおり", () => {
  const forms = {}, named = new Map();
  for (const e of net.edges.values()) for (const [s0, s1, list, form, name, tower] of e.spans || []) {
    assert.ok(["beam", "box", "var", "stay", "truss"].includes(form), form);
    assert.ok(s0 > -0.1 && s1 < e.length + 0.1 && s1 - s0 > 20, `${e.id} ${s0}`);
    assert.ok(list.every((v, i) => v >= s0 - 0.1 && v <= s1 + 0.1 && (!i || v > list[i - 1] + 5)), `${e.id} 橋脚 ${list}`);
    assert.ok(structures(e).some((q) => q.type === "viaduct" && q.s0 < s1 && q.s1 > s0), `${e.id} ${s0} は高架でない`);
    assert.equal(form === "stay", tower > 0, `${name} の塔`);
    forms[form] = (forms[form] || 0) + 1;
    if (name && e.pair) named.set(name, [...(named.get(name) || []), { e, s0, s1, list, form }]);
  }
  assert.ok(forms.beam > 20 && forms.box > 30 && forms.var > 20, JSON.stringify(forms));
  for (const [name, l] of named) assert.equal(new Set(l.map((q) => q.form)).size, 1, name);
  const max = (q) => Math.max(...q.list.slice(1).map((v, i) => v - q.list[i]));
  for (const [name, form, len, span] of [["第2千曲川", "stay", 265, 133.9], ["神通川", "stay", 478, 128], ["細坪架道橋", "stay", 339, 155], ["第3千曲川", "truss", 552, 103], ["犀川", "truss", 518, 88]]) {
    const l = named.get(name);
    assert.ok(l && l.length === 2, `${name} が上下線にない`);
    for (const q of l) {
      assert.equal(q.form, form, name);
      near(q.s1 - q.s0, len, 1.5, `${name} の長さ`);
      near(max(q), span, 1, `${name} の支間`);
    }
  }
  const { e, s0, s1 } = named.get("細坪架道橋")[0];
  assert.equal(bridges(e).piers.filter((p) => p.wide && p.s > s0 && p.s < s1).length, 2, "塔の橋脚");
});

test("防音壁と消雪: 高架の外側はすべて種類が決まっている。散水設備は長野〜糸魚川だけ", () => {
  let gap = 0, total = 0, snow = 0;
  const line = trace(through(net, long(1))), list = along(line, stations(net)), u = (n) => list.find((q) => q.name === n).u;
  for (const e of main) for (const q of structures(e)) for (let s = q.s0 + 5; s < q.s1; s += 20) {
    if (q.type !== "viaduct" || deckAt(e, s)[e.pair > 0 ? 0 : 1] >= 0) continue;
    assert.match(wallAt(e, s, -e.pair), /^[lwh]a?[ck]?$/);
    gap += e.walls?.some(([a, b]) => s >= a && s < b) ? 0 : 20;
    total += 20;
    if (!e.snow) continue;
    const p = e.path.at(s, {}), v = project(line, p.x, p.z).u;
    assert.ok(v > u("長野") - 2000 && v < u("糸魚川") + 2000, `${e.id} ${s} の散水設備`);
    snow += 20;
  }
  assert.ok(gap < total * 0.01, `種類のない所 ${gap} m`);
  assert.ok(snow > 20000, `散水設備 ${snow} m`);
});

test("置いてある駅の GLB がすべてあり、軽量版もある。駅の位置にある", () => {
  assert.equal(scenery.length, 19);
  for (const q of scenery) {
    for (const lod of ["", "_lod1"]) assert.ok(existsSync(new URL(`models/${q.model}/game/${q.model}_${q.key}${lod}.glb`, root)), q.key + lod);
    assert.ok(q.near < q.far && q.r > 0 && [q.x, q.y, q.z].every(Number.isFinite), q.key);
  }
  for (const name of Object.keys(KM)) {
    const p = at([...net.stations.values()].find((s) => s.name === name));
    assert.ok(scenery.some((q) => Math.hypot(q.x - p.x, q.z - p.z) < 60 && Math.abs(q.y - p.y) < 3), `${name} の駅がない`);
  }
});

test("地形・写真・建物・地図のファイルが、一覧のとおりにそろっている", () => {
  for (const L of land.photo) for (const [i, j] of L.tiles) assert.ok(existsSync(new URL(`photo/${L.size}/${i}_${j}.webp`, dir)), `${L.size}/${i}_${j}`);
  for (const [i, j] of city.tiles) assert.ok(existsSync(new URL(`city/${i}_${j}.bin.gz`, dir)), `city ${i}_${j}`);
  for (const q of map.images) assert.ok(existsSync(new URL(q.file, dir)), q.file);
  const has = new Set(land.near.tiles.map((t) => t.join())), photo = new Set(land.photo[0].tiles.map((t) => t.join())), n = land.near.size, im = map.images[1];
  for (const e of main) for (let s = 0; s < e.length; s += 200) {
    const f = e.path.at(s, {}), { type } = structureAt(e, s);
    assert.ok(f.x > im.x && f.z > im.z && f.x < im.x + 4200 * im.mpp && f.z < im.z + 2900 * im.mpp, `地図の外 ${e.id} ${s}`);
    if (inTunnel(type)) continue;
    assert.ok(has.has([Math.floor(f.x / n), Math.floor(f.z / n)].join()), `細かい地形がない ${e.id} ${s}`);
    assert.ok(photo.has([Math.floor(f.x / 1024), Math.floor(f.z / 1024)].join()), `写真がない ${e.id} ${s}`);
  }
  const b = bounds(net);
  for (const q of map.places) if (q.t === "station") assert.ok(q.x > b.x0 - 9500 && q.x < b.x1 + 9500 && q.z > b.z0 - 9500 && q.z < b.z1 + 9500, q.n);
});

test("はくたか: 高崎から軽井沢まで、30‰ の坂を登って停止位置に止まる", () => {
  const t = load(route.trains[0]);
  let sec = 0;
  for (let done = false; !done; sec += 0.1) {
    assert.ok(sec < 1500, "軽井沢に着かない");
    t.step(0.1, []);
    for (const e of t.events.splice(0)) if (e.type === "arrive" && e.station.name !== "高崎") assert.equal(e.station.name, "軽井沢"), near(e.error, 0, 0.5), (done = true);
  }
  near(t.odo / 1000, 41.8, 0.25, "距離 km");
  assert.ok(sec > 720 && sec < 1080, `所要 ${sec} 秒`);
});

test("全部の列車が 1.5 時間、重ならずに走り、停車駅にだけ止まる。区間列車は長野・富山で折り返す", () => {
  const { trains, step } = all(), hit = (a, b) => a.some(([e, p, q]) => b.some(([f, r, s]) => e === f && p < s && q > r));
  const calls = new Map(trains.map((t) => [t, []]));
  let max = 0;
  for (let k = 0; k < 5400 / 0.25; k++) {
    step(0.25);
    for (const t of trains) {
      max = Math.max(max, t.kmh);
      for (const e of t.events.splice(0)) {
        assert.notEqual(e.type, "bump");
        if (e.type === "arrive") calls.get(t).push(e.station.name);
      }
    }
    if (k % 40 === 0) trains.forEach((t, i) => trains.slice(i + 1).forEach((o) => assert.ok(!hit(t.spans(), o.spans()), `重なり ${t.service} ${o.service} ${k / 4} 秒`)));
  }
  near(max, 260, 3, "最高速度");
  const order = Object.keys(KM);
  for (const [t, l] of calls) {
    assert.ok(l.length >= 2, `${t.service} ${l}`);
    for (const n of l) assert.ok(t.stopsAt(n), `${t.service} が ${n} に停車`);
    if (t.service === "あさま") assert.ok(l.every((n) => order.indexOf(n) <= order.indexOf("長野")), `${l}`);
    if (t.service === "つるぎ") assert.ok(l.every((n) => order.indexOf(n) >= order.indexOf("富山")), `${l}`);
  }
});

test("列車を駅へ移す: 向きと停止位置が合い、そこから発車できる", () => {
  const { n, S, trains, step } = all(), t = trains[0];
  for (const name of ["敦賀", "福井", "長野", "富山", "金沢", "高崎"]) {
    const r = relocate(n, trains, S, t, name);
    assert.equal(typeof r, "object", `${name}: ${r}`);
    const l = t.route.locate(t.u), st = n.stationsOn(l.edge).find((q) => q.name === name);
    assert.ok(st && Math.abs(st.s - l.s) < 0.01 && t.v === 0 && t.doors, name);
    assert.ok(n.flows(l.edge, l.dir * t.heading), `${name} の向き`);
    const o = t.odo;
    for (let k = 0; k < 5 * 400 && Math.abs(t.odo - o) < 300; k++) step(0.2);
    assert.ok(Math.abs(t.odo - o) > 200, `${name} から発車しない`);
  }
});
