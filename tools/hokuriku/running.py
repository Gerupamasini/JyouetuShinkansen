"""駅のホーム、分岐器のはじめの向き、信号、はじめに走っている列車。しくみは tools/joetsu/ops.py と同じ。

信号は、実物の配置ではなく、自動運転の列車どうしが行き違えなくなったり、同じホームに入ろうとしたりしないためのもの。
"""
from yards import CENTER, JOIN, PLATFORM, S0, SPACING    # noqa: F401  （builder に値を入れてから ops を読む）
from ops import Ops
from line import edge_at

# 島式 2 面 4 線の駅: (駅, 下りの副本線, 上りの副本線)。停車する列車は、ふだん本線のホームに入る。先の 2 つは、通過列車に道をゆずるため副本線に入る
ISLAND = [("軽井沢", "K1", "K2", "side"), ("上越妙高", "M1", "M2", "side"), ("長野", "N1", "N2", "main"), ("富山", "T1", "T2", "main"), ("金沢", "Z1", "Z2", "main")]
OUTSIDE = [("加賀温泉", "G1", "G2"), ("越前たけふ", "E1", "E2")]        # 通過線の外側に相対式ホーム
BACK = dict(N1=dict(back=1), T1=dict(back=-1))       # 途中で折り返す列車（あさま・つるぎ）が着くホームと、着くときの向き
PLAIN = ["安中榛名", "佐久平", "上田", "飯山", "糸魚川", "黒部宇奈月温泉", "新高岡", "小松", "芦原温泉", "福井"]


class Yard(Ops):
    def mark(self, k, name):
        return self.L[k].marks[name]

    def straight(self, k, name, side):
        """線 k の印 name を、直進の向きにする。"""
        self.throw(k, name, side, k)

    def approach(self, name, k, side_line, d, first, far=420.0, turn=(), pre=None):
        """本線 k の駅への入口の信号と、両方のホームの出口の信号。first: 停車する列車が先に選ぶ線。turn: この駅で折り返す列車の進路、pre: ほかの列車の進路に足す範囲と分岐器。"""
        n = f"{name} {side_line}"
        a, b = (n + "a", n + "b") if d > 0 else (n + "b", n + "a")
        sa, sb = self.mark(k, a), self.mark(k, b)
        c = self.at(k, CENTER[name], 0 if k == "D" else SPACING)
        u = self.at(side_line, CENTER[name], self.side[side_line])
        end = c + d * max(far, abs(sb - c) + 15)
        main = dict(clear=self.clear(k, sa, end), set=[self.sw(k, a, d, k)])
        side = dict(stop=name, clear=self.clear(side_line, 0, self.L[side_line].L) + self.clear(k, sb, end), set=[self.sw(k, a, d, side_line, last=d < 0)])
        stop = dict(stop=name, **main)
        routes = list(turn) + ([stop, side] if first == "main" else [side] if first == "only" else [side, stop]) + [main]
        if pre:
            for r in {id(r): r for r in (side, stop, main)}.values():
                r["clear"], r["set"] = r["clear"] + pre["clear"], r["set"] + pre["set"]
        self.throw(k, a, d, side_line if first != "main" else k, last=d < 0)
        self.signal(k, sa - d * 150, d, routes)
        beyond = self.clear(k, sb - d * 5, sb + d * 900)
        self.signal(side_line, u + d * 190, d, [dict(clear=beyond, set=[])])
        if first != "only":
            self.signal(k, c + d * 190, d, [dict(clear=self.clear(k, c + d * 195, sb + d * 900), set=[])])


def operate(B, net):
    O = Yard(B, net)
    L = B.lines
    from yards import SIDINGS
    O.side = {k: d for _, k, _, _, _, _, d in SIDINGS}
    for l in L.values():                             # 分岐器は、はじめはすべて直進
        for n in l.marks:
            for side in (1, -1):
                try:
                    O.throw(next(k for k, v in L.items() if v is l), n, side, next(k for k, v in L.items() if v is l))
                except StopIteration:
                    pass
    for n in PLAIN:
        two = n == "福井"                             # 福井は島式ホーム 1 面
        O.station("D", CENTER[n], n, 310, 1 if two else -1, own=True)
        O.station("U", CENTER[n], n, 310, -1 if two else 1, d=12.9 if two else SPACING, own=True)
    for n, a, b, first in ISLAND:
        O.station("D", CENTER[n], n, 310, -1, own=True), O.station(a, CENTER[n], n, 310, 1, d=O.side[a], own=True, **BACK.get(a, {}))
        O.station("U", CENTER[n], n, 310, 1, d=SPACING, own=True), O.station(b, CENTER[n], n, 310, -1, d=O.side[b], own=True)
    for n, a, b in OUTSIDE:
        O.station(a, CENTER[n], n, 310, -1, d=O.side[a], own=True), O.station(b, CENTER[n], n, 310, 1, d=O.side[b], own=True)
    turn = {("長野", "D"): nagano(O), ("富山", "U"): toyama(O)}
    x = O.mark("U", "富山 tx2b")
    through = dict(clear=O.clear("U", O.mark("U", "富山 T2b"), x + 150), set=[O.sw("U", "富山 tx2b", -1, "U")])
    for n, a, b, first in ISLAND:
        O.approach(n, "D", a, 1, first, turn=turn.get((n, "D"), ()))
        O.approach(n, "U", b, -1, first, turn=turn.get((n, "U"), ()), pre=through if n == "富山" else None)
    for n, a, b in OUTSIDE:
        O.approach(n, "D", a, 1, "only"), O.approach(n, "U", b, -1, "only")
    takasaki(O), tsuruga(O)
    return trains(O)


