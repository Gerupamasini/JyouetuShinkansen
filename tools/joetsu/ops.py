"""駅のホーム、分岐器のはじめの向き、信号（列車を待たせる所と、開く進路）、はじめに走っている列車。

信号は、実物の配置ではなく、自動運転の列車どうしが行き違えなくなったり、同じホームに入ろうとしたりしないためのもの。
  signal = {id, edge, s, dir, routes: [{stop, clear: [[線路, 始め, 終わり], ...], set: [[節点, 側, 線路], ...]}, ...]}
列車は、先の信号に近づくと、上から順に「自分の停車・通過に合い、clear にほかの列車がいない」進路を選んで開き、set のとおり分岐器を切り替える。
"""
import numpy as np

from builder import CENTER, S0, UENO
from line import edge_at


class Ops:
    def __init__(self, B, net):
        self.B, self.net, self.L = B, net, B.lines
        self.st = {}

    def at(self, k, s, d=0.0):
        """下り線の距離 s・横の位置 d の真横の、線 k の距離。"""
        return self.L[k].near(*self.B.pt(s, d))[0]

    def clear(self, k, a, b):
        """線 k の a〜b（線の距離）を、線路ごとの範囲にする。"""
        a, b = sorted((max(a, 0.0), min(b, self.L[k].L)))
        return [[e, round(max(a, p) - p, 1), round(min(b, q) - p, 1)] for p, q, e in self.L[k].edges if q > a + .01 and p < b - .01]

    def sw(self, k, name, side, to, last=False):
        """線 k の印 name の節点を、side 側の線 to へ向ける。to が k なら直進。"""
        l = self.L[k]
        n = l.ids[name]
        if to == k:
            s = l.marks[name]
            e = next(e for p, q, e in l.edges if abs((p if side > 0 else q) - s) < 1e-6)
        else:
            e = self.L[to].edges[-1 if last else 0][2]
        return [n, side, e]

    def throw(self, *a, **k):
        n, side, e = self.sw(*a, **k)
        self.net.nodes[n]["sw"][str(side)] = e

    def signal(self, k, s, d, routes):
        """線 k の距離 s に、d の向きの列車への信号を置く。"""
        e, u = edge_at(self.L[k], s)
        self.net.signals.append(dict(id=self.net._id("g"), edge=e, s=round(u, 1), dir=d, routes=routes))

    def station(self, k, s, name, length, side, d=0.0, **o):
        """s: 下り線の距離、または (x, z)。side: 線路の向きから見たホームの側。"""
        l = self.L[k]
        u = self.at(k, s, d) if np.isscalar(s) else l.near(*s)[0]
        e, v = edge_at(l, u)
        i = self.net._id("s")
        self.net.stations.append(dict(id=i, edge=e, s=round(v, 2), len=length, side=side, name=name, **o))
        self.st[f"{name} {k}"] = (e, round(v, 2))
        return u

    def way(self, name, k, side_line, n, d, c, half=235.0, dep=600.0):
        """相対式・島式の駅の、片方向の信号。k: 本線、side_line: 副本線、n: 分岐器の印の頭、d: 進む向き。"""
        a, b = (n + "a", n + "b") if d > 0 else (n + "b", n + "a")
        M, L = self.L[k], self.L[side_line]
        sa, sb = M.marks[a], M.marks[b]
        stop = dict(stop=name, clear=self.clear(side_line, 0, L.L), set=[self.sw(k, a, d, side_line, last=d < 0)])
        go = dict(clear=self.clear(k, sa, sb), set=[self.sw(k, a, d, k)])
        self.throw(k, a, d, side_line, last=d < 0)
        self.signal(k, sa - d * 150, d, [stop, go])
        self.signal(side_line, c + d * half, d, [dict(clear=self.clear(k, sa + d * 5, sb + d * dep), set=[])])


