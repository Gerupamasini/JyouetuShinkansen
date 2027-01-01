// 走行計算の確認。  node --test tests/sim/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { Network } from "../../site/sim/js/network.js";
import { Train } from "../../site/sim/js/train.js";
import { VEHICLES, isCar, pairUnits } from "../../site/sim/js/vehicles.js";

const near = (a, b, eps, msg) => assert.ok(Math.abs(a - b) <= eps, `${msg || ""} ${a} != ${b} (±${eps})`);
function straight(len, kind = "narrow", dy = 0) {
  const net = new Network();
  const a = { x: 0, y: 0, z: 0 }, b = { x: len, y: dy, z: 0 };
  const e = net.build(a, b, net.plan(a, b, { kind })).edge;
  return { net, e };
}
const put = (net, id, edge, s, units, dir = 1) => {
  const t = new Train(net, VEHICLES[id], { model: id, variant: "x", units: units || VEHICLES[id].defaultUnits, edge, s, dir });
  assert.ok(t.fitsTrack());
  return t;
};
const run = (t, sec, dt = 0.05, others = []) => { for (let i = 0; i < sec / dt; i++) t.step(dt, others); };

for (const [id, kind, accel] of [["ec115", "narrow", 2.0], ["e129", "narrow", 2.0], ["e4", "slab", 1.65], ["s200", "slab", 1.5], ["e1", "slab", 1.6], ["e2", "slab", 1.6], ["e5", "slab", 1.71], ["e6", "slab", 1.71]]) {
  test(`${id}: 起動加速度と最高速度`, () => {
    const { net, e } = straight(60000, kind);
    e.limits = [{ s0: 0, s1: e.length, v: 999 }];
    const t = put(net, id, e, 300);
    t.guard = false;
    t.setBrake(0);
    t.setPower(99);
    run(t, 3);
    const v = t.kmh;
    run(t, 5);
    near((t.kmh - v) / 5, accel, 0.12, "起動加速度 km/h/s");
    run(t, 600, 0.1);
    assert.ok(t.kmh > t.def.maxSpeed - 6 && t.kmh < t.def.maxSpeed + 6, `最高速度 ${t.kmh}`);
  });
  test(`${id}: 非常ブレーキの減速度`, () => {
    const { net, e } = straight(20000, kind);
    const t = put(net, id, e, 300);
    t.guard = false;
    t.v = 60 / 3.6;
    t.setBrake(t.EB);
    run(t, 2);
    const v = t.kmh;
    run(t, 3);
    near((v - t.kmh) / 3, t.def.emergency(40) * 3.6, 0.35);
    run(t, 20);
    assert.equal(t.v, 0);
  });
}

test("上り勾配では加速が鈍り、ブレーキなしの停車位置から後ろへ転がらない", () => {
  const f = straight(8000), g = straight(8000, "narrow", 200);
  const a = put(f.net, "ec115", f.e, 100), b = put(g.net, "ec115", g.e, 100);
  for (const t of [a, b]) { t.guard = false; t.setPower(5); run(t, 40); }
  assert.ok(b.kmh < a.kmh - 15, `${a.kmh} / ${b.kmh}`);
});

test("自動運転は駅の停止位置に 50 cm 以内で止まり、発車する", () => {
  for (const [id, kind, len] of [["ec115", "narrow", 60], ["e129", "narrow", 80], ["e4", "slab", 220], ["s200", "slab", 320], ["e1", "slab", 320], ["e2", "slab", 270], ["e5", "slab", 270], ["e6", "slab", 170]]) {
    const { net, e } = straight(14000, kind);
    const st = net.addStation(e, 11000, { len });
    const t = put(net, id, e, 200);
    t.auto = true;
    t.setBrake(0);
    let arrived = null, top = 0;
    for (let i = 0; i < 900 / 0.05 && !arrived; i++) { t.step(0.05); top = Math.max(top, t.kmh); arrived = t.events.find((q) => q.type === "arrive"); }
    assert.ok(arrived, `${id} が着かない（${t.kmh} km/h）`);
    near(arrived.error, 0, 0.5, id);
    assert.equal(arrived.station.id, st.id);
    assert.ok(top <= Math.min(t.def.maxSpeed, e.limits[0].v) + 0.5, `${id} ${top}`);
    run(t, 40);
    assert.ok(t.v > 3, `${id} が発車しない`);
  }
});

