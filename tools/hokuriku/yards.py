"""線を組み立てる（tools/joetsu/builder.py の Build に、北陸新幹線の値を入れて使う）と、駅ごとの配線。

s はすべて、高崎駅の中心を 0 とする下り線の距離（m、敦賀の向きが正）。横の位置は下り線から右へ m。
駅の中心・副本線・渡り線の位置は、survey.py が OpenStreetMap から読んだ値。高崎駅の構内は上越新幹線のデータ（tools/joetsu/layout.py）と同じ値。
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conf         # noqa: E402
import align        # noqa: E402
import fit          # noqa: E402
import plane        # noqa: E402
import vertical     # noqa: E402
import whole        # noqa: E402

whole.table, whole.mainline = plane.table, plane.mainline        # builder.py が読み込むときに使う
import builder      # noqa: E402
from builder import SPACING, Build, lateral, table    # noqa: E402
from line import parallel as line_parallel  # noqa: E402
from line import Line, chain, cut_segs, fit_line, grades, scaled    # noqa: E402

S0, S1 = builder.S0, builder.S1
RAIL = plane.rail()
JOIN = 5800.0                                    # ここから西は、上り線が下り線の 4.3 m 右を通る。東は上越新幹線の上を越えるので離れている
CENTER = {n: float(c) for n, c, _ in vertical.STATIONS}
# 副本線: (駅, 名前, もとの線, 分かれる所, 戻る所, もとの位置, ホームの位置)。距離は駅の中心から
SIDINGS = [("高崎", "A1", "D", -350, 622, 0, -4.4), ("高崎", "A0", "A1", -280, 474, -4.4, -17.9),
           ("軽井沢", "K1", "D", -302, 398, 0, -14.9), ("軽井沢", "K2", "U", -302, 398, SPACING, 18.0),
           ("長野", "N1", "D", -314, 316, 0, -13.2), ("長野", "N2", "U", -314, 316, SPACING, 17.0),
           ("上越妙高", "M1", "D", -368, 332, 0, -13.9), ("上越妙高", "M2", "U", -368, 332, SPACING, 18.4),
           ("富山", "T1", "D", -324, 321, 0, -12.2), ("富山", "T2", "U", -324, 321, SPACING, 17.3),
           ("金沢", "Z1", "D", -333, 332, 0, -12.6), ("金沢", "Z2", "U", -333, 332, SPACING, 17.4),
           ("加賀温泉", "G1", "D", -338, 312, 0, -5.2), ("加賀温泉", "G2", "U", -338, 312, SPACING, 9.5),
           ("越前たけふ", "E1", "D", -311, 299, 0, -5.5), ("越前たけふ", "E2", "U", -311, 299, SPACING, 9.8)]
# 渡り線: (名前, もとの線, 始め, 相手の線, 終わり, 駅)。北向きに分かれて北向きに入る
CROSS = [("kx1", "D", -452, "U", -376, "軽井沢"), ("kx2", "U", -452, "D", -376, "軽井沢"), ("kx3", "D", 865, "U", 941, "軽井沢"), ("kx4", "U", 865, "D", 941, "軽井沢"),
         ("nx1", "D", -471, "U", -396, "長野"), ("nx2", "U", -471, "D", -396, "長野"),
         ("mx1", "D", -493, "U", -418, "上越妙高"), ("mx2", "U", -493, "D", -418, "上越妙高"), ("mx3", "U", 400, "D", 480, "上越妙高"),
         ("hx1", "U", -318, "D", -243, "黒部宇奈月温泉"), ("tx1", "U", -470, "D", -393, "富山"), ("tx2", "D", 333, "U", 410, "富山"),
         ("zx1", "D", -418, "U", -343, "金沢"), ("zx2", "U", -418, "D", -343, "金沢"), ("zx3", "D", 647, "U", 722, "金沢"), ("zx4", "U", 647, "D", 722, "金沢"),
         ("gx1", "D", 385, "U", 461, "加賀温泉"), ("ex1", "D", 758, "U", 834, "越前たけふ"),
         ("rx1", "D", -532, "U", -456, "敦賀"), ("rx2", "U", -532, "D", -456, "敦賀"), ("rx3", "U", 224, "D", 299, "敦賀")]
# ホーム: 駅 → [(始め, 終わり, 左の縁, 右の縁)]。12 両分で約 310 m。高崎は 16 両分
H = 155
FACING = {"安中榛名": (-7.4, 11.8), "佐久平": (-7.6, 11.4), "上田": (-8.5, 12.4), "飯山": (-7.8, 12.0), "糸魚川": (-6.4, 10.8), "黒部宇奈月温泉": (-7.4, 11.6), "新高岡": (-8.2, 12.2), "小松": (-6.4, 10.6), "芦原温泉": (-6.4, 10.6)}
PLATFORM = {"高崎": [(-206, 206, "A0", "A1"), (-206, 206, "B1", "B0")],
            **{n: [(-H, H, a, "D"), (-H, H, "U", b)] for n, (a, b) in FACING.items()},
            **{n: [(-H, H, a, "D"), (-H, H, "U", b)] for n, a, b in (("軽井沢", "K1", "K2"), ("長野", "N1", "N2"), ("上越妙高", "M1", "M2"), ("富山", "T1", "T2"), ("金沢", "Z1", "Z2"))},
            "敦賀": [(-168, 168, "R1", "D"), (-168, 168, "U", "R2")],
            "加賀温泉": [(-H, H, -10.4, "G1"), (-H, H, "G2", 14.9)], "越前たけふ": [(-H, H, -11.0, "E1"), (-H, H, "E2", 15.2)],
            "福井": [(-H, H, "D", "U")]}
SPLIT = 12.9                                     # 福井: 島式ホーム 1 面を上下線がはさむ。上り線の横の位置
ROOF = {"高崎": (-128, 274), **{n: (c - H + 3, c + H - 3) for n, c in CENTER.items() if n not in ("高崎", "敦賀")}, "敦賀": (CENTER["敦賀"] - 166, CENTER["敦賀"] + 166)}
# 線路が 3 本以上並ぶ範囲と、ホームのある範囲。高架橋の幅と架線柱（門形）を、線路の並びから決めて書き出す
_wide = {"高崎": (S0, 6200), "敦賀": (CENTER["敦賀"] - 600, S1), "福井": (CENTER["福井"] - 420, CENTER["福井"] + 420)}
for _n, _, _, _a, _b, *_ in SIDINGS:
    _wide.setdefault(_n, (CENTER[_n] + _a - 180, CENTER[_n] + _b + 180))
ZONE = [_wide.get(n, (c - H - 25, c + H + 25)) for n, c in CENTER.items()]
ZONES = [(S0, 3900.0, 160), (CENTER["敦賀"] - 560, S1, 80)]    # [資] 高崎の北の分岐器（分岐側 160 km/h）まで。敦賀の構内は [推]

def beside(start, segs, d):
    """右へ d の間隔を保つ線形。接線を平行に移し、円曲線の半径を d だけ変え、緩和曲線の長さを移程（接線と円の離れ）が同じになるように決める。
    始点は直線の上にあること。tools/joetsu/line.py の parallel（長さの最小二乗）は、短い曲線の続く所で解がずれるので、こちらを使う。"""
    shift = lambda q: np.array([q[0] - np.sin(q[2]) * d, q[1] + np.cos(q[2]) * d])
    out, at, pos, i = [], start, shift(start), 0
    while i < len(segs):
        if abs(segs[i][1]) < 1e-9 and abs(segs[i][2]) < 1e-9:
            at = tuple(float(v[-1]) for v in align.walk(at, [segs[i]], 1e9)[1:])
            i += 1
            continue
        k = segs[i][2]
        g = segs[i:i + (3 if abs(segs[i + 1][2] - k) < 1e-9 else 2)]                          # 円曲線のない（緩和曲線だけの）曲線もある
        end = tuple(float(v[-1]) for v in align.walk(at, g, 20)[1:])
        a, b = at[2], at[2] + sum((q[1] + q[2]) / 2 * q[0] for q in g)
        ua, ub = np.array([np.cos(a), np.sin(a)]), np.array([np.cos(b), np.sin(b)])
        r = shift(end) - pos
        v = (r[0] * -ub[1] + ub[0] * r[1]) / (ua[0] * -ub[1] + ub[0] * ua[1])
        pi = pos + ua * v
        R, n = 1 / abs(k), 1 / abs(k) - np.sign(k) * d
        T, tot, l = fit.curve(pi, a, b, np.sign(k) / n, g[0][0] * (n / R) ** .5)
        out += [(float(v - T), 0.0, 0.0), (float(l), 0.0, float(np.sign(k) / n)), (float(tot - 2 * l), float(np.sign(k) / n), float(np.sign(k) / n)), (float(l), float(np.sign(k) / n), 0.0)]
        pos, at, i = pi + ub * T, end, i + len(g)
    u = np.array([np.cos(at[2]), np.sin(at[2])])
    out.append((float((shift(at) - pos) @ u), 0.0, 0.0))
    assert min(q[0] for q in out) > -1e-6, min(q[0] for q in out)
    out = [q for q in out if q[0] > 1e-6]
    S, x, z, th = align.walk(start, segs, 50)
    e, _ = align.dist(x - np.sin(th) * d, z + np.cos(th) * d, *align.walk((*shift(start), start[2]), out, 5))
    print(f"上り線: 間隔 {d} m からのずれ 最大 {abs(e).max():.3f} m")
    return out


for _k, _v in dict(JOIN=JOIN, MAIN=dict(kind="slab", speed=260), ZONES=ZONES, CENTER=CENTER, ZONE=ZONE, ROOF=ROOF, PLATFORM=PLATFORM, pvi_all=lambda: [tuple(q) for q in plane.table()["pvi"]]).items():
    setattr(builder, _k, _v)                     # [資] 高崎〜敦賀の最高速度は 260 km/h


class Hokuriku(Build):
    def _osm(self):
        P, _, _ = plane.down()
        D = self.D
        _, at = align.dist(P[:, 0], P[:, 1], D.S, D.X, D.Z, D.T)
        at = np.maximum.accumulate(at) + np.arange(len(at)) * 1e-6
        self.refs = [(at, P, lambda s: s)] * 2

    def _up(self):
        D = self.D
        a = JOIN - S0
        segs, gr = cut_segs(D.segs, a, D.L), cut_segs(D.gr, a, D.L)
        p = D.at(a)
        us = beside((p["x"], p["z"], p["th"]), segs, SPACING)
        p0 = (p["x"] - np.sin(p["th"]) * SPACING, p["z"] + np.cos(p["th"]) * SPACING, p["th"])
        # 縦断は、下り線の同じ地点（真横）と同じ高さになるように、50 m ごとの長さの比で移す
        s = np.unique(np.r_[np.arange(a, D.L, 50.0), D.L])
        x, z, th = (np.interp(s, D.S, v) for v in (D.X, D.Z, D.T))
        W = align.walk(p0, us, 5)
        u = own(W, x - np.sin(th) * SPACING, z + np.cos(th) * SPACING)
        u[0], u[-1] = 0, W[0][-1]
        e = np.r_[0, np.cumsum([q[0] for q in gr])]
        cut = np.unique(np.round(np.r_[e, s - a], 6))
        cut = cut[np.r_[True, np.diff(cut) > .5]]
        cut[-1] = D.L - a
        gu = []
        for v, w in zip(cut[:-1], cut[1:]):
            i = min(int(np.searchsorted(e, (v + w) / 2)) - 1, len(gr) - 1)
            l, g0, g1 = gr[i]
            n = float(np.interp(w, s - a, u) - np.interp(v, s - a, u))
            gu.append((n, *(float((g0 + (g1 - g0) * (q - e[i]) / l) * (w - v) / n) for q in (v, w))))
        self.U = Line(p0, us, merge(gu), p["y"], pair=-1, **builder.MAIN)
        print(f"本線の長さ 下り {D.L:.1f} 上り（{JOIN:.0f} から） {self.U.L:.1f}")
        c = CENTER["福井"]
        s = np.arange(c - 400, c + 400.1, 5.0)
        w = np.minimum(lateral(s - (c - 385), SPLIT - SPACING, .08, 1500)[0], lateral((c + 385) - s, SPLIT - SPACING, .08, 1500)[0])
        self._shift(c - 400, c + 400, s, SPACING + w, "福井 上り線")

    def _shift(self, a, b, s, d, name):
        """上り線の a〜b を、下り線からの横の位置 d(s) を通る線に置き換える。"""
        U = self.U
        sa, sb = self.us(a), self.us(b)
        seg = fit_line(self.offsets((s, d)), self.pose(U, sa), self.pose(U, sb), 20, 2e3, name)
        gr, _ = scaled(U, sa, sb, sum(q[0] for q in seg))
        self.U = Line(U.start, cut_segs(U.segs, 0, sa) + seg + cut_segs(U.segs, sb, U.L), cut_segs(U.gr, 0, sa) + gr + cut_segs(U.gr, sb, U.L), U.y0, **U.opt)


def merge(gr, tol=2e-7):
    """ほとんど同じ勾配の続く区間をまとめる。"""
    out = []
    for L, a, b in gr:
        if out and abs(a - b) < tol and abs(out[-1][1] - out[-1][2]) < tol and abs(out[-1][1] - a) < tol:
            q = out[-1]
            g = (q[0] * q[1] + L * a) / (q[0] + L)
            out[-1] = (q[0] + L, g, g)
        else:
            out.append((L, a, b))
    return out


def like(B, line):
    """副本線の構造物: 下り線の同じ地点と同じ種類（駅のまわりは、架線柱を別に描く）。"""
    t = dict(T="tunnel", B="viaduct", E="earth")
    s = np.arange(0, line.L, 10.0)
    at = [B.D.near(np.interp(q, line.S, line.X), np.interp(q, line.S, line.Z))[0] + S0 for q in s]
    k = [next((t[c] for a, b, c, _ in B.runs if a <= q <= b), "viaduct") for q in at]
    cut = [0] + [i for i in range(1, len(s)) if k[i] != k[i - 1]] + [len(s)]
    return [(float(s[a]) if a else 0.0, float(s[b]) if b < len(s) else line.L, k[a], 1) for a, b in zip(cut, cut[1:])]


def sidings(B):
    for st, k, base, a, b, d0, d1 in SIDINGS:
        c, P, n = CENTER[st], B.lines[base], f"{st} {k}"
        far = abs(d1 - d0)
        phi, R0 = (.095, 420) if k == "A0" else (.085, 500) if far > 8 else (.06, 850)
        B.add(k, B.siding(P, c + a, c + b, d0, d1, n, phi, R0, speed=60 if k == "A0" else 70 if far > 8 else 80), **B.ab(P, n), structure=lambda l: like(B, l))


def cross(B, k, P, a, da, Q, b, db, c, st, speed=60):
    n = f"{st} {k}"
    return B.add(k, B.cross(P, B.pt(c + a, da), Q, B.pt(c + b, db), n, speed), a=(P, n + "a", 1), b=(Q, n + "b", -1), structure=lambda l: like(B, l))


def crossings(B):
    off = dict(D=0, U=SPACING)
    for k, p, a, q, b, st in CROSS:
        cross(B, k, B.lines[p], a, off[p], B.lines[q], b, off[q], CENTER[st], st)


def own(line, x, z):
    """線 line（W = align.walk の結果）の、点に近い所の距離。"""
    return align.dist(np.atleast_1d(x), np.atleast_1d(z), *line)[1]


def joetsu(B):
    """上越新幹線: 高崎から 6 km ほど。上り線（Ju）と、北陸新幹線の下り線から分かれる下り線（Jd）。"""
    D, PV = B.D, B.PV
    J = plane.joetsu()
    x, z, y = J.T
    _, s = align.dist(x, z, D.S, D.X, D.Z, D.T)
    s = s + S0
    fork = 3000.0                                # OSM で、上越下り線と離れはじめる所
    i = int(np.argmin(np.abs(s - fork)))
    th = np.arctan2(np.gradient(z), np.gradient(x))
    q = np.r_[0, np.cumsum(np.hypot(np.diff(x[i:]), np.diff(z[i:])))]
    p = np.array(B.pt(fork, 0)) - [x[i], z[i]]
    o = (-p[0] * np.sin(th[i]) + p[1] * np.cos(th[i])) * np.clip(1 - q / 450, 0, 1) ** 2     # 分かれ目での 2 つの線形のわずかなずれを、450 m かけて消す
    jd = np.c_[x[i:] - np.sin(th[i:]) * o, z[i:] + np.cos(th[i:]) * o]
    end = len(jd) - 60
    jd = jd[:end]
    knee = lambda W, side: [(float(own(W, x[j] - np.sin(th[j]) * side, z[j] + np.cos(th[j]) * side)[0]), float(y[j])) for j in turns(y) if j > i]
    # 下り
    sa = D.mark(fork - S0, "上越下りa")
    st = B.pose(D, sa)
    seg = fit_line(jd, st, (*jd[-1], None), 25, 1e4, "上越下り")
    W = align.walk(st, seg, 10)
    q0 = D.at(sa)
    g, y0 = grades([(0, q0["y"])] + [v for v in knee(W, 0) if 5 < v[0] < W[0][-1] - 5] + [(W[0][-1], yend(W, x, z, y))], 0, W[0][-1])
    B.add("Jd", Line(st, seg, g, y0, kind="slab", speed=240, pair=1), a=(D, "上越下りa", 1), structure=[(0, W[0][-1], "viaduct", 1)])
    # 上り
    p0 = D.at(0)
    first = line_parallel((p0["x"], p0["z"], p0["th"]), cut_segs(D.segs, 0, fork - S0), SPACING)
    st = (p0["x"] - np.sin(p0["th"]) * SPACING, p0["z"] + np.cos(p0["th"]) * SPACING, p0["th"])
    e = [float(v[-1]) for v in align.walk(st, first, 25)[1:]]
    t = np.arctan2(np.gradient(jd[:, 1]), np.gradient(jd[:, 0]))
    ju = np.c_[jd[:, 0] - np.sin(t) * SPACING, jd[:, 1] + np.cos(t) * SPACING]
    segs = first + fit_line(ju, tuple(e), (*ju[-1], None), 25, 1e4, "上越上り")
    W = align.walk(st, segs, 10)
    L = float(W[0][-1])
    pv = [(0.0, PV[0][1])] + [(float(own(W, *B.pt(a, SPACING))[0]), b) for a, b in PV[1:] if a < fork - 100] + [v for v in knee(W, SPACING) if v[0] < L - 5] + [(L, yend(W, x, z, y))]
    g, y0 = grades(pv, 0, L)
    B.add("Ju", Line(st, segs, g, y0, kind="slab", speed=240, pair=-1, structure=[(0, L, "viaduct", 1)]))


def yend(W, x, z, y):
    """線の終点の、上越新幹線のレール面の高さ。"""
    return float(y[int(np.argmin(np.hypot(x - W[1][-1], z - W[2][-1])))])


def turns(y):
    """折れ線の高さの列から、勾配の変わる番号を拾う。"""
    g = np.diff(y)
    k = np.where(np.abs(np.diff(g)) > 2e-3)[0] + 1
    return [int(q[len(q) // 2]) for q in np.split(k, np.where(np.diff(k) > 3)[0] + 1)] if len(k) else []


def takasaki(B):
    """高崎: 島式ホーム 2 面 4 線と通過線。北陸新幹線の上りは、上越新幹線を上でまたいで 13番線（B1）に入る。"""
    D, U, Ju = B.D, B.U, B.lines["Ju"]
    pt = lambda s, d: B.pt(s, d)
    s = np.arange(-350, 940, 4.0)
    o = SPACING + lateral(s + 350, 8.8 - SPACING, .06, 850)[0] + np.interp(s, [560, 930], [0, 1.1])
    tail = chain([170648724, 170648716, 170648728, 190257452, 190257442, 190223345, 190223346, 190257392, 190257393], np.array(pt(964, 10.1)), RAIL)
    a, e = np.array(pt(944, 10.1)), U.at(0)
    tail = B.remap(tail)
    i, j = int(np.argmin(np.hypot(*(tail - a).T))), int(np.argmin(np.hypot(*(tail - [e["x"], e["z"]]).T)))
    xy = np.r_[B.offsets((s, o)), tail[i + 2:j - 8], [[e["x"], e["z"]]]]
    n = "高崎 13番線・北陸上り"
    sa = Ju.mark(Ju.near(*pt(-350, SPACING))[0], n + "a")
    p = B.pose(Ju, sa)
    seg = fit_line(xy, p, (e["x"], e["z"], e["th"]), 25, 1.2e4, n, soft=0, iters=12)
    L = sum(q[0] for q in seg)
    y = table(B.PV, 0)
    # 上越新幹線の上下線（レール面 114〜114.6 m）の上を、3,870〜4,030 m で越える。桁と建築限界で 8.6 m 上
    up = B.beside([(2000, y), (3100, 121.0), (3850, 122.9), (4100, 123.1), (4950, e["y"] - e["g"] * (JOIN - 4950))])(p, seg)
    gr, y0 = grades([(0, Ju.at(sa)["y"])] + up + [(L, e["y"])], 0, L, 8000)
    B1 = B.add("B1", Line(p, seg, gr, y0, kind="slab", turnout=lambda a, b: b < 1400, speed=160, zones=[(0, 1000, 80)]), a=(Ju, n + "a", 1), b=(U, "a", -1), structure=lambda l: [(0, l.L, "viaduct", 1)])
    m = "高崎 14番線"
    B.add("B0", B.siding(B1, -283, 474, 8.8, 22.0, m, .095, 420, speed=60), **B.ab(B1, m), structure=lambda l: [(0, l.L, "viaduct", 1)])
    cross(B, "t1", Ju, -508, SPACING, D, -433, 0, 0, "高崎")
    cross(B, "t2", B1, 530, 8.8, Ju, 622, SPACING, 0, "高崎")
    cross(B, "t3", D, 723, 0, Ju, 823, SPACING, 0, "高崎")
    cross(B, "t4", Ju, 861, SPACING, B1, 964, 10.0, 0, "高崎")
    G1 = B.add("V1", B.spur(B.offsets([(-214, 14.9), (-250, 14.6), (-300, 14.6), (-450, 14.0), (-701, 12.8)]), B.lines["B0"], pt(-214, 14.9), "高崎 留置線 1", [(10, y), (900, y)], pitch=14, lam=6e3), a=(B.lines["B0"], "高崎 留置線 1a", -1), structure=lambda l: [(0, l.L, "viaduct", 1)])
    G2 = B.add("V2", tail_(B, G1, [(-288, 14.6), (-320, 16.8), (-350, 18.7), (-400, 19.0), (-550, 17.9), (-701, 17.2)], "高崎 留置線 2", y), a=(G1, "高崎 留置線 2a", 1), structure=lambda l: [(0, l.L, "viaduct", 1)])
    B.add("V3", tail_(B, G2, [(-358, 18.8), (-385, 21.6), (-415, 23.8), (-450, 23.9), (-701, 23.5)], "高崎 留置線 3", y), a=(G2, "高崎 留置線 3a", 1), structure=lambda l: [(0, l.L, "viaduct", 1)])


def tail_(B, base, tab, name, y, **k):
    """線 base の途中から分かれて、行き止まりになる線。"""
    xy = B.offsets(tab)
    return B.branch(xy, base, tuple(xy[0]), name, [(1, y), (5000, y)], **{**dict(pitch=16, lam=6e3, soft=30, speed=45), **k})


def tsuruga(B):
    """敦賀: 島式ホーム 2 面 4 線。外側の 2 線は、ホームの先で行き止まり（実物は、その先が車両基地へ続く）。"""
    c = CENTER["敦賀"]
    y = table(B.PV, c)
    for k, base, d0, d1, e in (("R1", "D", 0, -13.2, 420), ("R2", "U", SPACING, 17.6, 330)):
        s = np.arange(c - 406, c + e, 4.0)
        o = d0 + lateral(s - (c - 406), d1 - d0, .085, 500)[0]
        n = f"敦賀 {k}"
        P = B.lines[base]
        B.add(k, B.branch(B.offsets((s, o)), P, B.pt(c - 406, d0), n, [(1, y), (5000, y)], pitch=14, lam=6e3, soft=0, speed=70), a=(P, n + "a", 1), structure=lambda l: like(B, l))


def build():
    B = Hokuriku()
    for f in (joetsu, takasaki, sidings, crossings, tsuruga):
        f(B)
    return B


if __name__ == "__main__":
    build()