def operate(B, net):
    O = Ops(B, net)
    L = B.lines
    # ---- 途中の駅 ----
    for name, k, l, n, d, side in (("本庄早稲田", "D", "H1", "本庄早稲田 H1", 1, -1), ("本庄早稲田", "U", "H2", "本庄早稲田 H2", -1, 1), ("熊谷", "D", "K1", "熊谷 K1", 1, -1), ("熊谷", "U", "K2", "熊谷 K2", -1, 1),
                                   ("上毛高原", "D", "J1", "上毛高原 J1", 1, -1), ("上毛高原", "U", "J2", "上毛高原 J2", -1, 1), ("長岡", "D", "N1", "長岡 N1", 1, -1), ("長岡", "U", "N2", "長岡 N2", -1, 1),
                                   ("燕三条", "D", "T1", "燕三条 T1", 1, -1), ("燕三条", "U", "T2", "燕三条 T2", -1, 1)):
        u = O.station(l, CENTER[name], name, 410, side, own=True)
        O.way(name, k, l, n, d, u)
    O.station("K3", CENTER["熊谷"], "熊谷", 410, -1, d=22.0, own=True), O.station("T3", CENTER["燕三条"], "燕三条", 300, -1, d=20.0, own=True)
    # 高崎。下りは 12番線（A1）、上りは渡り線から 13番線（B1）
    c = CENTER["高崎"]
    u = O.station("A1", c, "高崎", 410, -1, own=True)
    O.station("A0", c, "高崎", 410, 1, d=-18, own=True), O.station("B0", c, "高崎", 410, -1, d=22, own=True)
    O.way("高崎", "D", "A1", "高崎 A1", 1, u)
    v = O.station("B1", c, "高崎", 410, 1, d=8.8, own=True)
    U, B1, t2 = L["U"], L["B1"], L["t2"]
    sb, sa = U.marks["高崎 t2b"], U.marks["高崎 13番線・北陸上りa"]
    on = O.sw("U", "高崎 t2b", -1, "t2", last=True)
    O.net.nodes[on[0]]["sw"]["-1"] = on[2]
    O.signal("U", sb + 150, -1, [dict(stop="高崎", clear=O.clear("t2", 0, t2.L) + O.clear("B1", 0, B1.marks["高崎 t2a"]), set=[on]),
                                 dict(clear=O.clear("U", sa, sb), set=[O.sw("U", "高崎 t2b", -1, "U")])])
    O.signal("B1", v - 235, -1, [dict(clear=O.clear("U", sa - 600, sb - 5), set=[])])
    # 越後湯沢・浦佐
    P = 29720
    for name, k, l, n, d, side, s in (("越後湯沢", "D", "W1", "12番線", 1, -1, -34), ("越後湯沢", "U", "E1", "13番線", -1, 1, -34), ("浦佐", "D", "Wu", "浦佐 11番線", 1, -1, P), ("浦佐", "U", "Eu", "浦佐 12番線", -1, 1, P)):
        u = O.station(l, s, name, 420, side, own=True)
        O.way(name, k, l, n, d, u)
    O.station("G1", -34, "越後湯沢", 420, 1, d=-17, own=True), O.station("G2", -34, "越後湯沢", 420, -1, d=22, own=True)
    O.station("G1", (-888, -1601), "ガーラ湯沢", 300, 1, own=True, turn=1), O.station("G2", (-888, -1601), "ガーラ湯沢", 300, -1, own=True, turn=1)
    tokyo(O), ueno(O), omiya(O), niigata(O)
    # 上越線
    local = [("石打", (-493, -5916), 90), ("塩沢", (3417, -11725), 120), ("六日町", (5864, -14580), 150)]
    O.station("Dn", (14, -28), "越後湯沢", 150, 1, own=True), O.station("n2", (22, -28), "越後湯沢", 150, -1, own=True)
    O.station("n3", (28, -36), "越後湯沢", 140, 1, own=True), O.station("Un", (10, -72), "越後湯沢", 140, -1, own=True)
    for name, p, n in local:
        O.station("Dn", p, name, n, -1), O.station("Un", p, name, n, 1)
    O.station("Dn", (9990, -25705), "浦佐", 170, -1), O.station("Un", (10010, -25705), "浦佐", 170, 1)
    return trains(O)


