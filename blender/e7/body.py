"""車体の外板: 塗り分け、継ぎ目、扉、窓、前面の黒いガラス、前照灯の穴、台車の開口、カバーの下縁。

曲面 (surf.Shell) の上に、すべての境目を線として引いてから三角形に分ける。塗り分けも
窓も継ぎ目も三角形の辺になるので、どれだけ近づいてもぼやけない。
窓や吸気口は左右で違うので、Builder は片側ずつ作る。どちらも左半分の座標で作り、右側は鏡像にする。
"""
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

import hull
import lines
import spec as S
from lib.soup import Patch, Soup, inside, resample, round_corners, rrect, unit
from surf import QE, SMEAN, Shell

SCREENS = ("led", "led_small")
GLASS = ("glass_side", "glass_cab", "glass_lamp") + SCREENS
LINES = lines.load()


def curve(typ, n=160):
    return np.stack(lines.curve(LINES, typ, np.linspace(0, 1, n)), 1)


def corner(P, deg=25.):
    """多角形の頂点のうち、折れ目の大きいもの"""
    a, b = unit(P - np.roll(P, 1, 0)), unit(np.roll(P, -1, 0) - P)
    return (a * b).sum(1) < np.cos(np.radians(deg))


def spline(pts, step, closed=False):
    """点を通る滑らかな曲線を、等間隔 step の点列にする"""
    p = np.asarray(pts, float)
    if closed:
        p = np.vstack([p, p[:1]])
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1) ** .7)])
    f = CubicSpline(t, p, bc_type="periodic" if closed else "natural")
    q = f(np.linspace(0, t[-1], 60 * len(p)))
    a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    n = max(3, int(np.ceil(a[-1] / step)))
    g = np.linspace(0, a[-1], n + 1)
    out = np.stack([np.interp(g, a, q[:, i]) for i in range(p.shape[1])], 1)
    return out[:-1] if closed else out


def loop_of(pieces, r, step=.04, deg=30.):
    """滑らかな曲線を角でつないだ閉曲線。角は半径 r で丸める"""
    p = np.vstack([spline(q, step) if len(q) > 2 else np.asarray(q, float) for q in pieces])
    p = p[np.linalg.norm(p - np.roll(p, 1, 0), axis=1) > 1e-3]
    p = round_corners(p, np.where(corner(p, deg), r, 1e-4), 5)
    return p[np.linalg.norm(p - np.roll(p, 1, 0), axis=1) > 2e-4]


def grid_d(k):
    """格子の t の刻み。断面が変わる先頭部だけ細かくする"""
    if not S.HEAD:
        return np.linspace(S.D0, S.D_END, int(44 / k) + 1)
    rear = np.linspace(hull.END, S.D_END, int((S.D_END - hull.END) / .55 / k) + 1)
    return np.concatenate([np.linspace(0, 1, int(34 / k) + 1)[:-1] ** 2 * .6, np.arange(.6, hull.END - .02, .045 * k), rear])


def grid_q(sh, k, sag=.0005):
    """格子の q の刻み。ふだんは 4.5 cm おき、稜線・折れ線・裾の丸みでは、面が曲面から sag 以上離れない細かさにする"""
    need = 0
    for t in ((.35, 1.0, 2.2, 4.0, 7.0, 15.0) if S.HEAD else (15.0,)):
        i = min(int(np.searchsorted(sh.d, t)), len(sh.d) - 1)
        s, n = sh.s[i], sh.N[i]
        ds = np.maximum(np.diff(s), 1e-5)
        bend = np.arccos(np.clip((n[1:] * n[:-1]).sum(1), -1, 1)) / ds
        bend = np.convolve(np.pad(bend, 3, "edge"), np.ones(7) / 7, "valid")
        if t < 6:
            bend[sh.n1:] = 0
        need = np.maximum(need, np.maximum(1 / .0455, np.sqrt(bend / (8 * sag))) / k * ds)
    c = np.concatenate([[0], np.cumsum(need)])
    return np.interp(np.linspace(0, c[-1], int(np.ceil(c[-1])) + 1), c, sh.q)


