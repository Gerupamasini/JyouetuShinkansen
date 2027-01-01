// 走らせる車両の定義。形は models/<id>/game/ の GLB（models.json）を使います。
//
//   [公] 公表値（Wikipedia 日本語版の諸元表で確認）  [推] 裏付けのない推定値
// 座標は GLB と同じ: +x が前、+y が上、+z が右、原点はレール面・車体中心（m）。

const kmhs = (v) => v / 3.6;

/** 速度 (km/h) に対する値の折れ線 */
const curve = (pts) => (v) => {
  if (v <= pts[0][0]) return pts[0][1];
  for (let i = 1; i < pts.length; i++) {
    const [a, p] = pts[i - 1], [b, q] = pts[i];
    if (v <= b) return p + ((q - p) * (v - a)) / (b - a);
  }
  return pts[pts.length - 1][1];
};

/** 東京方の先頭車（号車 a）から b 号車までの編成を、b 号車を +u 側にして並べる。中間車の GLB は +x が東京方なので sgn = -1 */
const fromTokyo = (a, b, head, mid) => {
  const no = Array.from({ length: b - a + 1 }, (_, i) => b - i), size = (n) => (n === a || n === b ? head : mid);
  const length = no.reduce((s, n) => s + size(n).length, 0);
  let u = length / 2;
  const cars = no.map((n) => {
    const q = size(n), c = u - q.length / 2;
    u -= q.length;
    return { node: `Car${n}`, c, sgn: n === b ? 1 : -1, b: q.b, ends: [q.length / 2, -q.length / 2] };
  });
  return { length, cars };
};