def tokyo(O):
    """東京。上りの列車は 21・23・20・22番線のどれかに着き、そのホームで折り返す。20〜22番線へは、駅の北の渡り線で下り線に移ってから入る。"""
    c, L = CENTER["東京"], O.L
    for k, d, side in (("T20", -20, 1), ("T21", -4.6, -1), ("D", 0, 1), ("Ut", 17.4, -1)):
        O.st[k] = O.station(k, c, "東京", 410, side, d=d, own=True, turn=-1)
    m = lambda k, n: L[k].marks[f"東京 {n}"]
    U, D, T20, T21 = (L[k] for k in ("Ut", "D", "T20", "T21"))
    far, j21, j20, c1, c2 = m("Ut", "c1b") + 160, m("D", "21番線b"), m("T21", "20番線b"), m("D", "c1a"), m("D", "c2b")
    sx = O.clear("c1", 0, 999) + O.clear("c2", 0, 999)
    over = sx + O.clear("Ut", m("Ut", "c1b"), far - 5)
    turn = O.sw("Ut", "東京 c1b", -1, "c1", last=True)
    to21, to22 = O.sw("D", "東京 21番線b", -1, "T21", last=True), O.sw("D", "東京 21番線b", -1, "D")
    O.signal("Ut", far, -1, [
        dict(stop="東京", clear=over + O.clear("D", j21, c1) + O.clear("T21", 0, T21.L), set=[turn, to21, O.sw("T21", "東京 20番線b", -1, "T21")]),
        dict(stop="東京", clear=sx + O.clear("Ut", 0, far - 5), set=[O.sw("Ut", "東京 c1b", -1, "Ut")]),
        dict(stop="東京", clear=over + O.clear("D", j21, c1) + O.clear("T21", j20, T21.L) + O.clear("T20", 0, T20.L), set=[turn, to21, O.sw("T21", "東京 20番線b", -1, "T20", last=True)]),
        dict(stop="東京", clear=over + O.clear("D", 0, c1), set=[turn, to22])])
    go = O.sw("D", "東京 c1a", 1, "D")
    out = O.clear("D", j21 - 5, c2 + 700) + O.clear("c1", 0, 999)
    O.signal("T20", O.st["T20"] + 235, 1, [dict(clear=out + O.clear("T20", O.st["T20"] + 240, 9999) + O.clear("T21", j20 - 5, 9999), set=[go])])
    O.signal("T21", O.st["T21"] + 235, 1, [dict(clear=out + O.clear("T21", O.st["T21"] + 240, 9999), set=[go])])
    O.signal("D", O.st["D"] + 235, 1, [dict(clear=out + O.clear("D", O.st["D"] + 240, j21), set=[go])])
    O.signal("Ut", O.st["Ut"] + 235, 1, [dict(clear=sx + O.clear("Ut", O.st["Ut"] + 240, m("Ut", "c2a")) + O.clear("D", c2 - 5, c2 + 700), set=[O.sw("Ut", "東京 c2a", 1, "c2")])])
    O.throw("D", "東京 c1a", 1, "D"), O.throw("Ut", "東京 c2a", 1, "c2"), O.throw("Ut", "東京 c1b", -1, "c1", last=True)
    O.throw("D", "東京 21番線b", -1, "T21", last=True), O.throw("T21", "東京 20番線b", -1, "T21"), O.throw("D", "東京 c2b", -1, "D")