def nagano(O):
    """あさま（高崎〜長野）: 11番線（N1）に着いて折り返し、駅の東の渡り線から上り線に入る。"""
    c, L = CENTER["長野"], O.L
    sa, sb = O.mark("D", "長野 N1a"), O.mark("D", "長野 N1b")
    x, y = O.mark("D", "長野 nx2b"), O.mark("U", "長野 nx2a")
    u = O.at("N1", c, O.side["N1"])
    O.signal("N1", u - 190, -1, [dict(clear=O.clear("D", x - 5, sa) + O.clear("nx2", 0, 999) + O.clear("U", y - 900, y + 90), set=[O.sw("D", "長野 nx2b", -1, "nx2", last=True)])])
    return [dict(stop="長野", turn=True, clear=O.clear("N1", 0, L["N1"].L) + O.clear("D", x - 40, sa), set=[O.sw("D", "長野 N1a", 1, "N1")])]


def toyama(O):
    """つるぎ（富山〜敦賀）: 駅の西の渡り線から 14番線（T1）に着き、折り返して下りになる。"""
    L = O.L
    x, y, sb = O.mark("U", "富山 tx2b"), O.mark("D", "富山 tx2a"), O.mark("D", "富山 T1b")
    return [dict(stop="富山", turn=True, clear=O.clear("U", x - 5, x + 150) + O.clear("tx2", 0, 999) + O.clear("D", sb, y + 40) + O.clear("T1", 0, L["T1"].L),
                 set=[O.sw("U", "富山 tx2b", -1, "tx2", last=True), O.sw("D", "富山 T1b", -1, "T1", last=True)])]


def takasaki(O):
    """高崎。東京から来る列車はないので、着いた列車は駅の西の渡り線で下り側へ渡り、12・11番線（A1・A0）で折り返す。"""
    L = O.L
    for k, d, side, t in (("A1", -4.4, -1, -1), ("A0", -17.9, 1, -1), ("B1", 8.8, 1, None), ("B0", 22.0, -1, None)):
        O.st[k] = O.station(k, 0, "高崎", 410, side, d=d, own=True, **({"turn": t} if t else {}))
    B1, Ju, D, A1 = L["B1"], L["Ju"], L["D"], L["A1"]
    far = O.at("B1", 1700, 11)
    p4, p3, d3 = O.mark("B1", "高崎 t4b"), O.mark("Ju", "高崎 t3b"), O.mark("D", "高崎 t3a")
    sb, a0 = O.mark("D", "高崎 A1b"), O.mark("A1", "高崎 A0b")
    way = O.clear("B1", p4 - 5, far) + O.clear("t4", 0, 999) + O.clear("Ju", p3, O.mark("Ju", "高崎 t4a")) + O.clear("t3", 0, 999) + O.clear("D", sb, d3 + 10) + O.clear("A1", a0, A1.L)
    sets = [O.sw("B1", "高崎 t4b", -1, "t4", last=True), O.sw("Ju", "高崎 t3b", -1, "t3", last=True), O.sw("D", "高崎 A1b", -1, "A1", last=True)]
    O.signal("B1", far, -1, [dict(stop="高崎", clear=way + O.clear("A1", O.st["A1"] - 220, a0), set=sets + [O.sw("A1", "高崎 A0b", -1, "A1")]),
                             dict(stop="高崎", clear=way + O.clear("A0", O.st["A0"] - 220, 9999), set=sets + [O.sw("A1", "高崎 A0b", -1, "A0", last=True)])])
    fork = O.sw("D", "上越下りa", 1, "D")
    D.opt.setdefault("fork", fork)
    for k, u in (("A1", a0 - 60), ("A0", O.st["A0"] + 215)):
        O.signal(k, min(u, O.st[k] + 215), 1, [dict(clear=(O.clear("A1", a0, A1.L) if k == "A0" else O.clear("A1", O.st["A1"] + 220, A1.L)) + O.clear("D", sb, sb + 900), set=[fork])])


