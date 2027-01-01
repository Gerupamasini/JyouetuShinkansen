// 保存した路線を開くとき、保存のあとで加わった形式の列車を足す（描画に依存しない）
import { fits } from "./vehicles.js";

/** 出した形式を記録していなかったころの、はじめの列車の形式 */
const BEFORE = ["e4", "e2", "ec115"];

export const models = (trains) => [...new Set(trains.map((t) => t.model))];

/**
 * はじめの列車 start のうち、保存した列車 saved のあとで加わった形式のもの。
 * known: これまでにこの路線で出した形式（記録がなければ空）。一度出した形式は、撤去されていても戻さない
 */
export function newcomers(start, saved, known) {
  const old = new Set([...(known || BEFORE), ...models(saved)]);
  return start.filter((t) => !old.has(t.model));
}

/** 列車 d を置く所の候補: 決められた位置、だめなら、編成の入るホーム（終点では、出発する向き） */
export function* places(net, def, d) {
  yield d;
  const { length } = def.consist(d.units);
  for (const st of net.stations.values()) {
    const e = net.edges.get(st.edge);
    if (!e || !fits(def, e.kind) || st.len < length) continue;
    for (const dir of [d.dir, -d.dir]) if (st.turn !== dir && net.flows(e, dir)) yield { ...d, edge: e.id, s: st.s, dir };
  }
}