def ueno(O):
    """上野。上越新幹線は外側の 19・22番線に入り、ふさがっていれば内側の 20・21番線（本線）に着く。"""
    L = O.L
    for M, S, d, dm, ds, side in (("D", "L19", 1, 0, -15.2, 1), ("Ut", "L22", -1, 7.2, 21.2, -1)):
        n = f"上野 {'19' if d > 0 else '22'}番線"
        O.st[M + "u"], O.st[S] = O.station(M, UENO, "上野", 410, -side, d=dm, own=True), O.station(S, UENO, "上野", 410, side, d=ds, own=True)
        a, b = (n + "a", n + "b") if d > 0 else (n + "b", n + "a")
        sa, sb, cm, cs = L[M].marks[a], L[M].marks[b], O.st[M + "u"], O.st[S]
        main = O.sw(M, a, d, M)
        O.signal(M, sa - d * 160, d, [dict(stop="上野", clear=O.clear(S, 0, L[S].L), set=[O.sw(M, a, d, S, last=d < 0)]),
                                      dict(stop="上野", clear=O.clear(M, sa, cm + d * 215), set=[main]), dict(clear=O.clear(M, sa, sb), set=[main])])
        out = O.clear(M, cm + d * 240, sb + d * 600)
        O.signal(S, cs + d * 235, d, [dict(clear=out, set=[])])
        O.signal(M, cm + d * 235, d, [dict(clear=out + O.clear(S, cs + d * 240, L[S].L if d > 0 else 0), set=[])])
        O.throw(M, a, d, S, last=d < 0), O.throw(M, b, -d, M)
    for k, q in (("D", "上野 v1a"), ("Ut", "上野 v2a"), ("D", "上野北 v3a"), ("Ut", "上野北 v4a")):
        O.throw(k, q, 1, k)
    for k, q in (("Ut", "上野 v1b"), ("D", "上野 v2b"), ("Ut", "上野北 v3b"), ("D", "上野北 v4b")):
        O.throw(k, q, -1, k)


