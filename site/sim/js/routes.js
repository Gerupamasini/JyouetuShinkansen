// 選べる路線。routes/<id>/ のデータ（tools/ のスクリプトが作る）から開く。
import { Network } from "./network.js";
import { RealTerrain, gunzip } from "./terrain.js";
import { setTerrain } from "./ground.js";
import { cityReader } from "./city.js";
import { VEHICLES } from "./vehicles.js";

const CREDIT = "地形・写真: 国土地理院（基盤地図情報・地理院タイル）を加工、線路・建物: © OpenStreetMap contributors (ODbL)、土地利用: © ESA WorldCover 2021 (CC BY 4.0)";

// maxSpeed: 車両の最高速度が、vehicles.js の値（上越新幹線でのもの）と違う路線
export const ROUTES = {
  joetsu: {
    name: "上越新幹線 大宮〜新潟・ガーラ湯沢", store: "joetsu-shinkansen-line-v1", dir: "../routes/joetsu/",
    credit: CREDIT,
  },
  hokuriku: {
    name: "北陸新幹線 高崎〜敦賀", store: "hokuriku-shinkansen-line-v1", dir: "../routes/hokuriku/", credit: CREDIT,
    maxSpeed: { e2: 260 }, // [公] E2 系の北陸新幹線（長野まで）での営業最高速度
  },
};
export const FIRST = "joetsu";

const get = async (url, type) => {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url} を読み込めません（${r.status}）`);
  return r[type]();
};

/** 路線を開く。{id, land: 地面と景色のデータ, start(): {net, trains}} を返す */
export async function openRoute(id) {
  const R = ROUTES[id];
  for (const [k, v] of Object.entries(R.maxSpeed || {})) VEHICLES[k].maxSpeed = v; // 路線を替えるときは、ページごと開き直す
  const base = new URL(R.dir, import.meta.url).href;
  const [route, land, scenery, city] = await Promise.all(["route", "land", "scenery", "city"].map((n) => get(`${base}${n}.json`, "json")));
  // 標高と土地利用は、走りながら順に読む（terrain.js の want）
  setTerrain(new RealTerrain(land, (name) => get(`${base}land/${name}.bin.gz`, "arrayBuffer").then(gunzip)));
  return { id, land: { photo: land.photo, base: `${base}photo/`, map: { photo: land.photo, base, map: () => get(`${base}map.json`, "json") }, scenery, city, readCity: cityReader(base, get), gantries: route.gantries || [] }, start: () => ({ net: Network.fromJSON(route.net), trains: route.trains }) };
}