export const VEHICLES = {
  e4: {
    name: "E4 系「Max」", line: "東北・上越新幹線", gauge: "standard", sound: "igbt",
    prefix: "Max", // 列車名の頭に付ける（Maxとき・Maxたにがわ）。オール 2 階建ての形式だけ
    units: [8, 16], unitName: "両", defaultUnits: 8,
    files: { 16: "_16" }, // 16 両は、中央の連結器をつないだ姿の別の GLB
    consist: (n) => {
      const lead = { b: [8.4, -9.1], ends: [12.85, -12.65] }, m = { b: [8.75, -8.75], ends: [12.5, -12.5] };
      // 8 両 1 本。u = 0 は 1〜8 号車、1 は 9〜16 号車。c0 = 編成の中心
      const set = (u, c0) => [
        { node: `Car${8 * u + 8}`, c: c0 + 87.85, sgn: 1, ...lead },
        ...[7, 6, 5, 4, 3, 2].map((no) => ({ node: `Car${8 * u + no}`, c: c0 - 112.5 + 25 * no, sgn: 1, ...m })),
        { node: `Car${8 * u + 1}`, c: c0 - 87.85, sgn: -1, ...lead },
      ];
      // 連結面は先端より 0.35 m 後ろなので、2 本つなぐと 402.1 m [公]
      return n === 16 ? { length: 402.1, cars: [...set(1, 100.35), ...set(0, -100.35)] } : { length: 201.4, cars: set(0, 0) };
    },
    eye: [6.75, 2.86, 0], eyeRear: null, seat: [3.3, 3.45, -1.05], seatCar: 3, wheelR: 0.455, body: 1.69, motorGear: 3.615,
    mass: 428 / 8, // t/両 [公] 編成 428.0 t
    maxSpeed: 240, // [公]
    powerNotches: 10, brakeNotches: 7, // [推]
    startAccel: kmhs(1.65), // [公]
    power: 6720 / 8, // kW/両 [公]
    brake: curve([[0, kmhs(2.69)], [70, kmhs(2.69)], [240, kmhs(1.05)]]), // [公]
    emergency: curve([[0, kmhs(4.04)], [70, kmhs(4.04)], [240, kmhs(1.57)]]), brakeLag: 0.6, // [公]
    resist: [1.2, 0.022, 0.0], aero: 0.0046, // [推]
    note: "8 両編成の公表値で走ります。走行抵抗は推定値です。",
  },
  e1: {
    name: "E1 系「Max」", line: "東北・上越新幹線", gauge: "standard", sound: "igbt", // 実車は GTO サイリスタ。その変調音は作っていない
    prefix: "Max", // Maxとき・Maxたにがわ
    units: [12], unitName: "両", defaultUnits: 12,
    consist: () => {
      // 先頭車 26.05 m + 中間車 25 m × 10 [公]。台車中心間 17.5 m は標準値 [推]
      const lead = { b: [8.225, -9.275], ends: [13.025, -13.025] }, m = { b: [8.75, -8.75], ends: [12.5, -12.5] };
      return {
        length: 302.1,
        cars: [
          { node: "Car12", c: 138.025, sgn: 1, ...lead },
          ...[11, 10, 9, 8, 7, 6, 5, 4, 3, 2].map((no) => ({ node: `Car${no}`, c: 25 * no - 162.5, sgn: 1, ...m })),
          { node: "Car1", c: -138.025, sgn: -1, ...lead },
        ],
      };
    },
    eye: [7.05, 3.5, 0], eyeRear: null, seat: [3.3, 3.45, -1.05], seatCar: 5, wheelR: 0.455, body: 1.69, motorGear: 3.63,
    mass: 692.5 / 12, // t/両 [公] 編成 692.5 t
    maxSpeed: 240, // [公]
    powerNotches: 10, brakeNotches: 7, // [推]
    startAccel: kmhs(1.6), // [公]
    power: 9840 / 12, // kW/両 [公]
    brake: curve([[0, kmhs(2.69)], [70, kmhs(2.69)], [118, kmhs(2.23)], [240, kmhs(1.05)]]), // [公]
    emergency: curve([[0, kmhs(4.04)], [70, kmhs(4.04)], [240, kmhs(1.57)]]), brakeLag: 0.6, // [推] E4 系と同じ
    resist: [1.2, 0.022, 0.0], aero: 0.0046, // [推] E4 系と同じ
    note: "12 両編成の公表値で走ります。非常ブレーキと走行抵抗は推定値です。",
  },
  e2: {
    name: "E2 系 0 番台", line: "東北・上越・北陸新幹線", gauge: "standard", sound: "igbt",
    units: [8, 10], unitName: "両", defaultUnits: 10,
    unitsOf: { n: 8, j: 10 }, // 塗装（編成の種類）ごとに両数が決まっている
    // GLB は 1 号車（東京方）が +x。ここでは E4 系とそろえて、新潟方の先頭（8・10 号車）を前にする
    consist: (n) => {
      const lead = { b: [8.4, -9.1], ends: [12.85, -12.85] }, m = { b: [8.75, -8.75], ends: [12.5, -12.5] }, end = 12.5 * n - 12.15;
      return {
        length: 25 * n + 1.4,
        cars: [
          { node: `Car${n}`, c: end, sgn: 1, ...lead },
          ...Array.from({ length: n - 2 }, (_, i) => ({ node: `Car${n - 1 - i}`, c: 12.5 * (n - 3 - 2 * i), sgn: -1, ...m })),
          { node: "Car1", c: -end, sgn: -1, ...lead },
        ],
      };
    },
    eye: [7.9, 2.86, 0], eyeRear: null, seat: [-1.8, 2.42, -1.2], seatCar: 3, wheelR: 0.43, body: 1.69, motorGear: 3.04,
    mass: 44.2, // t/両 [公] N 編成 352.1 t / 8 両、J 編成は 1000 番台の 442.8 t / 10 両
    maxSpeed: 240, // [公] 上越新幹線での営業最高速度（東北新幹線では 275）
    powerNotches: 10, brakeNotches: 7, // [推]
    startAccel: kmhs(1.6), // [公]
    power: (n) => (300 * 4 * (n - 2)) / n, // kW/両 [公] 300 kW × 4 台。両端のほかは電動車（N 7,200 kW、J 9,600 kW）
    brake: curve([[0, kmhs(2.7)], [70, kmhs(2.7)], [240, kmhs(1.15)]]), emergency: curve([[0, kmhs(4.0)], [70, kmhs(4.0)], [240, kmhs(1.7)]]), brakeLag: 0.5, // [推]
    resist: [1.2, 0.022, 0.0], aero: 0.0036, // [推]
    note: "N 編成は 8 両、J 編成は 10 両です。ブレーキと走行抵抗は推定値です。",
  },
  s200: {
    name: "200 系", line: "東北・上越新幹線", gauge: "standard", sound: "igbt", // 実車はサイリスタ連続位相制御と直流電動機。その音は作っていない
    units: [10, 12], unitName: "両", defaultUnits: 12,
    unitsOf: { f3: 12, k43: 10 }, // 塗装（編成の種類）ごとに両数が決まっている
    // 先頭車 25.15 m、中間車 25 m [公]。台車中心間 17.5 m は標準値で、国鉄の形式図とも合う
    consist: (n) => fromTokyo(1, n, { length: 25.15, b: [8.675, -8.825] }, { length: 25, b: [8.75, -8.75] }),
    eye: [8.15, 3.56, -0.42], eyeRear: null, seat: [-2.4, 2.48, -1.2], seatCar: 0, wheelR: 0.455, body: 1.69, backs: true, motorGear: 2.17, // [公] 歯車比 29:63
    mass: (n) => (n === 12 ? 697 : 585) / n, // t/両 [公] F 編成 697 t、K 編成は各形式の自重の合計
    maxSpeed: 240, // [公] F・K 編成（登場時と E・G 編成は 210）
    powerNotches: 10, brakeNotches: 7, // [推]
    startAccel: kmhs(1.5), // [公]
    power: 230 * 4, // kW/両 [公] MT201 形 230 kW × 4 台。全車が電動車
    brake: curve([[0, kmhs(2.6)], [70, kmhs(2.6)], [240, kmhs(1.05)]]), emergency: curve([[0, kmhs(3.9)], [70, kmhs(3.9)], [240, kmhs(1.57)]]), brakeLag: 0.7, // 70 km/h までは [公]、それより上は [推]
    resist: [1.2, 0.022, 0.0], aero: 0.0042, // [推]
    note: "国鉄色は 12 両、更新車は 10 両です。高速域のブレーキと走行抵抗は推定値です。",
  },
  e5: {
    name: "E5 系", line: "東北新幹線", gauge: "standard", sound: "igbt",
    units: [10], unitName: "両", defaultUnits: 10,
    // GLB は +x が東京方（1 号車）。上越新幹線は +u が新潟方なので、編成ごと 180 度回して並べる
    consist: () => fromTokyo(1, 10, { length: 26.5, b: [8, -9.5] }, { length: 25, b: [8.75, -8.75] }),
    eye: [5.75, 2.55, -0.34], eyeRear: null, seat: [0.52, 2.42, -1.12], seatCar: 4, wheelR: 0.43, body: 1.675, backs: true,
    motorGear: 2.65, // [公] 82:31
    mass: 453.5 / 10, // t/両 [公] 編成 453.5 t
    maxSpeed: 320, // [公]（この路線では線路の制限速度まで）
    powerNotches: 10, brakeNotches: 7, // [推]
    startAccel: kmhs(1.71), // [公]
    power: 9600 / 10, // kW/両 [公] 300 kW × 32 台
    brake: curve([[0, kmhs(2.7)], [70, kmhs(2.7)], [320, kmhs(1.05)]]), // [推]
    emergency: curve([[0, kmhs(4.0)], [70, kmhs(4.0)], [320, kmhs(1.6)]]), brakeLag: 0.6, // [推]
    resist: [1.2, 0.022, 0.0], aero: 0.0036, // [推]
    note: "質量・出力・起動加速度は公表値、減速度と走行抵抗は推定値です。",
  },
  e6: {
    name: "E6 系", line: "秋田新幹線", gauge: "standard", sound: "igbt",
    units: [7], unitName: "両", defaultUnits: 7,
    consist: () => fromTokyo(11, 17, { length: 23.075, b: [5.7875, -8.3625] }, { length: 20.5, b: [7.075, -7.075] }),
    eye: [5.2, 2.5, -0.34], eyeRear: null, seat: [0.34, 2.38, -0.95], seatCar: 3, wheelR: 0.43, body: 1.4725, backs: true,
    motorGear: 2.65, // [推] 主電動機が同じ E5 系の値
    mass: 306.5 / 7, // t/両 [公] 編成 306.5 t
    maxSpeed: 320, // [公]（この路線では線路の制限速度まで）
    powerNotches: 10, brakeNotches: 7, // [推]
    startAccel: kmhs(1.71), // [公] 新幹線区間
    power: 6000 / 7, // kW/両 [公] 300 kW × 20 台
    brake: curve([[0, kmhs(2.7)], [70, kmhs(2.7)], [320, kmhs(1.05)]]), // [推]
    emergency: curve([[0, kmhs(4.0)], [70, kmhs(4.0)], [320, kmhs(1.6)]]), brakeLag: 0.6, // [推]
    resist: [1.2, 0.022, 0.0], aero: 0.0036, // [推]
    note: "質量・出力・起動加速度は公表値、減速度と走行抵抗は推定値です。",
  },
  ec115: {
    name: "115 系 1000 番台", line: "上越線・信越線（在来線）", gauge: "narrow", sound: "dc",
    units: [3, 6], unitName: "両", defaultUnits: 3,
    // 3 両 1 本（新潟方からクモハ 115・モハ 114・クハ 115）。6 両は同じ編成を 2 本つなぐ
    consist: (n) => {
      const car = { b: [7, -7], ends: [10, -10] }, m = n / 3;
      return {
        length: 20 * n,
        cars: Array.from({ length: m }, (_, u) => 30 * (m - 1) - 60 * u).flatMap((c) => [
          { node: "Car1", c: c + 20, sgn: 1, ...car }, { node: "Car2", c, sgn: 1, ...car }, { node: "Car3", c: c - 20, sgn: -1, ...car },
        ]),
      };
    },
    eye: [9.0, 2.8, -0.8], eyeRear: null, seat: [2.07, 2.38, -0.95], seatCar: 1, wheelR: 0.455, body: 1.45,
    mass: 41, // t/両 [推] クモハ 44.0 t・モハ 43.8 t [公] と、クハの推定値の平均
    maxSpeed: 100, // [公]
    powerNotches: 5, brakeNotches: 7, // [推]
    startAccel: kmhs(2.0), // [公] 電動車 2 両と付随車 1 両の編成の値
    power: (120 * 8) / 3, // kW/両 [公] MT54 120 kW × 8 台を 3 両で割った値
    motorGear: 4.82, // [公]
    brake: curve([[0, kmhs(3.0)], [100, kmhs(3.0)]]), emergency: curve([[0, kmhs(4.0)], [100, kmhs(3.8)]]), brakeLag: 0.8, // [公] 常用 3.0・非常 4.0 km/h/s。高速域と遅れは [推]
    resist: [1.65, 0.0247, 0.028], resistPerCar: 0.0078, // kgf/t, kgf/t/(km/h), kgf/(km/h)²: 在来線の一般式（単位重量・先頭・中間）
    note: "加減速度・出力は公表値、質量・走行抵抗は推定値です。",
  },
  e129: {
    name: "E129 系", line: "上越線・信越線・越後線など（在来線）", gauge: "narrow", sound: "igbt",
    units: [2, 4], unitName: "両", defaultUnits: 4,
    unitsOf: { a: 2, b: 4 }, // 塗装（編成の種類）ごとに両数が決まっている
    // 新潟方（+x）からクモハ E129・(モハ E128・モハ E129・)クモハ E128。E128 は逆向き
    consist: (n) => ({
      length: 20 * n,
      cars: Array.from({ length: n }, (_, i) => ({ node: `Car${i + 1}`, c: 10 * (n - 1) - 20 * i, sgn: i % 2 ? -1 : 1, b: [6.9, -6.9], ends: [10, -10] })),
    }),
    eye: [8.62, 2.60, -0.855], eyeRear: null, seat: [-2.35, 2.36, -0.92], seatCar: 0, wheelR: 0.43, body: 1.475,
    mass: (n) => (n === 2 ? 74.2 : 138.5) / n, // t/両 [公] クモハ E129 37.2、モハ E128 31.6、モハ E129 32.7、クモハ E128 37.0
    maxSpeed: 110, // [公]
    powerNotches: 5, brakeNotches: 7, // [推]
    startAccel: kmhs(2.0), // [公]
    power: 280, // kW/両 [公] MT75B 140 kW × 2 台。どの車両も、台車 2 つの片方だけが動力つき
    motorGear: 6.06, // [公] 97:16
    brake: curve([[0, kmhs(3.6)], [110, kmhs(3.6)]]), emergency: curve([[0, kmhs(3.6)], [110, kmhs(3.6)]]), brakeLag: 0.5, // [公] 常用最大・非常とも 3.6 km/h/s。遅れは [推]
    resist: [1.65, 0.0247, 0.028], resistPerCar: 0.0078, // [推] 在来線の一般式（115 系と同じ）
    note: "A 編成は 2 両、B 編成は 4 両です。走行抵抗は推定値です。",
  },
};