def omiya(O):
    """大宮。上りの列車は 13番線（Us）、ふさがっていれば 15番線（M4）に着く。下りの列車は 17番線（D）。16番線（LD）は、駅の南の引上線で折り返す列車が使う。"""
    c, L = CENTER["大宮"], O.L
    for k, d, side in (("D", 0, 1), ("KD", 10.7, -1), ("LD", 17.0, 1), ("M4", 31.1, -1), ("KU", 35.6, 1), ("Us", 51.1, -1)):
        O.st[k if k != "D" else "Do"] = O.station(k, c, "大宮", 410, side, d=d, own=True)
    Us, KU, KD, LD, M4, D = (L[k] for k in ("Us", "KU", "KD", "LD", "M4", "D"))
    m = lambda k, n: L[k].marks[f"大宮 {n}"]
    far = O.at("Us", c + 900, 14)
    O.signal("Us", far, -1, [
        dict(stop="大宮", clear=O.clear("Us", O.st["Us"] - 260, far - 5), set=[O.sw("Us", "大宮 渡り線 o8a", 1, "Us"), O.sw("Us", "大宮 渡り線 o7b", -1, "Us"), O.sw("Us", "大宮 渡り線 o3b", -1, "Us")]),
        dict(stop="大宮", clear=O.clear("Us", m("Us", "渡り線 o3b"), far - 5) + O.clear("o3", 0, 999) + O.clear("KU", m("KU", "15番線a"), m("KU", "渡り線 o3a")) + O.clear("M4", O.st["M4"] - 260, 9999),
             set=[O.sw("Us", "大宮 渡り線 o7b", -1, "Us"), O.sw("Us", "大宮 渡り線 o3b", -1, "o3", last=True), O.sw("KU", "大宮 15番線b", -1, "M4", last=True)])])
    # 上りの出発（東京へ）
    lead = m("Us", "16番線a")
    north = O.sw("Us", "大宮 16番線a", 1, "LD")
    O.signal("Us", O.st["Us"] - 235, -1, [dict(clear=O.clear("Us", 0, O.st["Us"] - 235), set=[])])
    O.signal("M4", O.st["M4"] - 235, -1, [dict(clear=O.clear("M4", 0, O.st["M4"] - 235) + O.clear("KU", 0, m("KU", "15番線a")) + O.clear("Us", 0, m("Us", "14番線・東北上りa")), set=[])])
    O.signal("Us", lead - 60, 1, [dict(stop="大宮", clear=O.clear("LD", 0, O.st["LD"] + 260), set=[north])])
    # 下りの出発
    a, b = m("KD", "渡り線 o2a"), m("D", "渡り線 o2b")
    ahead = O.clear("o2", 0, 999) + O.clear("D", b, b + 900)
    O.signal("LD", O.st["LD"] + 235, 1, [dict(clear=O.clear("LD", O.st["LD"] + 240, 9999) + O.clear("KD", m("KD", "16番線b"), a) + ahead, set=[O.sw("KD", "大宮 渡り線 o2a", 1, "o2"), O.sw("D", "大宮 渡り線 o5a", 1, "D")])])
    O.signal("D", O.st["Do"] + 235, 1, [dict(clear=ahead + O.clear("D", O.st["Do"] + 240, b), set=[O.sw("D", "大宮 渡り線 o1a", 1, "D"), O.sw("D", "大宮 渡り線 o5a", 1, "D")])])
    for k, n in (("D", "17番線・東北下り"), ("D", "渡り線 o1"), ("D", "渡り線 o5"), ("KD", "17番線と引上線"), ("KD", "渡り線 o6"), ("Us", "14番線・東北上り"), ("KU", "15番線"), ("KU", "渡り線 o3"), ("KU", "渡り線 o7")):
        O.throw(k, f"大宮 {n}a", 1, k)
    for k, n in (("Us", "渡り線 o3"), ("Us", "渡り線 o7"), ("KU", "渡り線 o4"), ("KU", "渡り線 o8"), ("KU", "15番線"), ("KD", "渡り線 o1"), ("KD", "渡り線 o5"), ("KD", "16番線"), ("D", "渡り線 o2"), ("D", "渡り線 o6")):
        O.throw(k, f"大宮 {n}b", -1, k)
    O.throw("Us", "大宮 16番線a", 1, "LD"), O.throw("KD", "大宮 渡り線 o2a", 1, "o2")


def niigata(O):
    """新潟。下りの列車は 11番線か 12番線に着き、そのホームで折り返して、駅の南の渡り線から上り線に入る。"""
    c, L = CENTER["新潟"], O.L
    for k, d, side in (("I1", -11.1, 1), ("D", 0, -1), ("U", 4.3, 1), ("I4", 17.0, -1)):
        O.st[k] = O.station(k, c, "新潟", 410, side, d=d, own=True, turn=1)
    m = lambda k, n: L[k].marks[f"新潟 {n}"]
    far, sw = O.at("D", c - 1000), m("D", "I1a")
    thr = O.clear("D", far + 5, sw)
    go = O.sw("D", "新潟 g1a", 1, "D")
    O.signal("D", far, 1, [dict(stop="新潟", clear=thr + O.clear("I1", 0, O.st["I1"] + 215), set=[go, O.sw("D", "新潟 I1a", 1, "I1")]),
                           dict(stop="新潟", clear=thr + O.clear("D", sw, O.st["D"] + 215), set=[go, O.sw("D", "新潟 I1a", 1, "D")])])
    out = dict(clear=O.clear("D", m("D", "g2b") - 5, sw) + O.clear("g2", 0, 999) + O.clear("U", m("U", "g2a") - 700, m("U", "g2a")), set=[O.sw("D", "新潟 g2b", -1, "g2", last=True)])
    O.signal("I1", O.st["I1"] - 235, -1, [out])
    O.signal("D", O.st["D"] - 235, -1, [dict(clear=out["clear"] + O.clear("D", sw, O.st["D"] - 235), set=out["set"])])
    for k in ("U", "I4"):
        O.signal(k, O.st[k] - 235, -1, [dict(clear=O.clear("U", m("U", "g2a") - 700, m("U", "I4a")), set=[O.sw("U", "新潟 g1b", -1, "U")])])
    O.throw("U", "新潟 g2a", 1, "U"), O.throw("U", "新潟 I4a", 1, "U"), O.throw("D", "新潟 g1a", 1, "D")


