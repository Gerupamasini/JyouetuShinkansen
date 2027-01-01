"""鼻の下のスカートと排雪器 [写真 A・B・G・H の三角測量]。左半分を作る。

  スカート … 裾のすぐ内側から下りる板。ボルト 2 列で留まり、下で外へ大きく反り返って水平な縁（リップ）になる。
             中央の左右はアーチ形に切り上がり、真ん中の細い柱が排雪器の先端へつながる
  排雪器   … リップの下の、内へ凹んだ V 字の板。左右に 4 本ボルトの鋼の板が付き、レール面近くまで下がる
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

import hull
import spec as S
from common import e2
from lib.shapes import UP, box, disc, grid, tube
from lib.soup import Soup, unit

spline = e2("body").spline
X = lambda p: np.asarray(p, float) * [-1, 1, 1] + [S.X_TIP, 0, 0]


def _arc(p):
    return np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]


def _curve(pts, step=.02):
    p = spline(pts, step)
    return p, _arc(p)


class Front:
    """スカートと排雪器の面。横の番目 i は中央から継ぎ目まで、縦の番目 j は上から下"""

    def __init__(self, sh, hem, lite=False):
        n, m_arch, m_curl, m_p, m_m = (36, 17, 5, 15, 10) if lite else (84, 34, 8, 34, 20)        # 横・縦の分割。lite = 軽量版
        L = [_curve(S.LIP["arch"], .012)[0], _curve(S.LIP["edge"], .02)[0][1:], _curve(S.LIP["curl"][:3], .02)[0][1:]]
        lip = np.vstack(L)
        lip[0, 1] = 0.0
        sl = _arc(lip)
        near = lambda q: sl[int(np.argmin(np.linalg.norm(lip - q, axis=1)))]
        k_lip = [0, near(S.LIP["arch"][-1]), near(S.LIP["edge"][-1]), sl[-1]]
        m_ = np.array(S.ROW)                                                 # ボルトの上の列の高さでの平面形。中央で左右がなめらかにつながる
        row = spline(np.vstack([m_[1:4][::-1] * [1, -1], m_]), .015)
        row = row[int(np.argmin(np.abs(row[:, 1]))):]
        row[0, 1] = 0.0
        sr = _arc(row)
        k_row = [0, sr[np.argmin(np.abs(row[:, 1] - .40))], sr[np.argmin(np.abs(row[:, 0] - 1.37))], sr[-1]]
        g = np.unique(np.r_[np.linspace(0, k_lip[1], m_arch), np.linspace(k_lip[1], k_lip[2], int(n * .5)), np.linspace(k_lip[2], k_lip[3], m_curl)])
        at = lambda t, s, p: np.stack([np.interp(t, s, p[:, i]) for i in range(p.shape[1])], 1)
        lipp, t = at(g, sl, lip), np.interp(g, k_lip, k_row)
        r1 = np.c_[at(t, sr, row), np.full(len(t), S.ROW_Z[0])]
        # 下の列: 前へ 54 度の面に沿って出る。横では外へ開く [写真のボルトの位置の差]
        o = unit(np.gradient(row, axis=0))
        o = at(t, sr, np.stack([-o[:, 1], o[:, 0]], 1))                      # 外向き（前、左）
        fl = np.interp(t, [0, k_row[1], k_row[2], k_row[3]], [.050, .048, .024, .020])[:, None]
        r2 = np.c_[r1[:, :2] + o * fl, np.full(len(t), S.ROW_Z[1])]
        # 上の縁: 裾の内側
        h = np.stack([S.X_TIP - sh.pos(hem)[:, 0], sh.pos(hem)[:, 1], sh.pos(hem)[:, 2]], 1)
        hs = _arc(h)
        a = np.arctan2(h[:, 1], 2.6 - h[:, 0])                               # 後ろの 1 点から見た角度でそろえる
        h = at(np.interp(np.arctan2(r1[:, 1], 2.6 - r1[:, 0]), a, hs), hs, h)
        h = h - np.c_[o * .010, np.full(len(o), -.012)]
        # アーチの部分は、板をそのまま切り抜いた縁まで下ろす。外側は、折り目から平らな棚板がリップまで張り出す [写真 H]
        zf = np.interp(g, [0, k_lip[1], .5 * (k_lip[1] + k_lip[2]), k_lip[3]], [.60, .600, .615, .655])
        k = np.maximum(S.ROW_Z[1] - zf, .02)[:, None] / (S.ROW_Z[0] - S.ROW_Z[1])
        f = r2 + (r2 - r1) * k
        w = np.clip((g - k_lip[1]) / .22 + .15, 0, 1)[:, None]               # 0 = アーチ、1 = 棚板
        arch = np.stack([h, r1, r2, r2 + (lipp - r2) * .40 + (r2 - r1) * .12, r2 + (lipp - r2) * .75 + (r2 - r1) * .08, lipp], 1)
        shelf = np.stack([h, r1, r2, f - (f - r2) * .12, f + (lipp - f) * .14, lipp], 1)
        q = arch * (1 - w[..., None]) + shelf * w[..., None]
        self.P = self._profile(q, m_p)
        self.P[0, :, 1] = 0.0
        self.lip, self.r1, self.r2, self.out = lipp, r1, r2, o
        # 排雪器
        low = spline(S.PLOW_LOW, .03)
        low[0, 1] = 0.0
        tail = spline(S.LIP["curl"][2:], .02)[1:]
        lip2 = np.vstack([lipp, tail])
        gl, gb = _arc(lip2), _arc(low)
        kl = [0, k_lip[1], gl[np.argmin(np.linalg.norm(lip2 - np.array(S.LIP["edge"][2]), axis=1))], k_lip[2], gl[-1]]
        kb = [0, *[gb[np.argmin(np.linalg.norm(low - np.array(S.PLOW_LOW[i]), axis=1))] for i in (1, 2, 3)], gb[-1]]
        b = at(np.interp(gl, kl, kb), gb, low)
        # アーチの奥では、平らな V 字の板が開口の裏を通って上へ続く。外側では、上が前へ巻き込んでリップにつながる
        u = gl / k_lip[1]
        kd, kz = np.array(S.KEEL)[::-1, 0], np.array(S.KEEL)[::-1, 2]
        keel = lambda z: np.interp(z, [*kz, 1.0], [*kd, kd[-1] + .02 + .335 * (1.0 - kz[-1])]) + .02 * np.clip((z - kz[-1]) / .02, 0, 1)
        w = hull.step((u - .60) / .85)[:, None]                              # 0 = V 字の板、1 = 巻き込み
        zt = np.interp(u, [0, .70, 1.0], [.745, .745, .665])[:, None]
        zt = np.where((u > 1)[:, None], lip2[:, 2:] + .068 * ((1 - w) / (1 - w[u <= 1].max())) ** 1.5, zt)      # リップに付くまでは、スカートの裏に隠れる
        rows = []
        for v, sx in ((1.0, 0.0), (.82, .40), (.50, 1.03), (.25, 1.02), (0.0, 1.0)):       # 高さの割合と、リップから下端への寄り
            z = b[:, 2:] + (zt - b[:, 2:]) * v
            flat = b[:, :2] + np.c_[keel(z[:, 0]) - keel(b[0, 2]), 0 * z[:, 0]]
            end_ = np.clip((gl[-1] - gl) / .25, .0, 1)[:, None]
            k = sx * end_ + (1 - v) * (1 - end_)
            rows.append(np.c_[flat * (1 - w) + (lip2[:, :2] + (b[:, :2] - lip2[:, :2]) * k) * w, z])
        top, c1, c2, c3, b = rows
        self.M = self._profile(np.stack([top, c1, c2, c3, b], 1), m_m)
        self.M[0, :, 1] = 0.0
        self.low = b

    @staticmethod
    def _profile(q, m):
        """点 (n, k, 3) を通る滑らかな断面を、弧長で等間隔に取り直す"""
        out = []
        for c in q:
            s = np.r_[0, np.cumsum(np.maximum(np.linalg.norm(np.diff(c, axis=0), axis=1), 1e-5) ** .8)]
            f = PchipInterpolator(s, c)(np.linspace(0, s[-1], 160))
            a = _arc(f)
            u = np.linspace(0, a[-1], m)
            out.append(np.stack([np.interp(u, a, f[:, i]) for i in range(3)], 1))
        return np.array(out)


def build(b, soup):
    """b = 先頭車の skin.Builder（左）"""
    sh = b.sh
    col = "blue" if S.NEW else "green14"
    uv = sh.tex(np.array([(.30, .60)]))[0]
    F = Front(sh, b.loops["hem"], b.k > 1)

    def sheet(P, ref, mat, back, taper=0):
        """板 1 枚。taper = 裏の面を表へ寄せる、上からの列の数（上の縁が別の板に付くところ）"""
        s = Soup()
        Q = X(P)
        V = Q.transpose(1, 0, 2)                                             # (縦, 横)。横の番目 0 が中心線
        N = grid(Soup(), V, mat, np.asarray(ref, float))
        N[:, 0, 1] += .0
        g1 = unit(np.cross(V[1:, 1] - V[:-1, 0], V[:-1, 1] - V[1:, 0]))      # 中央の柱の下の方だけ、稜線を立てる
        g1 = np.vstack([g1, g1[-1:]]) * np.sign(g1[:, :1].mean())
        e = np.clip((.66 - V[:, 0, 2]) / .10, 0, 1)[:, None]
        N[:, 0] = unit(unit(N[:, 0]) * (1 - e) + g1 * e)
        i, j = [a.ravel() for a in np.mgrid[0:V.shape[0] - 1, 0:V.shape[1] - 1]]
        for tri in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
            s.add(np.stack([V[i + u, j + w] for u, w in tri], 1), np.stack([N[i + u, j + w] for u, w in tri], 1), None, mat)
        N = N.transpose(1, 0, 2)
        s.T = [np.zeros_like(t) + uv for t in s.T]
        soup.merge(s)
        t = Soup()
        thick = .010 * (np.clip(np.arange(Q.shape[1]) / taper, .05, 1) if taper else np.ones(Q.shape[1]))
        grid(t, Q - N * thick[None, :, None], back, -np.asarray(ref, float))
        soup.merge(t)
        return Q, N
    Q, N = sheet(F.P, (.6, .6, .1), col, col)
    M, K = sheet(F.M, (.6, .6, .1), col, "under_dark", 7)
    edge = lambda A, n, d: soup.quads(A, A - n * .010, d, np.broadcast_to(uv, (len(A), 2)), col)
    edge(Q[:, 0], N[:, 0], UP)
    o = np.c_[-F.out[:, 0], F.out[:, 1], 0 * F.out[:, 0]]
    edge(Q[:, -1], N[:, -1], -UP)                                                                    # リップの小口
    edge(M[:, -1], K[:, -1], -UP)
    soup.quads(M[-1], M[-1] - K[-1] * .010, [-1, 0, 0], None, col)
    tube(soup, M[0] + [.0005, 0, 0], .004, col, 6, False)                                            # 先端の稜線

    # ボルト 2 列、ふたの線、継ぎ目の線
    def on(d, z, y=None):
        """スカートの面の上の点。d（y を渡せば中央から y）と高さ z"""
        i = int(np.argmin(np.abs(F.r1[:, 0] - d))) if y is None else int(np.argmin(np.abs(F.r1[:, 1] - y)))
        j = int(np.argmin(np.abs(F.P[i, :, 2] - z)))
        j = min(max(j, 1), F.P.shape[1] - 2)
        a, c = (j - 1, j) if F.P[i, j, 2] < z else (j, j + 1)
        t = (F.P[i, a, 2] - z) / max(F.P[i, a, 2] - F.P[i, c, 2], 1e-9)
        p = F.P[i, a] * (1 - t) + F.P[i, c] * t
        q = F.P[min(i + 1, len(F.P) - 1), a] * (1 - t) + F.P[min(i + 1, len(F.P) - 1), c] * t
        if y is None and abs(F.r1[i, 0] - d) > 1e-6:                        # 横の間を補う
            i2 = min(max(i + (1 if F.r1[i, 0] < d else -1), 0), len(F.P) - 1)
            w = (d - F.r1[i, 0]) / (F.r1[i2, 0] - F.r1[i, 0]) if i2 != i else 0
            q = F.P[i2, a] * (1 - t) + F.P[i2, c] * t
            p = p + (q - p) * w
        return X(p), N[i, a] * (1 - t) + N[i, c] * t
    for d in S.ROW_BOLT if b.k == 1 else ():
        for z in S.ROW_Z:
            p, n = on(d, z)
            n = unit(n)
            disc(soup, p, n, .020, col, 14, .004)
            disc(soup, p + n * .004, n, .0135, col, 6, .012, .002)

    def line(pts, w=.0030):
        P, V = (np.array(v) for v in zip(*[on(*p) for p in pts]))
        t = unit(np.gradient(P, axis=0))
        s_ = np.cross(V, t)
        soup.quads(P + s_ * w + V * .0012, P - s_ * w + V * .0012, V, None, "gap")
    yl, zl = S.LID
    line([(None, z, yl) for z in np.linspace(.965, zl, 8)])
    line([(None, zl, y) for y in np.linspace(0, yl, 8)])
    line([(d, S.SEAM_Z) for d in np.linspace(.42, 1.69, 50)], .0022)
    # ふたの上の角の黒いゴム [写真 A]
    p, n = on(None, 1.015, .222)
    n = unit(n * [1, 1, 0])
    box(soup, p + [0, 0, .012], [np.cross(UP, n), n, UP], (.030, .016, .026), "rubber", .006)
    _ = (o, tube)
    _plate(F, M, K, soup, col)
    # 下からのぞいたときに車内が見えないように、排雪器の後ろを暗い面でふさぐ
    j = int(F.M.shape[1] * .45)
    E = F.M[::3, j].copy()
    E[:, 1] = np.maximum(E[:, 1] - .01, 0)
    E = X(E[E[:, 0] < 1.86])                                 # 台車の空間の前の壁（fittings.wells）まで
    soup.quads(E * [1, 0, 1], E, -UP, None, "under_dark")
    return F


def _plate(F, M, K, soup, col):
    """排雪器の左右に付く板: 塗装した当て板に 4 本のボルト、その下の鋼の板"""
    (d0, y0), (d1, y1), zt, zb = S.PLATE
    t = unit(np.array([-(d1 - d0), y1 - y0, 0.0]))
    n = np.array([t[1], -t[0], 0.0])
    n = n * np.sign(n[0])
    def face(y, z=.30):
        """排雪器の面の、左右の位置 y・高さ z の d"""
        row = np.array([[np.interp(-z, -r[:, 2], r[:, k]) for k in (1, 0)] for r in F.M])
        k = int(np.argmax(np.diff(row[:, 0]) <= 0)) or len(row)
        return np.interp(y, row[:k, 0], row[:k, 1])
    a, c = (X((min(face(y, z) for z in (.22, .36)), y, 0)) + n * .010 for y in (y0, y1))
    t = unit(c - a)
    n = np.array([t[1], -t[0], 0.0]) * np.sign(t[1])
    slab = lambda p, q, z0, z1, w, mat: [soup.quads(np.array([p + [0, 0, z0], q + [0, 0, z0]]), np.array([p + [0, 0, z1], q + [0, 0, z1]]), n, None, mat),
                                        soup.quads(np.array([p + [0, 0, z0], q + [0, 0, z0]]) - n * w, np.array([p + [0, 0, z1], q + [0, 0, z1]]) - n * w, -n, None, mat),
                                        soup.quads(np.array([p + [0, 0, z0], q + [0, 0, z0]]), np.array([p + [0, 0, z0], q + [0, 0, z0]]) - n * w, -UP, None, mat),
                                        soup.quads(np.array([p + [0, 0, z1], q + [0, 0, z1]]), np.array([p + [0, 0, z1], q + [0, 0, z1]]) - n * w, UP, None, mat),
                                        *[soup.quads(np.array([e + [0, 0, z0], e + [0, 0, z1]]), np.array([e + [0, 0, z0], e + [0, 0, z1]]) - n * w, s, None, mat) for e, s in ((p, -t), (q, t))]]
    slab(a, c, .205, zt, .040, col)
    slab(a - n * .010 + t * .005, c - n * .010 - t * .005, zb, .24, .024, "steel_dark")
    L = np.linalg.norm(c - a)
    for u in np.linspace(.065, L - .065, 4):
        p = a + t * u + [0, 0, S.PLATE_BOLT_Z]
        disc(soup, p, n, .027, "bolt", 16, .006)
        disc(soup, p + n * .006, n, .020, "bolt", 6, .016, .002)


_ = hull