class Builder:
    def __init__(self, side="L", k=1.0, shell=None):
        """選ばれている車両の片側。side = その車両自身の左 L・右 R。
        k = 曲面の格子の粗さ（1 = 詳細版、2 = 軽量版）。塗り分けや窓の線の細かさは変わらない"""
        self.sh = sh = shell or Shell()
        self.side, self.S, self.k = side, S.SIDES[side], k
        self.df = grid_d(k)
        us = np.unique(np.round(sh.uv(np.stack([self.df, self.df * 0], 1))[:, 0], 7))
        vs = grid_q(sh, k) * SMEAN
        self.patch = Patch(us, vs, .010 * k, float(sh.uv(np.array([[hull.END, 0.0]]))[0, 0]) if S.HEAD else us[0])      # 断面が一定の所は、横の格子線を必ず辺にする
        self.umin, self.umax = us[0], us[-1]
        self.regions, self.ln, self.edges = [], {}, []
        self.skin, self.glass = Soup(), Soup()
        self.loops, self.wells = {}, []

    # ---- 下請け -----------------------------------------------------------------
    def clip(self, uv):
        uv = np.array(uv, float)
        uv[:, 0], uv[:, 1] = np.clip(uv[:, 0], self.umin, self.umax), np.clip(uv[:, 1], 0, SMEAN * QE)
        for e in (self.umin, self.umax):                      # 端で終わる線は、丸めの誤差なしに端に乗せる（細い三角形ができないように）
            uv[np.abs(uv[:, 0] - e) < 1e-5, 0] = e
        return uv

    def border(self, pt, closed=True):
        uv = self.clip(self.sh.uv(pt))
        self.patch.line(uv, closed)
        return uv

    def region(self, pt, what, closed=True):
        """境目を引き、内側の扱いを決める: "void" = 穴、("mat", 名前, 深さ)、("paint", 深さ)"""
        self.regions.append((self.border(pt, closed), what))

    def groove(self, pt, w=.005, depth=.010, mat="gap", closed=False, ends=None):
        """線に沿った溝（継ぎ目）"""
        sh = self.sh
        a, b = sh.shift(pt, w / 2, closed), sh.shift(pt, -w / 2, closed)
        if ends:                              # 中心線や下端で終わる線は、端をきっちりそこに乗せる
            for i, e in zip((0, -1), ends):
                if e is not None:
                    a[i, 1] = b[i, 1] = e
        if closed:
            self.region(b, "void")
            self.region(a, "keep")
        else:
            self.region(np.vstack([a, b[::-1]]), "void")
        sh.wall(self.skin, a, b, 0, -depth, mat, closed)
        sh.wall(self.skin, b, a, 0, -depth, mat, closed)
        sh.ring(self.skin, a, b, -depth, mat, closed)

    def strip(self, pt, w, mat, closed=False, depth=0.0, ends=None):
        """線に沿った、段のない細い帯"""
        a, b = self.sh.shift(pt, w / 2, closed), self.sh.shift(pt, -w / 2, closed)
        if ends:
            for i, e in zip((0, -1), ends):
                if e is not None:
                    a[i, 1] = b[i, 1] = e
        self.region(np.vstack([a, a[:1], b[:1], b[:0:-1]]) if closed else np.vstack([a, b[::-1]]), ("mat", mat, depth))

    def pane(self, loop, gmat, frame=.014, depth=.016, fmat="gasket", reveal=.09, rmat="reveal", lip=.002):
        """ゴム（または金属）の枠つきの窓。loop は (t, q)"""
        sh = self.sh
        a, b, c = loop, sh.shift(loop, frame), sh.shift(loop, frame + .004)
        self.region(a, "void")
        self.region(b, ("mat", gmat, depth))
        sh.wall(self.skin, a, b, 0, -lip, fmat)
        sh.ring(self.skin, a, b, -lip, fmat)
        sh.wall(self.skin, b, c, -lip, -depth - .002, fmat)
        if reveal:
            sh.wall(self.skin, b, c, -depth - .004, -reveal, rmat)

    def box_hole(self, loop, depth, mat="under_dark", floor=None):
        """くぼみ（穴）"""
        sh = self.sh
        self.region(loop, "void")
        sh.wall(self.skin, loop, sh.shift(loop, .004), 0, -depth, mat)
        self.fill(self.skin, sh.pos(loop, -depth), sh.nor(loop).mean(0), floor or mat)

    @staticmethod
    def fill(soup, P, n, mat):
        soup.polygon(P, np.broadcast_to(unit(n), P.shape)[0], None, mat)

    def rr(self, x0, x1, z0, z1, r, n=6, step=.10):
        return self.sh.side(resample(rrect(x0, x1, z0, z1, r, n), step, True))

    def slot(self, x0, x1, z0, z1, depth, mat="gap"):
        """長い溝。奥の面も曲面に沿わせる"""
        d = self.rows(x0, x1)
        a, b = (self.sh.side(np.stack([d, np.full(len(d), z)], 1)) for z in (z1, z0))
        self.region(np.vstack([a, b[::-1]]), "void")
        for p, q in ((a, b), (b, a)):
            self.sh.wall(self.skin, p, q, 0, -depth, mat, False)
        self.sh.ring(self.skin, a, b, -depth, mat, False)

    def rows(self, d0, d1):
        """d0〜d1 の点列。格子と同じ細かさにする"""
        g = self.df[(self.df > d0 + .02) & (self.df < d1 - .02)]
        return np.concatenate([[d0], g, [d1]])

    # ---- 塗り分け ------------------------------------------------------------------
    def paint_lines(self):
        """色の境目の線をすべて引く。self.ln = {名前: (u, v) の点列}。u について 1 価"""
        sh = self.sh
        e = S.D_END
        q = lambda z: float(sh.side([(15.0 if S.HEAD else 12.0, z)])[0, 1])
        U2_Q = q(3.268)
        flat = lambda v, a=S.D0: np.stack([self.rows(a, e), np.full(len(self.rows(a, e)), v)], 1)
        if S.HEAD:
            ease = lambda t, a, b: (lambda x: x * x * (3 - 2 * x))(np.clip((t - a) / (b - a), 0, 1))

            def tail(c, v, a, b):
                """線 c を、b より後ろで一定の q = v につなぐ"""
                w = ease(c[:, 0], a, b)
                c = c[c[:, 0] < b - .02]
                c[:, 1] += (v - c[:, 1]) * w[:len(c)]
                return np.vstack([c, flat(v, b)])
            u1, u1b, l2 = curve("U1", 200), curve("U1b", 12), curve("L2", 260)
            l2 = tail(l2, q(S.STRIPE_Z[0]), 10.0, 11.2)
            last = u1b[-1] + (u1b[-1] - u1b[-2]) * np.linspace(0, 6, 40)[:, None]          # 下の帯の下端まで延ばす
            k = int(np.argmax(last[:, 1] >= np.interp(last[:, 0], *l2.T)))
            g = [last[k, 0], float(np.interp(last[k, 0], *l2.T))]
            ln = dict(U1=tail(u1, S.ROOF_EDGE_Q, 8.0, 10.2), U1b=np.vstack([u1b, last[1:k], [g]]), U2=tail(curve("U2", 200), U2_Q, 9.0, 10.4),
                      L1=tail(curve("L1", 240), q(S.STRIPE_Z[1]), 10.0, 11.2), L2=l2)
            (x0, z0), (x1, z1) = S.LINE_TIP
            x = np.concatenate([np.linspace(x0, x1, 14)[:-1], self.rows(x1, e)])
            k = np.clip((x - x0) / (x1 - x0), 0, 1)
            ln["B0"] = sh.side(np.stack([x, z0 + (z1 - z0) * np.sin(k * np.pi / 2)], 1))
            ln["B1"] = sh.side(np.stack([x, z0 + (S.LINE_Z[0] - z0) * np.clip(k * 3, 0, 1)], 1))
        else:
            ln = dict(U1=flat(S.ROOF_EDGE_Q), U2=flat(U2_Q), L1=flat(q(S.STRIPE_Z[1])), L2=flat(q(S.STRIPE_Z[0])), B0=flat(q(S.LINE_Z[1])), B1=flat(q(S.LINE_Z[0])))
        if S.HEAD:                                        # 青と屋根の灰色の境。中心線から U1 まで
            a = spline([(d, y) for d, y in S.ROOF_ARC], .05)
            a = sh.top(a)
            a[0, 1] = 0.0
            k = int(np.argmax(a[:, 1] >= np.interp(a[:, 0], *ln["U1"].T)))
            t = np.linspace(a[k - 1, 0], a[k, 0], 60)
            v = np.linspace(a[k - 1, 1], a[k, 1], 60)
            j = int(np.argmax(v >= np.interp(t, *ln["U1"].T)))
            a = np.vstack([a[:k], [(t[j], np.interp(t[j], *ln["U1"].T))]])
            self.arc = self.border(a, False)
        for i, y in enumerate(S.ROOF_BAND_Y):             # 屋根の帯
            g = self.rows(7.8 if S.HEAD else S.D0, e)
            c = sh.top(np.stack([g, g * 0 + y], 1))
            if S.HEAD:
                uv = self.sh.uv(c)
                k = uv[:, 0] > np.interp(uv[:, 1], self.arc[:, 1], self.arc[:, 0])
                j = int(np.argmax(k))
                f = np.linspace(0, 1, 80)[:, None]
                p = uv[j - 1] * (1 - f) + uv[j] * f
                m = int(np.argmax(p[:, 0] >= np.interp(p[:, 1], self.arc[:, 1], self.arc[:, 0])))
                c = np.vstack([self.sh.pt(p[m:m + 1]), c[j:]])
            ln[f"R{i}"] = c
        for k, c in ln.items():
            self.ln[k] = self.border(c, False)
        self.edges = [self.ln[k] for k in ("L1", "L2", "B0", "B1")]

    def paint(self, c):
        """点 (u, v) の塗装色"""
        out = np.full(len(c), "white", dtype=object)
        u, v = c[:, 0], c[:, 1]
        at = lambda k: np.interp(u, self.ln[k][:, 0], self.ln[k][:, 1])
        on = lambda k: (u >= self.ln[k][0, 0]) & (u <= self.ln[k][-1, 0] + 1e-9)
        top = on("U1") & (v < at("U1"))
        out[(v < at("L2"))] = "copper"
        out[on("U2") & (v > at("U2")) & (v < at("L1"))] = "white"
        out[top] = "roof"
        out[top & (v > at("R0")) & (v < at("R1")) & on("R0")] = "roof_band"
        out[on("B0") & (v > at("B0")) & (v < at("B1"))] = "blue"
        if S.HEAD:
            arc = np.interp(v, self.arc[:, 1], self.arc[:, 0])
            out[top & (u < arc)] = "blue"
            out[(u < self.ln["U1"][0, 0]) & (v < at("L2"))] = "blue"
            out[on("U1b") & (v > at("U1b")) & (v < at("L2"))] = "blue"
        return out

    def split(self, loop):
        """帯の境目が横切るところに点を足す"""
        for e in self.edges:
            uv = self.sh.uv(loop)
            s = uv[:, 1] - np.interp(uv[:, 0], e[:, 0], e[:, 1])
            ok = (uv[:, 0] > e[0, 0]) & (uv[:, 0] < e[-1, 0])
            t = np.roll(s, -1)
            k = np.where((s * t < 0) & ok & np.roll(ok, -1))[0]
            f = (s[k] / (s[k] - t[k]))[:, None]
            loop = np.insert(loop, k + 1, loop[k] * (1 - f) + np.roll(loop, -1, 0)[k] * f, 0)
        return loop

    # ---- 先頭部 -------------------------------------------------------------------
    def cover_seam(self):
        """前頭カバー（連結器を納める）の継ぎ目と、その内側の細い線、斜めと水平の継ぎ目、丸い三角の穴、連結器の切り欠き"""
        sh = self.sh
        h = curve("H", 90)
        self.groove(h, .0055, .014, ends=(0.0, 1.0))
        a = sh.top([(S.INNER_ARC[0] + S.INNER_ARC[1] * y * y, y) for y in np.linspace(0, S.INNER_ARC[2], 18)])
        self.groove(a, .0030, .004, "gap", ends=(0.0, None))
        self.groove(spline(S.SLANT, .012), .0035, .006)
        self.groove(sh.side(resample([(d, z) for d, _y, z in S.LEVEL], .04)), .0035, .006)
        y, z, r = S.CHIN_HOLE
        p = round_corners([(y - r, z + .55 * r), (y + r, z + .9 * r), (y + .25 * r, z - r)], r * .42, 5)
        q = sh.front(resample(p, .02, True))
        self.region(q, "void")
        sh.wall(self.skin, q, sh.shift(q, .004), 0, -.012, "white")
        w = sh.shift(q, .006)
        sh.ring(self.skin, q, w, -.012, "gap")
        sh.wall(self.skin, w, sh.shift(w, .004), -.012, -.07, "under_dark")
        self.fill(self.skin, sh.pos(w, -.07), sh.nor(w).mean(0), "under_dark")
        n = sh.front(spline(S.NOTCH, .015))
        n[0, 0] = 0.0
        k = int(np.argmax(sh.pos(n)[:, 2] < sh.pos(np.c_[n[:, 0], n[:, 0] * 0 + 1])[:, 2] + .004))
        n = np.vstack([n[:k], [(n[k, 0], 1.0)]])
        self.loops["notch"] = n
        self.region(np.vstack([n, [(n[-1, 0], QE), (0.0, QE)]]), "void")
        P, N = sh.pos(n), sh.nor(n)
        back = np.array([-1.0, 0, 0])
        T = np.gradient(P, axis=0)
        m = unit(np.cross(T, back))
        m *= np.sign(m[0, 2]) * -1
        m[0, 1] = 0
        self.skin.quads(P, P + back * .045, m, sh.tex(n), "white")
        self.skin.quads(P + back * .045, P + back * .045 - m * .03, back, None, "under_dark")

    def lip(self):
        """カバーとスカートの下縁: 先端から側板の前の角まで下端 (q = 1) に沿い、斜めに上がって側板の上を通り、前の台車の開口になる。
        ここから下は抜き、側板と排障器（details.plow）が付く"""
        sh = self.sh
        d1 = S.LIP[0][0]
        t = np.linspace(0, d1 + .3, 4000)
        d = S.X_TIP - sh.pos(np.c_[t, t * 0 + 1])[:, 0]
        t1 = float(t[np.argmax(d >= d1)])
        t0 = self.loops["notch"][-1, 0]
        g = t0 + (t1 - t0) * np.linspace(0, 1, 70)
        back = np.array(S.LIP[1:])
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(back, axis=0), axis=1))])
        arch = PchipInterpolator(s, back)(np.unique(np.concatenate([np.linspace(0, s[-1], 80), s])))
        c = sh.side(np.vstack([resample([S.LIP[0], S.LIP[1]], .04)[1:-1], arch]))
        q = np.vstack([np.c_[g, g * 0 + 1], c])
        self.loops["lip"] = q
        self.region(np.vstack([[(0.0, 1.0)], q, [[q[-1, 0], QE], [0.0, QE]]]), "void")
        k = len(g)
        for a in (q[:k + 1], q[k:]):
            sh.wall(self.skin, a, sh.shift(a, .01, False), 0, -.030, "white", False)
        b = q[k + int(np.argmax(S.X_TIP - sh.pos(c)[:, 0] > 3.19)):]
        self.wells.append((S.X_TIP - sh.pos(b[:1])[0, 0], b[-1, 0], b))
        d1 = q[-1, 0]
        ln = np.stack([np.full(6, d1), np.linspace(q[-1, 1], QE, 6)], 1)
        self.skin.quads(sh.pos(ln), sh.pos(ln, -.03), [1, 0, 0], None, "under")

    def canopy(self):
        """前面の黒いガラス: 全体が 1 枚の滑らかな面で、縁を黒く塗ってある。中央の大きな窓と左右の山形の窓だけ、中が見える。
        窓とその周りの、ゴムの目地の細い線"""
        sh = self.sh
        out = curve("GL", 170)
        out[0, 1] = out[-1, 1] = 0.0

        def ins(w):
            q = sh.shift(out, w, False)
            if q[0, 0] < out[0, 0]:                                             # 前の端が後ろへ動く側が内側
                q = sh.shift(out, -w, False)
            q[0, 1] = q[-1, 1] = 0.0
            return q
        g, e = ins(S.CANOPY_SEAL), ins(S.CANOPY_SEAL + .003)
        self.loops["screen"] = out
        self.region(out, "void", False)
        self.region(g, ("mat", "canopy", .002), False)
        sh.wall(self.skin, out, g, 0, -.0045, "gasket", False)
        sh.ring(self.skin, out, g, -.0045, "gasket", False)
        sh.wall(self.skin, g, e, -.0045, -.002, "canopy", False)
        top = lambda p: sh.top(np.asarray(p, float))
        sw = lambda p: [(d, y) for d, y in p]
        # 中央の窓。前と上の縁は中心線をまたぐ
        lo, hi = spline(S.PANE_LOW, .035), spline(S.PANE_TOP, .035)
        p = np.vstack([lo, hi[::-1][1:]])
        full = np.vstack([p, p[::-1][1:-1] * [1, -1]])
        full = round_corners(full, np.where(corner(full, 40), .018, 1e-4), 5)
        p = full[full[:, 1] > 1e-6]
        i = int(np.argmax(p[:, 0] < 3.2)) if p[0, 0] > 3.6 else 0
        p = np.roll(p, -i, 0)
        p = np.vstack([[(lo[0, 0], 0)], p, [(hi[0, 0], 0)]])
        main = top(p[np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 2e-4]])
        main[0, 1] = main[-1, 1] = 0.0
        # 左右の窓
        bar = [(d, y) for d, y in S.BAR_LINE if .38 < y < .92]
        sd = top(loop_of([S.SIDE_PANE[:4], S.SIDE_PANE[4:], [S.SIDE_PANE[-1]] + bar + [S.SIDE_PANE[0]]], .016))
        for key, q, closed in (("glass_main", main, False), ("glass_side", sd, True)):
            self.loops[key] = q
            r = sh.shift(q, -.005, closed)
            if not closed:
                if r[0, 0] > q[0, 0]:
                    r = sh.shift(q, .005, closed)
                r[0, 1] = r[-1, 1] = 0.0
            self.region(r, ("mat", "seal_tan", .0015), closed)
            self.region(q, ("mat", "glass_cab", .002), closed)
        for pts, w in ((S.FRAME_LINE, .005), (S.BAR_LINE, .005), (S.ARC_LINE, .004)):
            q = top(spline(sw(pts), .035))
            self.strip(q, w, "seal_tan", ends=(0.0 if pts[0][1] == 0 else None, None), depth=.0015)

    def lamp_hole(self):
        """前照灯の穴と、透明なカバー、その外側の細い継ぎ目。中の灯具は details.lamps"""
        sh = self.sh
        k = np.array([1, 3.0])                                                  # q の 1 目盛は約 3 m
        self.groove(spline(np.array(S.LAMP_SEAM) * k, .02, True) / k, .0022, .0015, "recess", closed=True)         # 先に引く（内側をいったん外板に戻すので）
        q = spline(np.array(S.LAMP) * k, .014, True) / k
        b = sh.shift(q, .009)
        self.loops["lamp"] = q
        self.region(q, "void")
        self.region(b, ("mat", "glass_lamp", .003))
        sh.wall(self.skin, q, b, 0, -.004, "lamp_rim")
        sh.ring(self.skin, q, b, -.004, "lamp_rim")
        sh.wall(self.skin, b, sh.shift(b, .006), -.0045, -S.LAMP_DEEP, "lamp_rim")
        self.fill(self.skin, sh.pos(b, -S.LAMP_DEEP), sh.nor(b).mean(0), "lamp_floor")

    # ---- 側面 ----------------------------------------------------------------------
    def leaf(self, box, win, deep, edge, gap=.007, frame=None):
        """奥まった扉: 角を丸めた縁 → すき間 → 扉板 → 窓。deep = 扉板の奥まり、edge = 縁の丸みの幅、frame = 窓の周りの枠の幅"""
        sh = self.sh
        x0, x1, z0, z1, r = box
        o = self.split(self.rr(x0, x1, z0, z1, r, 8, .10))
        a = sh.shift(o, edge)
        n = len(o)
        P0, P1, N0 = sh.pos(o), sh.pos(a), sh.nor(o)
        inw, tx = unit(P1 - P0), sh.tex(o)
        ouv = self.clip(sh.uv(o))
        paint = self.paint(.5 * (ouv + np.roll(ouv, -1, 0)))
        th = np.linspace(0, np.pi / 2, 4)                                      # 縁の丸み、そのあとまっすぐ奥へ
        prof = [(np.sin(t), edge * (1 - np.cos(t)), t) for t in th] + [(1.0, deep, np.pi / 2)]
        i, j = np.arange(n), (np.arange(n) + 1) % n
        for (k0, d0, t0), (k1, d1, t1) in zip(prof[:-1], prof[1:]):
            A, B = (P0 + (P1 - P0) * k - N0 * d for k, d in ((k0, d0), (k1, d1)))
            na, nb = (unit(N0 * np.cos(t) + inw * np.sin(t)) for t in (t0, t1))
            self.skin.add(np.stack([A[i], A[j], B[j]], 1), np.stack([na[i], na[j], nb[j]], 1), np.stack([tx[i], tx[j], tx[j]], 1), paint)
            self.skin.add(np.stack([A[i], B[j], B[i]], 1), np.stack([na[i], nb[j], nb[i]], 1), np.stack([tx[i], tx[j], tx[i]], 1), paint)
        b = sh.shift(o, edge + gap)
        self.region(o, "void")
        self.region(b, ("paint", deep))
        sh.wall(self.skin, a, b, -deep, -deep - .03, "gap")
        sh.wall(self.skin, b, a, -deep, -deep - .03, "gap")
        sh.ring(self.skin, a, b, -deep - .03, "gap")
        w = self.rr(*win, 8, .10)
        if frame:                                                              # 乗務員扉の窓の周りの細い枠
            f = sh.shift(w, -frame)
            g = sh.shift(f, .004)
            self.region(f, ("mat", "seam", deep - .001))
            self.region(g, ("paint", deep - .001))
        c = sh.shift(w, .010)
        self.region(w, "void")
        self.region(c, ("mat", "glass_side", deep + .008))
        sh.wall(self.skin, w, c, -deep, -deep - .003, "gasket")
        sh.ring(self.skin, w, c, -deep - .003, "gasket")
        sh.wall(self.skin, c, sh.shift(w, .014), -deep - .003, -deep - .05, "gasket")

    def side_parts(self):
        st = S.STYLE
        if S.HEAD:
            self.leaf(S.CREW_DOOR, S.CREW_WIN, S.CREW_DEEP, .008, .005, S.CREW_FRAME)
            x0, x1, z0, z1 = S.CREW_SLOT
            self.box_hole(self.rr(x0, x1, z0, z1, .022, 5), .045, "gap")
        for q in st["doors"]:
            self.leaf(q["box"], q["win"], S.DOOR_DEEP, .014)
        for w in self.S["windows"]:
            self.pane(self.rr(*w, 9, .12), "glass_side")
        for w in self.S["plugs"]:                                              # ふさいだ窓の跡
            self.groove(self.rr(*w, 9, .12), .004, .003, "seam", closed=True)
        if st["crew"]:
            self.pane(self.rr(*st["crew"], 9, .12), "glass_side")
        for c, w, (z0, z1), mat, r in ((st["dest"], S.DEST_W, S.DEST_Z, "led", .020), (st["led"], S.LED_W, S.LED_Z, "led_small", .012)):
            f = .010
            self.pane(self.rr(c - w / 2 - f, c + w / 2 + f, z0 - f, z1 + f, r, 5), mat, f, .004, reveal=0, lip=.001)
        for c in st["covers"]:
            self.groove(self.rr(c - S.COVER_W / 2, c + S.COVER_W / 2, *S.COVER_Z, .020, 4), .0035, .004, "seam", closed=True)
        w, z0, z1 = S.PANEL
        c = st["panel"]
        self.groove(self.rr(c - w / 2, c + w / 2, z0, z1, .015, 3), .0040, .005, "gap", closed=True)
        for a, b, h0, h1 in ((c - .17, c + .17, z0 + .10, z0 + .175),):        # 点検ふたの取っ手のくぼみ
            self.box_hole(self.rr(a, b, h0, h1, .02, 4), .018, "recess")

    def gaps(self):
        """車体とスカートの継ぎ目の溝 (d0, d1)"""
        return (S.GROOVE_D if S.HEAD else S.D0 + .40, S.LENGTH - S.GROOVE_END)

    def arch(self, d):
        """その位置の台車の開口の高さ。開口の外では 0"""
        a = self.S["arches"] + ([S.LIP[2:]] if S.HEAD else [])
        return max([float(np.interp(d, *np.array(q).T)) if q[0][0] < d < q[-1][0] else 0 for q in a])

    def skirt(self):
        """床下カバー: 車体との継ぎ目、縦の継ぎ目、小さな穴、吸気口、点検ふた"""
        sh = self.sh
        a, b = self.gaps()
        self.slot(a, b, *S.GROOVE_Z, .026)
        zm = .5 * sum(S.GROOVE_Z)
        ends = [(b, S.LENGTH - .45, S.LENGTH - .175)] + ([] if S.HEAD else [(a, .32, .175)])
        for g, x, e in ends:                                                   # 車端では細い継ぎ目になって下がる
            self.groove(sh.side(resample(round_corners([(g, 1.4), (g, zm), (x, zm), (x, S.STEP_Z), (e, S.STEP_Z), (e, 0)], [.001, .001, .03, .03, .001, .001], 4)[6:-6], .10)), .005, .008)
        for d in self.S["seams"]:
            low = max(self.arch(d) + .006, S.SKIRT_BOTTOM + .022)
            z = np.linspace(S.GROOVE_Z[0] - .004, low, 12)
            self.groove(sh.side(np.stack([z * 0 + d, z], 1)), .005, .010)
        for x0, x1, z0, z1 in self.S["holes"]:
            self.box_hole(self.rr(x0, x1, z0, z1, .008, 3), .06, "under_dark")
        for x0, x1 in self.S["louvers"]:
            self.louver(x0, x1, *S.LOUVER_Z)
        for x0, x1 in self.S["lids"]:
            self.groove(self.rr(x0 + .05, x1 - .05, .330, .700, .015, 3), .004, .005, closed=True)

    def louver(self, x0, x1, z0, z1, n=11):
        """横長の羽根が並ぶ吸気口"""
        sh = self.sh
        loop = self.rr(x0, x1, z0, z1, .012, 2, .25)
        self.region(loop, "void")
        sh.wall(self.skin, loop, sh.shift(loop, .004), 0, -.07, "under")
        self.fill(self.skin, sh.pos(loop, -.07), sh.nor(loop).mean(0), "under_dark")
        g = np.linspace(z0 + .012, z1 - .012, n + 1)
        row = lambda z, off: sh.pos(sh.side([(x0 + .008, z), (x1 - .008, z)]), off)
        for a, b in zip(g[:-1], g[1:]):
            h = b - a
            A, B, C = row(a + .35 * h, -.004), row(a + .85 * h, -.004), row(a + .10 * h, -.045)
            self.skin.quads(A, B, [0, 1, 0], None, "louver")
            self.skin.quads(A, C, [0, .3, -1], None, "louver")
            self.skin.quads(B, row(a + .60 * h, -.045), [0, .2, 1], None, "louver")

    def arches(self):
        """台車の開口: 側面の曲線から床の中心線まで抜く"""
        sh = self.sh
        for a in self.S["arches"]:
            a = np.array(a)
            t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))])
            c = sh.side(PchipInterpolator(t, a)(np.linspace(0, t[-1], 110)))
            d0, d1 = c[0, 0], c[-1, 0]
            self.region(np.vstack([c, [[d1, QE], [d0, QE]]]), "void")
            sh.wall(self.skin, c, sh.shift(c, .01, False), 0, -.03, "white", False)
            for d, q0 in ((d0, c[0, 1]), (d1, c[-1, 1])):
                ln = np.stack([np.full(6, d), np.linspace(q0, QE, 6)], 1)
                self.skin.quads(sh.pos(ln), sh.pos(ln, -.03), [1 if d == d1 else -1, 0, 0], None, "under")
            self.wells.append((d0, d1, c))

    def floor(self):
        """床下の平らな底"""
        a = 6.0 if S.HEAD else S.D0
        d = self.rows(a, S.D_END)
        i = int(np.argmax(self.sh.G[-1, self.sh.n1:, 2] < S.SKIRT_BOTTOM + .004)) + self.sh.n1
        q = np.stack([d, np.full(len(d), self.sh.q[i])], 1)
        self.region(np.vstack([q, [(S.D_END, QE), (a, QE)]]), ("mat", "under", 0.0))

    # ---- まとめ --------------------------------------------------------------------
    def build(self):
        sh = self.sh
        self.paint_lines()
        self.floor()
        self.skirt()
        self.arches()
        self.side_parts()
        if S.HEAD:
            self.canopy()
            self.lamp_hole()
            self.cover_seam()
            self.lip()
        uv, tri = self.patch.triangulate()
        uv = self.clip(uv)
        c = uv[tri].mean(1)
        base = self.paint(c)
        mat, depth, keep = base.copy(), np.zeros(len(c)), np.ones(len(c), bool)
        for poly, what in self.regions:
            k = inside(poly, c)
            if what == "void":
                keep[k] = False
            elif what == "keep":
                keep[k], mat[k], depth[k] = True, base[k], 0.0
            elif what[0] == "mat":
                keep[k], mat[k], depth[k] = True, what[1], what[2]
            elif what[0] == "paint":
                keep[k], mat[k], depth[k] = True, base[k], what[1]
        tri, mat, depth = tri[keep], mat[keep], depth[keep]
        pt = sh.pt(uv)
        P, N, T = sh.pos(pt), sh.nor(pt), sh.tex(pt)
        P[np.abs(P[:, 1]) < 1e-5, 1] = 0.0
        pos = P[tri] - N[tri] * depth[:, None, None]
        nor = N[tri]
        tx = T[tri]
        gl = np.isin(mat, GLASS)
        for m, c, w, (z0, z1) in (("led", S.STYLE["dest"], S.DEST_W, S.DEST_Z), ("led_small", S.STYLE["led"], S.LED_W, S.LED_Z)):       # 表示器の画面は画像全体を貼る
            k = mat == m
            tx[k] = np.stack([(S.X_TIP - pos[k][..., 0] - c) / w + .5, (pos[k][..., 2] - z0) / (z1 - z0)], -1)
        self.skin.add(pos[~gl], nor[~gl], tx[~gl], mat[~gl])
        self.glass.add(pos[gl], N[tri][gl], tx[gl], mat[gl])
        return self