test("E4 系 16 両: 車両の並びが GLB と合い、駅の停止位置に止まる", () => {
  const def = VEHICLES.e4, c16 = def.consist(16), c8 = def.consist(8);
  assert.deepEqual(c16.cars.map((c) => c.node), Array.from({ length: 16 }, (_, i) => `Car${[16, 15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1][i]}`));
  near(c16.length, 402.1, 1e-6);
  // 隣り合う車両の間は 0〜0.2 m。中央の連結部だけは、連結面が先端より 0.35 m 後ろにあるので、先端どうしが 0.7 m 重なる
  const span = (q) => q.ends.map((e) => q.c + q.sgn * e).sort((x, y) => x - y);
  const gaps = c16.cars.slice(1).map((q, i) => span(c16.cars[i])[0] - span(q)[1]);
  for (const [i, g] of gaps.entries()) near(g, i === 7 ? -0.7 : 0.1, i === 7 ? 0.001 : 0.101, `${16 - i} 号車と ${15 - i} 号車の間`);
  for (const [cars, file] of [[c16.cars, "e4_toki_16_lod1"], [c8.cars, "e4_toki_lod1"]]) {
    const buf = readFileSync(new URL(`../../models/e4/game/${file}.glb`, import.meta.url));
    const { nodes } = JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString("utf8"));
    const at = {}, walk = (i, x) => { const n = nodes[i], u = x + (n.translation?.[0] || 0); at[n.name] = u; if (!/^Car/.test(n.name)) (n.children || []).forEach((k) => walk(k, u)); };
    const kids = new Set(nodes.flatMap((n) => n.children || []));
    nodes.forEach((_, i) => { if (!kids.has(i)) walk(i, 0); });
    for (const q of cars) {
      const name = Object.keys(at).find((k) => k === q.node || k.startsWith(`${q.node}_`));
      assert.ok(name, `${file} に ${q.node} が無い`);
      near(at[name], q.c, 0.002, `${file} ${name}`);
    }
  }
  const { net, e } = straight(16000, "slab");
  net.addStation(e, 12000, { len: 420 });
  const t = put(net, "e4", e, 420, 16);
  t.auto = true;
  t.setBrake(0);
  let arrived = null;
  for (let i = 0; i < 900 / 0.05 && !arrived; i++) { t.step(0.05); arrived = t.events.find((q) => q.type === "arrive"); }
  assert.ok(arrived, `着かない（${t.kmh} km/h）`);
  near(arrived.error, 0, 0.5);
});

test("E2 系: 車両の並びが GLB と合い、塗装と両数がそろって替わる", () => {
  const def = VEHICLES.e2;
  for (const [v, n] of [["n", 8], ["j", 10]]) for (const lod of ["", "_lod1"]) {
    const buf = readFileSync(new URL(`../../models/e2/game/e2_${v}${lod}.glb`, import.meta.url));
    const { nodes } = JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString("utf8"));
    const { cars, length } = def.consist(n);
    assert.equal(cars.length, n);
    near(length, n === 8 ? 201.4 : 251.4, 1e-6);
    near(cars[0].c + 12.85, length / 2, 1e-6);
    for (const q of cars) {
      const k = nodes.find((x) => new RegExp(`^${q.node}_E\\d`).test(x.name));
      assert.ok(k, `${v}${lod} に ${q.node} が無い`);
      near(k.translation?.[0] || 0, -q.c, 0.002, k.name); // GLB とは前後が逆
      assert.equal(k.rotation ? 1 : -1, q.sgn, k.name);
    }
  }
  near(def.power(8) * 8, 7200, 1e-6);
  near(def.power(10) * 10, 9600, 1e-6);
  assert.deepEqual(pairUnits(def, { variant: "n", units: 10 }, { variant: "n" }), { variant: "n", units: 8 });
  assert.deepEqual(pairUnits(def, { variant: "n", units: 10 }, { units: 10 }), { variant: "j", units: 10 });
});

