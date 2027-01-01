"""上野駅（地下 4 階の新幹線ホーム。19〜22 番線、島式 2 面 4 線）と、地下区間の出入口の掘割（cut_s・cut_n）。

x は駅の中心からの下り線の距離（新潟方が正）、o は下り線から右（東）への距離、z はレール面から。まっすぐな座標で作り、下り線の実際の線形に沿わせる。
[資] 地下駅の部分は長さ 834 m（第 1・第 2 上野トンネルのあいだ）で、両端に渡り線がある。ホームは地下 4 階、改札は地下 3 階。
柱の間隔・天井の高さ・仕上げは推定。地下の材質（u_ で始まる）は、照明に照らされた明るさを自分で持つ。
"""
import numpy as np

import parts as P
import spec as S
from data import LINES, Frame, T, ground
from lib.civil import Model
from materials import TILE, sign3_uv
from stations import EDGE, TOP, Station

SPEC = dict(name="上野", base=dict(left=-20.0, right=25.0))
BOX = (-364.0, 470.0)                                      # 駅の箱の範囲（builder.py の UENO と route.py の "box"）
CEIL, HANG = 6.7, 4.75                                     # 躯体の天井と、ホームの上の吊り天井
STAIRS = (-165.0, -120.0, -55.0, -10.0, 60.0, 105.0, 150.0)     # 階段・エスカレーターの下り口（この点から北へ上る）
RUN = 11.0
SOUTH_CUT, NORTH_CUT = (2247.0, 2612.0), (6074.0, 6438.0)  # 掘割の範囲（下り線の始まりから。profile_tokyo.py の "W"）