def trains(O):
    """はじめの列車。とき = 途中の一部の駅を通過、たにがわ・各駅停車のとき = すべて停車。
    E1 系・E4 系の「Max」は、表示するときに vehicles.js の prefix が付ける。"""
    B = O.B
    fast = ["熊谷", "本庄早稲田", "上毛高原"]
    mid = ["本庄早稲田", "上毛高原"]
    out = []

    def run(k, p, d, name, units=8, variant="toki", skip=(), model="e4", **o):
        if isinstance(p, str):
            e, s = O.st[p]
        else:
            e, s = edge_at(O.L[k], (O.at(k, p, 4.3 if k in ("U", "Ut") else 0)))
        out.append(dict(model=model, variant=variant, units=units, edge=e, s=round(s, 2), dir=d, auto=True, shuttle=True, service=name, **({"pass": list(skip)} if skip else {}), **o))

    J = dict(model="e2", variant="j", units=10)
    run("T21", "東京 T21", 1, "とき")
    run("D", -118500, 1, "とき", 16, skip=fast)
    run("D", -77500, 1, "たにがわ", model="e2", variant="n")
    run("D", -30200, 1, "とき", skip=mid, **J)
    run("W1", "越後湯沢 W1", 1, "とき")
    run("D", 58200, 1, "とき", 16, "yamabuki", skip=fast)
    run("I1", "新潟 I1", -1, "とき", **J)
    run("U", 89800, -1, "とき", skip=mid, **J)
    run("Eu", "浦佐 Eu", -1, "とき")
    run("U", -28800, -1, "とき", 16, skip=fast)
    run("U", -71800, -1, "たにがわ", variant="yamabuki")
    run("U", -110200, -1, "とき", **J)
    south = [dict(k="L19", p="上野 L19", d=1, name="たにがわ", model="e2", variant="n"), dict(k="Ut", p=-164000, d=-1, name="とき"), dict(k="D", p=-157800, d=1, name="とき", units=16, variant="yamabuki", skip=fast)]
    e, s = O.st["ガーラ湯沢 G2"]
    out.append(dict(model="e4", variant="yamabuki", units=8, edge=e, s=s, dir=-1, auto=False, service="たにがわ"))
    e, s = O.st["越後湯沢 Dn"]
    out.append(dict(model="ec115", variant="niigata2", units=3, edge=e, s=s, dir=1, auto=True, shuttle=True, service="普通"))
    for q in south:
        run(**q)
    # 実際にはこの路線の定期列車に使われていない形式。上の列車の番号（テストで使う）が変わらないよう、最後に足す
    for model, variant, units, k, d in (("e5", "u", 10, "越後湯沢 E1", -1), ("e6", "z", 7, "浦佐 Wu", 1)):
        e, s = O.st[k]
        out.append(dict(model=model, variant=variant, units=units, edge=e, s=round(s, 2), dir=d, auto=True, shuttle=True, service="臨時"))
    e, s = O.st["新潟 D"]
    out.append(dict(model="e1", variant="toki", units=12, edge=e, s=round(s, 2), dir=-1, auto=True, shuttle=True, service="とき"))
    e, s = O.st["新潟 U"]
    s200 = dict(model="s200", variant="f3", units=12, edge=e, s=round(s, 2), dir=-1, auto=True, shuttle=True, service="とき")
    e, s = O.st["六日町 Un"]
    out.append(dict(model="e129", variant="b", units=4, edge=e, s=s, dir=-1, auto=True, shuttle=True, service="普通"))
    out.append(s200)
    return out