test("200 系: 2 種類の編成の並びが GLB と合い、塗装と両数がそろって替わり、灯がそろっている", () => {
  const def = VEHICLES.s200;
  for (const [v, n, len] of [["f3", 12, 300.3], ["k43", 10, 250.3]]) {
    const { cars, length } = def.consist(def.unitsOf[v]);
    near(length, len, 1e-6);
    assert.deepEqual(cars.map((q) => q.node), Array.from({ length: n }, (_, i) => `Car${n - i}`));
    near(cars[0].c + cars[0].ends[0], length / 2, 1e-6);
    for (const lod of ["", "_lod1"]) {
      const buf = readFileSync(new URL(`../../models/s200/game/s200_${v}${lod}.glb`, import.meta.url));
      const { nodes, materials, extensions } = JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString("utf8"));
      for (const q of cars) {
        const roots = nodes.filter((x) => isCar(x.name, q.node)), k = roots[0];
        assert.equal(roots.length, 1, `${v}${lod} ${q.node}: 車両の根元が ${roots.length} 個`);
        assert.match(k.name, /_2\d\d_\d+$/);
        near(k.translation?.[0] || 0, q.c, 0.002, k.name);
        assert.equal(k.rotation ? -1 : 1, q.sgn, k.name);
        for (const i of [0, 1]) near(nodes.find((x) => x.name === `${q.node}_Bogie${i + 1}`).translation[0], q.b[i], 0.002, `${k.name} の台車`);
      }
      for (const no of [1, n]) for (const e of "ab") for (const r of ["lamp", "red"]) for (const s of "LR") assert.ok(nodes.some((x) => x.name === `Car${no}_${e}_Lamp_${r}_${s}`), `${v}${lod} ${no} ${e} ${r} ${s}`);
      assert.deepEqual(extensions.KHR_materials_variants.variants.map((q) => q.name).sort(), ["Forward", "Off", "Reverse"]);
      for (const m of ["lamp_on", "red_on"]) assert.ok(materials.some((k) => k.name === `S200_${m}`), `${v}${lod} ${m}`);
    }
  }
  assert.deepEqual(pairUnits(def, { variant: "f3", units: 10 }, { variant: "f3" }), { variant: "f3", units: 12 });
  assert.deepEqual(pairUnits(def, { variant: "f3", units: 10 }, { units: 10 }), { variant: "k43", units: 10 });
});

test("E1 系: 12 両の並びが GLB と合い、台車の位置と灯の材質・目印がそろっている", () => {
  const def = VEHICLES.e1, c = def.consist(def.defaultUnits), lead = c.cars[0];
  near(c.length, 302.1, 1e-6);
  assert.deepEqual(c.cars.map((q) => q.node), Array.from({ length: 12 }, (_, i) => `Car${12 - i}`));
  near(lead.c + lead.ends[0], c.length / 2, 1e-6);
  for (const v of ["toki", "green"]) for (const lod of ["", "_lod1"]) {
    const buf = readFileSync(new URL(`../../models/e1/game/e1_${v}${lod}.glb`, import.meta.url));
    const { nodes, materials } = JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString("utf8"));
    for (const q of c.cars) {
      const n = nodes.find((k) => new RegExp(`^${q.node}_E1\\d\\d`).test(k.name));
      assert.ok(n, `${v}${lod} に ${q.node} が無い`);
      near(n.translation?.[0] || 0, q.c, 0.002, n.name);
      assert.equal(n.rotation ? -1 : 1, q.sgn, n.name);
      for (const i of [0, 1]) near(nodes.find((k) => k.name === `${q.node}_Bogie${i + 1}`).translation[0], q.b[i], 0.002, `${n.name} の台車`);
    }
    for (const k of [1, 12]) for (const r of ["lamp_a", "lamp_b", "red_a", "red_b"]) for (const s of "LR") assert.ok(nodes.some((n) => n.name === `Car${k}_Lamp_${r}_${s}`), `${v}${lod} ${k} ${r} ${s}`);
    for (const m of ["lamp_a_on", "lamp_b_on", "red_a_on", "red_b_on"]) assert.ok(materials.some((k) => k.name === `E1_${m}`), `${v}${lod} ${m}`);
  }
});

test("E5 系・E6 系: 車両の並びが、180 度回した GLB と合い、台車の位置と灯の材質がそろっている", () => {
  for (const [id, key, length, first, last] of [["e5", "u", 253, 10, 1], ["e6", "z", 148.65, 17, 11]]) for (const lod of ["", "_lod1"]) {
    const buf = readFileSync(new URL(`../../models/${id}/game/${id}_${key}${lod}.glb`, import.meta.url));
    const { nodes, materials } = JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString("utf8"));
    const def = VEHICLES[id], c = def.consist(def.defaultUnits);
    near(c.length, length, 1e-6);
    assert.equal(c.cars.length, def.defaultUnits);
    assert.deepEqual([c.cars[0].node, c.cars.at(-1).node], [`Car${first}`, `Car${last}`]);
    for (const q of c.cars) {
      const n = nodes.find((k) => new RegExp(`^${q.node}_E\\d`).test(k.name));
      assert.ok(n, `${id}${lod} に ${q.node} が無い`);
      near(-(n.translation?.[0] || 0), q.c, 0.002, n.name);
      assert.equal(n.rotation ? 1 : -1, q.sgn, n.name);
      for (const i of [0, 1]) near(nodes.find((k) => k.name === `${q.node}_Bogie${i + 1}`).translation[0], q.b[i], 0.002, `${n.name} の台車`);
    }
    for (const m of ["lens", "tail"]) assert.ok(materials.some((k) => k.name === `${id.toUpperCase()}_${m}`), `${id}${lod} ${m}`);
  }
});