class Ueno(Station):
    board, leds = "u_signs", ("led_ueno",)

    def uv(self):
        return sign3_uv()

    def track(self, k, x):
        f, _, r = self.off(k)
        x = np.asarray(x, float)
        return np.where((x >= r[0]) & (x <= r[1]), f(x), np.nan) if f else np.full(x.shape, np.nan)

    def band(self, mat, x, a, b, za, zb, down=False):
        """x に沿った帯。a: 左の右への距離、b: 右の右への距離。"""
        a, b, za, zb = [np.broadcast_to(v, len(x)) for v in (a, b, za, zb)]
        q = np.stack([np.c_[x[:-1], -b[:-1], zb[:-1]], np.c_[x[1:], -b[1:], zb[1:]], np.c_[x[1:], -a[1:], za[1:]], np.c_[x[:-1], -a[:-1], za[:-1]]], 1)
        self.m.quads(mat, q[:, ::-1] if down else q)

    def face(self, mat, x, o, z0, z1, s):
        """x に沿った縦の面。s: 表の向き（1 右向き、−1 左向き）"""
        o, z0, z1 = [np.broadcast_to(v, len(x)) for v in (o, z0, z1)]
        q = np.stack([np.c_[x[:-1], -o[:-1], z0[:-1]], np.c_[x[1:], -o[1:], z0[1:]], np.c_[x[1:], -o[1:], z1[1:]], np.c_[x[:-1], -o[:-1], z1[:-1]]], 1)
        self.m.quads(mat, q[:, ::-1] if s < 0 else q)

    # ---- 躯体 ----

    def shell(self):
        m, lod = self.m, self.lod
        x = np.linspace(*BOX, 140 if not lod else 36)
        fine = np.linspace(*BOX, 835)
        with np.errstate(all="ignore"):
            import warnings
            warnings.simplefilter("ignore")
            wl = np.nanmin([self.track(k, fine) for k in ("D", "L19")], 0) - 3.6
            ut = np.where(np.isnan(self.track("Ut", fine)), 4.35, self.track("Ut", fine))
            wr = np.nanmax([ut, self.track("L22", fine)], 0) + 3.6
        e = lambda w, f: f([np.roll(w, i) if 0 else np.interp(fine + i, fine, w) for i in range(-8, 9, 2)], 0)
        L, R = np.interp(x, fine, e(wl, np.min)), np.interp(x, fine, e(wr, np.max))
        self.L, self.R = lambda v: np.interp(v, x, L), lambda v: np.interp(v, x, R)
        self.band("u_bed", x, L, R, -.645, -.645)
        self.band("u_beam", x, L, R, CEIL, CEIL, True)
        hall = (x > -240) & (x < 240)
        for o, s in ((L, 1), (R, -1)):                     # 壁: 下はコンクリート、上は白いタイルと緑の帯
            self.face("u_beam", x, o, -.65, 1.0, s)
            for i, j in zip(np.flatnonzero(np.diff(np.r_[0, hall, 0]) == 1), np.flatnonzero(np.diff(np.r_[0, hall, 0]) == -1)):
                i, j = max(0, i - 1), min(len(x), j + 1)
                k = slice(i, j)
                self.face("u_tile", x[k], o[k], 1.0, 4.3, s)
                self.face("u_green", x[k], o[k], 4.3, 4.55, s)
                self.face("u_panel", x[k], o[k], 4.55, CEIL, s)
                for k in (slice(0, i + 1), slice(j - 1, len(x))):
                    self.face("u_beam", x[k], o[k], 1.0, CEIL, s)
        for v, s in ((BOX[0], 1), (BOX[1], -1)):           # 端の壁（トンネルの口をあける。覆工の形はトンネルの部品と同じ馬てい形）
            l, r = float(self.L(v)), float(self.R(v))
            t = np.linspace(0, np.pi, 17)
            c = 2.15 if s > 0 else 2.15
            arch = np.c_[-c + 4.7 * np.cos(t), 2.4 + 4.6 * np.sin(t)]
            pts = [(-r, -.65), (-l, -.65), (-l, CEIL + .6), (-r, CEIL + .6)]
            from shapely.geometry import Polygon
            g = Polygon(pts).difference(Polygon(np.r_[arch, [(-c - 4.7, -.66), (-c + 4.7, -.66)]]).buffer(0))
            from lib.civil import polygons
            for q in polygons(g):
                w = np.array(q.exterior.coords)[:-1]
                M = Model(m.tile)
                M.poly("u_beam", [w], 0.0, True)
                for p, _, _ in M.tri.get("u_beam", []):
                    a = np.stack([np.full(p.shape[:2], v), p[..., 0], p[..., 1]], -1)
                    m.add("u_beam", a if s > 0 else a[:, ::-1])
        if lod:
            return
        for v in np.arange(BOX[0] + 4, BOX[1] - 2, 8.0):   # 天井の梁と、壁の柱形・灯り
            l, r = float(self.L(v)), float(self.R(v))
            m.box("u_beam", (v - .35, -r, CEIL - .55), (v + .35, -l, CEIL), "t y0 y1")
            for o, s in ((l, 1), (r, -1)):
                m.box("u_beam", (v - .3, *sorted((-o, -o - s * .22))[:1], -.65), (v + .3, sorted((-o, -o - s * .22))[1], CEIL - .55), "b t")
                if abs(v) > 215:
                    m.box("u_lamp", (v + 3.4, min(-o, -o - s * .12), 3.4), (v + 4.6, max(-o, -o - s * .12), 3.52))

    # ---- ホーム ----

    def island(self, a, b, left, right, no):
        m, lod, uv = self.m, self.lod, self.uv()
        x = np.unique(np.r_[np.linspace(a, b, 60 if not lod else 16), [v + d for v in STAIRS for d in (1.0, RUN)]])
        L, R = self.edge(left, 1)(x), self.edge(right, -1)(x)
        c = (L + R) / 2
        f = lambda q, v: float(np.interp(v, x, q))
        self.band("u_floor", x, L, R, TOP, TOP)
        for o, s in ((L, 1), (R, -1)):
            self.face("u_beam", x, o, -.65, TOP, -s)
            for mat, d0, d1, h in (("u_white", 0, .3, .004), ("u_yellow", .8, 1.1, .007)):
                u, v = o + s * d0, o + s * d1
                self.band(mat, x, np.minimum(u, v), np.maximum(u, v), TOP + h, TOP + h)
        for v, s in ((x[0], -1), (x[-1], 1)):
            q = [(v, -f(R, v), -.65), (v, -f(L, v), -.65), (v, -f(L, v), TOP), (v, -f(R, v), TOP)]
            m.quads("u_beam", [q if s < 0 else q[::-1]])
        # 吊り天井: 中央の帯は、階段の上であける
        hole = np.zeros(len(x) - 1, bool)
        for v in STAIRS:
            hole |= (x[:-1] >= v + .99) & (x[1:] <= v + RUN + .01)
        l, r, w = L + .9, R - .9, 2.1
        self.band("u_ceil", x, l, c - w, HANG, HANG, True)
        self.band("u_ceil", x, c + w, r, HANG, HANG, True)
        for i in np.flatnonzero(~hole):
            k = slice(i, i + 2)
            self.band("u_ceil", x[k], c[k] - w, c[k] + w, HANG, HANG, True)
        for o, s in ((l, -1), (r, 1)):
            self.face("u_panel", x, o, HANG - .02, HANG + .7, s)
            self.face("u_green", x, o + s * .01, HANG + .22, HANG + .36, s)
        self.band("u_dark", x, l, r, HANG + .7, HANG + .7)
        for o in (l + 1.2, r - 1.2):                       # 線路ぎわの照明の列
            self.band("u_lamp", x, o - .11, o + .11, HANG - .03, HANG - .03, True)
        # 柱
        cols = [v for v in np.arange(a + 6, b - 3, 8.0 if not lod else 16.0) if not any(u - 1.4 < v < u + RUN + .8 for u in STAIRS)]
        for v in cols:
            for d in (-2.9, 2.9):
                y = -f(c, v) - d
                m.box("u_panel", (v - .42, y - .42, TOP), (v + .42, y + .42, HANG), "b t")
                m.box("u_steel", (v - .44, y - .44, TOP), (v + .44, y + .44, TOP + .22), "b").box("u_green", (v - .435, y - .435, 3.55), (v + .435, y + .435, 3.75), "b t")
        # 階段とエスカレーター
        up = CEIL + 1.2 - TOP
        for i, v in enumerate(STAIRS):
            y = -f(c, v + RUN / 2)
            n = 6 if lod else 34
            esc = i % 2 == 0
            for j in range(n):
                u0, z = v + RUN * j / n, TOP + up * (j + 1) / n
                m.box("u_steel" if esc else "u_floor", (u0, y - 1.7, z - .3), (u0 + RUN / n, y + 1.7, z), "b x1 y0 y1")
            for s in (-1, 1):
                w0, w1 = y + s * 1.7, y + s * 2.1
                k = up / RUN
                side = [(v, TOP), (v + RUN, TOP), (v + RUN, TOP + up), (v, TOP)]
                m.prism("u_panel", [(v - .3, TOP), (v + RUN, TOP), (v + RUN, min(HANG + 2, TOP + up + 1.0)), (v + RUN * .55, HANG + .6), (v - .3, TOP + 1.05)], "xz", min(w0, w1), max(w0, w1))
                m.beam("u_dark", (v - .3, (w0 + w1) / 2, TOP + 1.1), (v + RUN * .55, (w0 + w1) / 2, HANG + .65), .12, .08)
            if esc:
                m.box("u_panel", (v - .1, y - .12, TOP), (v + .5, y + .12, TOP + 1.0), "b")
                m.beam("u_dark", (v, y, TOP + 1.05), (v + RUN * .9, y, TOP + 1.05 + up * .9), .1, .1)
            q = f(c, v)
            hx, hy = (v + 1.0, v + RUN), (y - 2.1, y + 2.1)                # 吊り天井の穴の、まわりと奥
            zt = CEIL + 2.6
            m.quads("u_panel", [[(hx[0], hy[0], HANG), (hx[0], hy[1], HANG), (hx[0], hy[1], zt), (hx[0], hy[0], zt)], [(hx[0], hy[0], HANG), (hx[0], hy[0], zt), (hx[1], hy[0], zt), (hx[1], hy[0], HANG)], [(hx[0], hy[1], HANG), (hx[1], hy[1], HANG), (hx[1], hy[1], zt), (hx[0], hy[1], zt)]])
            m.quads("u_white", [[(hx[1], hy[0], TOP), (hx[1], hy[0], zt), (hx[1], hy[1], zt), (hx[1], hy[1], TOP)]]).quads("u_lamp", [[(hx[0], hy[0], zt), (hx[0], hy[1], zt), (hx[1], hy[1], zt), (hx[1], hy[0], zt)]])
            m.box("black", (v - .06, y - 1.95, 3.95), (v + .06, y + 1.95, 4.5))
            for d in (-1, 1):
                m.sign("u_signs", (v + d * .07, y, 4.22), 3.7, .5, (0, d, 0), uv["up"])
        if lod:
            return
        for i, v in enumerate(np.arange(a + 14, b - 8, 26.0)):
            for s, n, o in ((1, no[0], L), (-1, no[1], R)):
                y = -f(o, v) - s * 3.0
                for dx, k, w, h in ((0, "led_ueno", 3.3, .565), (9, "nb_ueno", 2.7, .82), (17, f"un_{n}", 1.5, .74)):
                    g = v + dx
                    if g > b - 4:
                        continue
                    y = -f(o, g) - s * 2.7
                    m.box("u_dark", (g - .08, y - w / 2 - .04, HANG - .3 - h), (g + .08, y + w / 2 + .04, HANG - .2))
                    for d in (-1, 1):
                        m.sign("u_signs", (g + d * .09, y, HANG - .25 - h / 2), w, h, (0, d, 0), uv[k])
                    for t in (-.4, .4):
                        m.tube("u_steel", (g, y + t * w, HANG - .2), (g, y + t * w, HANG), .025, 5)
            if any(u - 9 < v < u + RUN + 1 for u in STAIRS):
                continue
            y = -f(c, v + 3)
            m.box("u_wood", (v, y - .25, TOP + .4), (v + 3.2, y + .25, TOP + .47)).box("u_steel", (v + .4, y - .2, TOP), (v + .6, y + .2, TOP + .4), "b t").box("u_steel", (v + 2.6, y - .2, TOP), (v + 2.8, y + .2, TOP + .4), "b t")
            for j, k in enumerate(("u_red", "u_white")):
                g = v + 4.6 + j * 1.1
                m.box(k, (g, y - .38, TOP), (g + 1.0, y + .38, TOP + 1.83), "b")
                for s in (-1, 1):
                    m.box("u_glass", (g + .08, y + s * .38 - .012, TOP + .95), (g + .92, y + s * .38 + .012, TOP + 1.72))

    def posters(self):
        """線路の向こうの壁: 駅名と広告。"""
        uv = self.uv()
        for i, v in enumerate(np.arange(-200, 201, 12.5)):
            for o, s in ((float(self.L(v)), 1), (float(self.R(v)), -1)):
                k, w, h = ("nb_ueno", 4.4, 1.33) if i % 4 == 1 else (f"ad{(i + (s > 0)) % 3}", 3.6, 2.3)
                self.m.sign("u_signs", (v, -o - s * .06, 2.65), w, h, (s, 0, 0), uv[k])

    def build(self):
        self.shell()
        for p, no in zip(T["platform"]["上野"], ((19, 20), (21, 22))):
            self.island(*p, no)
        if not self.lod:
            self.posters()
        self.bend()
        return self.m, self.F.item()

    def off(self, k):
        if k not in self._off:                             # 箱の端（470 m 先）まで使う
            Lk = LINES[k]
            l = np.linspace(Lk.l[0], Lk.l[-1], max(2, int((Lk.l[-1] - Lk.l[0]) / 5)))
            if k in ("D", "Ut"):
                l = np.arange(self.c - 520, self.c + 520, 5.0) if k == "D" else l
            X, Y, z, _ = Lk.at(l)
            X0, Y0, _, _ = LINES["D"].at(self.c)
            i = np.hypot(X - X0, Y - Y0) < 520
            s, o = LINES["D"].project(np.c_[X, Y][i])
            j = np.argsort(s)
            s, o = s[j] - self.c, o[j]
            self._off[k] = (lambda x: np.interp(x, s, o)), None, (s[0], s[-1])
        return self._off[k]