def tsuruga(O):
    """敦賀。下りの列車は外側の R1 か本線 D のホームに着き、そこで折り返して、駅の東の渡り線から上り線に入る。"""
    c, L = CENTER["敦賀"], O.L
    for k, d, side in (("R1", -13.2, 1), ("D", 0, -1), ("U", SPACING, 1), ("R2", 17.6, -1)):
        O.st[k] = O.station(k, c, "敦賀", 330, side, d=d, own=True, turn=1)
    m = lambda k, n: O.mark(k, f"敦賀 {n}")
    far, sw = O.at("D", c - 1000), m("D", "R1a")
    thr = O.clear("D", far + 5, sw)
    go = O.sw("D", "敦賀 rx1a", 1, "D")
    O.signal("D", far, 1, [dict(stop="敦賀", clear=thr + O.clear("R1", 0, O.st["R1"] + 175), set=[go, O.sw("D", "敦賀 R1a", 1, "R1")]),
                           dict(stop="敦賀", clear=thr + O.clear("D", sw, O.st["D"] + 175), set=[go, O.sw("D", "敦賀 R1a", 1, "D")])])
    out = dict(clear=O.clear("D", m("D", "rx2b") - 5, sw) + O.clear("rx2", 0, 999) + O.clear("U", m("U", "rx2a") - 900, m("U", "rx2a") + 90), set=[O.sw("D", "敦賀 rx2b", -1, "rx2", last=True)])
    O.signal("R1", O.st["R1"] - 190, -1, [out])
    O.signal("D", O.st["D"] - 190, -1, [dict(clear=out["clear"] + O.clear("D", sw, O.st["D"] - 190), set=out["set"])])
    for k in ("U", "R2"):
        O.signal(k, O.st[k] - 190, -1, [dict(clear=O.clear("U", m("U", "rx2a") - 900, m("U", "R2a")), set=[O.sw("U", "敦賀 rx1b", -1, "U")])])


SMALL = ["安中榛名", "軽井沢", "佐久平", "上田", "飯山", "上越妙高", "糸魚川", "黒部宇奈月温泉", "新高岡", "小松", "加賀温泉", "芦原温泉", "越前たけふ"]


def trains(O):
    """はじめの列車。かがやき = 長野・富山・金沢・福井に停車、はくたか = 安中榛名などを通過、あさま = 高崎〜長野、つるぎ = 富山〜敦賀。
    車両は、あさまに使われた E2 系 N 編成（8 両）が中心。実物の E7 系・W7 系のモデルはない。"""
    B = O.B
    out = []

    def run(k, p, d, name, skip=(), model="e2", variant="n", units=8, turns=()):
        if isinstance(p, str):
            e, s = edge_at(O.L[k], O.st[p]) if p in O.st and not isinstance(O.st[p], tuple) else O.st[p]
        else:
            e, s = edge_at(O.L[k], O.at(k, p, SPACING if k == "U" else 0))
        out.append(dict(model=model, variant=variant, units=units, edge=e, s=round(s, 2), dir=d, auto=True, shuttle=True, service=name, **({"pass": list(skip)} if skip else {}), **({"turns": list(turns)} if turns else {})))

    local = ["安中榛名", "佐久平", "上田"]
    asama, tsurugi = dict(turns=["長野"]), dict(turns=["富山"])
    run("A1", "A1", 1, "はくたか", local)                       # 0: はじめに運転する列車
    run("D", 21500, 1, "あさま", **asama)
    run("D", 70500, 1, "かがやき", SMALL)
    run("D", 128000, 1, "はくたか", local)
    run("D", 200000, 1, "かがやき", SMALL)
    run("D", 268000, 1, "はくたか", local)
    run("D", 318000, 1, "つるぎ", **tsurugi)
    run("D", 362000, 1, "かがやき", SMALL)
    run("D", 412000, 1, "つるぎ", ["小松", "越前たけふ"], **tsurugi)
    run("R1", "R1", -1, "かがやき", SMALL)
    run("U", 448500, -1, "はくたか", local)
    run("U", 395500, -1, "つるぎ", **tsurugi)
    run("U", 333500, -1, "かがやき", SMALL)
    run("U", 272000, -1, "はくたか", local)
    run("U", 206000, -1, "かがやき", SMALL)
    run("U", 150500, -1, "はくたか", local)
    run("U", 112000, -1, "あさま", **asama)
    run("U", 50000, -1, "かがやき", SMALL)
    return out