test("115 系: 車両の並びが GLB と合い、灯の材質がそろっている", () => {
  const { consist } = VEHICLES.ec115;
  for (const v of ["niigata1", "niigata2", "niigata3", "natsukashi"]) for (const lod of ["", "_lod1"]) {
    const buf = readFileSync(new URL(`../../models/ec115/game/ec115_${v}${lod}.glb`, import.meta.url));
    const { nodes, materials } = JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString("utf8"));
    for (const q of consist(3).cars) {
      const n = nodes.find((k) => new RegExp(`^${q.node}_(Kumoha|Moha|Kuha)`).test(k.name));
      assert.ok(n, `${v}${lod} に ${q.node} が無い`);
      near(n.translation?.[0] || 0, q.c, 0.002, n.name);
      assert.equal(n.rotation ? -1 : 1, q.sgn, n.name);
    }
    for (const m of ["lamp", "lamp_off", "reflector", "reflector_off", "tail_lens", "tail_lit"]) assert.ok(materials.some((k) => k.name === `EC115_${m}`), `${v}${lod} ${m}`);
  }
  assert.deepEqual(consist(6).cars.map((c) => c.c), [50, 30, 10, -10, -30, -50]);
  assert.equal(consist(6).length, 120);
});

test("E129 系: 編成と両数が組になり、車両の並びが GLB と合い、灯の材質がそろっている", () => {
  const def = VEHICLES.e129;
  assert.deepEqual(pairUnits(def, { variant: "a", units: 4 }, { variant: "a" }), { variant: "a", units: 2 });
  for (const [v, n] of Object.entries(def.unitsOf)) for (const lod of ["", "_lod1"]) {
    const buf = readFileSync(new URL(`../../models/e129/game/e129_${v}${lod}.glb`, import.meta.url));
    const { nodes, materials } = JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString("utf8"));
    const { cars, length } = def.consist(n);
    assert.equal(length, 20 * n);
    assert.equal(nodes.filter((k) => /^Car\d+_/.test(k.name)).length, n);
    for (const q of cars) {
      const k = nodes.find((o) => new RegExp(`^${q.node}_(Kumoha|Moha)`).test(o.name));
      assert.ok(k, `${v}${lod} に ${q.node} が無い`);
      near(k.translation?.[0] || 0, q.c, 0.002, k.name);
      assert.equal(k.rotation ? -1 : 1, q.sgn, k.name);
      const at = k.children.map((c) => nodes[c]).filter((o) => /Bogie/.test(o.name)).map((o) => o.translation[0]).sort((a, b) => b - a);
      q.b.forEach((b, i) => near(at[i], b, 0.002, `${k.name} の台車`));
    }
    for (const m of ["lamp", "lamp_off", "reflector", "reflector_off", "tail_lens", "tail_lit"]) assert.ok(materials.some((k) => k.name === `E129_${m}`), `${v}${lod} ${m}`);
  }
});

test("自動運転で停車したあと、手動で戸を閉めて発車できる", () => {
  const { net, e } = straight(5000);
  net.addStation(e, 2000, { len: 60 });
  const t = put(net, "ec115", e, 200);
  t.setAuto(true);
  for (let i = 0; i < 6000 && !t.doors; i++) t.step(0.05);
  assert.ok(t.doors && t.dwell > 0);
  t.setAuto(false);
  t.setPower(5);
  run(t, 3);
  assert.equal(t.v, 0, "戸が開いたまま動いた");
  assert.equal(t.toggleDoors(), true);
  t.setPower(5);
  run(t, 10);
  assert.ok(t.kmh > 10, `発車しない ${t.kmh}`);
});