def cut(rng, lod):
    """掘割の擁壁。地面がレール面より高い所は、壁のうらを舗装の帯でおおう。"""
    m, D = Model(TILE), LINES["D"]
    s0 = T["base"]["D"]
    c = s0 + sum(rng) / 2
    F = Frame("D", c)
    s = np.linspace(s0 + rng[0], s0 + rng[1], 47 if not lod else 14)
    x = s - c
    zr = D.at(s)[2]
    B = Ueno.__new__(Ueno)
    B.m, B.lod = m, lod
    B.band("concrete2", x, -3.4, 7.7, -.645, -.645)
    g = lambda o: ground(*D.offset(s, o).T) - zr
    for o, e in ((-3.4, -1), (7.7, 1)):
        h = np.maximum(np.max([g(o + e * d) for d in (.5, 2.5, 5.0)], 0) + 1.0, .95)
        lo = np.min([g(o + e * d) for d in (.5, 2.0, 4.0)], 0) - 1.2
        a, b = sorted((o, o + e * .45))
        B.face("concrete", x, o, -.65, h, -e)
        B.face("concrete", x, o + e * .45, np.minimum(lo, -.7), h, e)
        B.band("concrete2", x, a - .06, b + .06, h, h)
        for u, t in ((a - .06, -1), (b + .06, 1)):
            B.face("concrete2", x, u, h - .22, h, t)
        for i, t in ((0, -1), (-1, 1)):                    # 端
            q = [(x[i], -b, min(lo[i], -.7)), (x[i], -a, min(lo[i], -.7)), (x[i], -a, h[i]), (x[i], -b, h[i])]
            m.quads("concrete", [q if t < 0 else q[::-1]])
        deep = g(o + e * 2.0) > -1.4                       # 側道
        if deep.any():
            i0, i1 = np.flatnonzero(deep)[[0, -1]]
            k = slice(max(0, i0 - 1), min(len(x), i1 + 2))
            w = np.linspace(.4, 8.4, 6)
            for p, q in zip(w, w[1:]):
                zp, zq = g(o + e * p) + .13, g(o + e * q) + (.13 if q < 8 else .04)
                r = sorted(((o + e * p, zp), (o + e * q, zq)), key=lambda v: v[0])
                B.band("road", x[k], r[0][0], r[1][0], r[0][1][k], r[1][1][k])
        if not lod:                                        # 壁の上の柵と、壁の継ぎ目
            f = o + e * .22
            u = np.arange(x[0] + 1, x[-1], 2.5)
            hu = np.interp(u, x, h)
            m.beam("white", np.c_[u, np.full(len(u), -f), hu], np.c_[u, np.full(len(u), -f), hu + 1.1], .05, .05, caps=False)
            for d in (.55, 1.08):
                m.beam("white", np.c_[x[:-1], np.full(len(x) - 1, -f), h[:-1] + d], np.c_[x[1:], np.full(len(x) - 1, -f), h[1:] + d], .04, .04, caps=False)
            u = np.arange(x[0] + 5, x[-1], 10.0)
            m.beam("dark", np.c_[u, np.full(len(u), -o + e * .003), np.full(len(u), -.6)], np.c_[u, np.full(len(u), -o + e * .003), np.interp(u, x, h) - .25], .03, .012, up=(0, 1, 0), caps=False)
    B.F, B.c = F, c
    B.bend()
    return m, F.item()


def build(key, lod=0):
    return Ueno(key, lod, SPEC).build() if key == "ueno" else cut(SOUTH_CUT if key == "cut_s" else NORTH_CUT, lod)