/** 塗装ごとに両数が決まっている形式（unitsOf）で、替えた方 d に合わせて、もう一方をそろえる。want = {variant, units} */
export function pairUnits(def, want, d) {
  if (!def.unitsOf) return want;
  if (d.variant) return { ...want, units: def.unitsOf[d.variant] };
  return { ...want, variant: Object.keys(def.unitsOf).find((k) => def.unitsOf[k] === want.units) };
}

/** 列車の呼び名。名前のない列車は形式名で呼ぶ */
export function callName({ service, def }) {
  if (!service) return def.name;
  return def.prefix && !service.startsWith(def.prefix) ? def.prefix + service : service;
}

/** 使用車両: 形式と両数 */
/** GLB の節の名前 name が、車両 node（Car1 など）の根元か。形式番号は E の付くもの・付かないもの（200 系）・在来線のカタカナの 3 通り */
export const isCar = (name, node) => name.startsWith(`${node}_`) && /^Car\d+_(E?\d|Kumoha|Moha|Kuha)/.test(name);

export const stockName = (t) => `${t.def.name} ${t.units} ${t.def.unitName}`;

/** 軌間が合うか（標準軌はバラストとスラブの両方を走れる） */
export const fits = (def, kind) => (def.gauge === "narrow") === (kind === "narrow");