test("保安装置と自動運転は、行き止まりの手前で止める", () => {
  for (const auto of [true, false]) {
    const { net, e } = straight(4000);
    const t = put(net, "ec115", e, 100);
    t.auto = auto;
    t.setBrake(0);
    if (!auto) t.setPower(5);
    run(t, 400);
    assert.ok(t.v < 0.05);
    const gap = e.length - (t.route.locate(t.lead()).s);
    assert.ok(gap > 0.5 && gap < 30, `残り ${gap}`);
    assert.ok(!t.events.some((q) => q.type === "bump"));
  }
});

test("保安装置を切ると車止めに当たって止まる", () => {
  const { net, e } = straight(2000);
  const t = put(net, "ec115", e, 100);
  t.guard = false;
  t.setPower(5);
  run(t, 200);
  assert.ok(t.events.some((q) => q.type === "bump"));
  assert.equal(t.v, 0);
});

test("前の列車の手前で止まる", () => {
  const { net, e } = straight(5000);
  const a = put(net, "ec115", e, 3000), b = put(net, "ec115", e, 200);
  b.auto = true;
  b.setBrake(0);
  run(b, 300, 0.05, [a, b]);
  const gap = a.u + 3000 - a.half - (b.u + 200 + b.half);
  assert.ok(gap > 10 && gap < 60, `間隔 ${gap}`);
});

test("分岐器の向きに従い、折り返して戻れる", () => {
  const { net, e } = straight(1500);
  const from = { edge: e, s: 500, dir: 1 }, to = { x: 760, y: 0, z: 40 };
  const r = net.build(from, to, net.plan(from, to));
  const { node, side } = net.turnouts()[0];
  node.sw[side] = r.edge.id;
  const first = net.at(node, -side)[0];
  const t = put(net, "ec115", first, 200, 1);
  t.auto = true;
  t.setBrake(0);
  run(t, 120);
  assert.equal(t.route.locate(t.lead()).edge.id, r.edge.id);
  assert.ok(t.v < 0.05);
  assert.ok(t.turnBack());
  run(t, 90);
  assert.equal(t.route.locate(t.lead()).edge.id, first.id);
});

test("走行中に線路を切っても位置が変わらない", () => {
  const { net, e } = straight(1500);
  const t = put(net, "ec115", e, 700, 3, -1);
  const p = t.route.frame(t.u + 10, {});
  net.split(e, 698);
  t.route.replace(net.lastSplit);
  const q = t.route.frame(t.u + 10, {});
  near(p.x, q.x, 1e-6);
  near(Math.cos(p.th), Math.cos(q.th), 1e-9);
});

test("両数の切り替え: 先頭を変えずに後ろへ延び、つかえるときは前へ延びる", () => {
  const { net, e } = straight(3000, "slab");
  const t = put(net, "e4", e, 1000);
  for (const cab of [1, -1]) {
    t.cab = cab;
    const lead = t.lead();
    t.setUnits(16, t.placeFor(16));
    near(t.lead(), lead, 1e-9, "先頭");
    near(t.length, 402.1, 1e-9);
    assert.equal(t.cars.length, 16);
    near(t.mass, 856000, 1);
    t.setUnits(8, t.placeFor(8));
    near(t.lead(), lead, 1e-9, "先頭");
  }
  // 後ろが行き止まり
  const s = put(net, "e4", e, 110);
  s.setUnits(16, s.placeFor(16));
  assert.ok(s.route.locate(s.u - s.half).s >= 0 && s.route.locate(s.u - s.half).over === 0);
  // 後ろにほかの列車
  const q = put(net, "e4", e, 1500);
  assert.ok(q.placeFor(16, (u, half) => u - half > -120) > 0);
  assert.equal(q.placeFor(16, () => false), null);
  // 線路が足りない
  const short = straight(300, "slab");
  const r = put(short.net, "e4", short.e, 150);
  assert.equal(r.placeFor(16), null);
  near(r.u, 0, 1e-9);
});

test("両数の切り替え: 駅では停止位置に合ったままになる", () => {
  for (const len of [230, 410]) {
    const { net, e } = straight(3000, "slab");
    net.addStation(e, 1500, { name: "駅", len, side: 1 });
    const t = put(net, "e4", e, 1500);
    for (const n of [16, 8]) {
      t.setUnits(n, t.placeFor(n));
      near(t.scan(400).stations[0].d, 0, 1e-6, `${n} 両`);
    }
    near(t.u, 0, 1e-6);
  }
});
