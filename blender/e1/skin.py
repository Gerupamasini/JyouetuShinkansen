"""E1 系の外板。E4 系の外板 (../e4/body.py) と同じ作り方で、先頭部・屋根・屋根肩・塗り分けだけを差し替える。

曲面の上に塗り分け・窓・継ぎ目をすべて線として引いてから三角形に分けるので、近づいてもぼやけない。
"""
import numpy as np

import body
import spec as S
from body import spline
from mesh import inside, resample, rrect, unit
from surf import SMEAN, Shell

SHAPE = body.SHAPE


def tones(d):
    """位置 d の塗り分け [(下の高さ, 上の高さ, 材質)]（下から）"""
    if S.LIVERY == "toki":
        t, b = float(body.band_z(d, 0)), float(body.band_z(d, 1))
        return [(-1.0, b, "blue"), (b, t, "band"), (t, 9.0, "white")]
    w, t, b, l = S.OLD_Z
    if S.HEAD and d < S.OLD_START:
        return [(-1.0, w, "blue"), (w, 9.0, "white")]
    return [(-1.0, l, "blue"), (l, b, "line_b"), (b, t, "band"), (t, w, "line_w"), (w, 9.0, "white")]


class Builder(body.Builder):
    """片側の外板。loops["screen"]・["side"] は前面窓と横の窓の縁、grills は屋根肩の格子の位置（部品は fittings.py）"""

    def __init__(self, side="L", k=1.0, sh=None):
        super().__init__(side, k, sh or Shell())
        self.screws, self.shoulder_grilles = [], []

    # ---- 塗り分け ------------------------------------------------------------------
    def paint_lines(self):
        """旧塗装 (green) の横線はどの車両でもまっすぐ。先頭車では、スカイグレーの下の縁だけが先端側へ続く"""
        if S.LIVERY == "toki":
            super().paint_lines()
            return
        sh, self.band = self.sh, []
        for i, z in enumerate(S.OLD_Z):
            if not S.HEAD:
                d = np.linspace(S.D0, S.D_END, 30)
            elif i:
                d = np.concatenate([np.arange(S.OLD_START, S.CUT, .06), np.arange(S.CUT, S.D_END - .2, .75), [S.D_END]])
            else:
                t = np.linspace(1.0, 4.0, 3000)
                d0 = t[np.argmax(np.interp(t, sh.d, sh.G[:, 0, 2]) >= z)]
                d = np.concatenate([d0 + np.linspace(0, 1, 30) ** 2 * .60, np.arange(d0 + .64, S.CUT, .06), np.arange(S.CUT, S.D_END - .2, .75), [S.D_END]])
            p = sh.side(np.stack([d, d * 0 + z], 1))
            if S.HEAD and not i:
                p[0, 1] = 0.0
            self.band.append(self.border(p, False))
        if S.HEAD:                                             # 帯の前の端
            self.border(sh.side([(S.OLD_START, z) for z in S.OLD_Z]), False)

    def paint(self, c):
        if S.LIVERY == "toki":
            return super().paint(c)
        out = np.full(len(c), "white", dtype=object)
        u0 = self.sh.uv(np.array([[S.OLD_START, 0.0]]))[0, 0] if S.HEAD else -1.0
        v = [np.where(c[:, 0] < b[0, 0], 0.0 if i == 0 else 99.0, np.interp(c[:, 0], b[:, 0], b[:, 1])) for i, b in enumerate(self.band)]
        out[c[:, 1] > v[0]] = "blue"
        for i, m in ((0, "line_w"), (1, "band"), (2, "line_b")):
            out[(c[:, 1] > v[i]) & (c[:, 1] <= v[i + 1]) & (c[:, 0] > u0)] = m
        for poly, m in self.areas:
            out[inside(poly, c)] = m
        return out

    # ---- 先頭部 -------------------------------------------------------------------
    def windscreen(self):
        """前面のガラス（中央に縦の継ぎ目）、車体色の柱、横のガラス、枠の外周の継ぎ目とねじ [写真]"""
        sh = self.sh
        up = sh.near(spline(S.GLASS_UP, .03))
        lo = sh.near(spline(S.GLASS_LO, .03))
        P = np.vstack([sh.pos(up)[-1:], sh.pos(lo)[:1]])
        post = sh.near([(S.X_TIP - q[0], q[1], q[2]) for q in P[0] + (P[1] - P[0]) * np.linspace(0, 1, 24)[1:-1, None]])
        out = np.vstack([up, post, lo])
        out = self._soften(out, (len(up) - 1, len(up) + len(post)), .045)
        out[0, 1] = out[-1, 1] = 0.0
        self.loops["screen"] = out

        def ins(w):
            r = max((sh.shift(out, s * w, False) for s in (1, -1)), key=lambda q: -q[0, 0])      # 上の縁が前へ動く側が内側
            r[0, 1] = r[-1, 1] = 0.0
            return r
        self._glass(out, ins(.012), ins(.040), False)
        # 中央の縦の継ぎ目
        d = np.linspace(out[-1, 0] + .012, out[0, 0] - .012, 12)
        a, b = np.stack([d, d * 0], 1), sh.top(np.stack([d, d * 0 + .0065], 1))
        self.border(b, False)
        self.regions.append((self.clip(sh.uv(np.vstack([a, b[::-1]]))), ("mat", "gasket", .001)))
        # 横のガラス
        q = sh.near(spline(S.GLASS_SIDE, .03))
        q = self._soften(np.vstack([q, sh.near([(S.X_TIP - v[0], v[1], v[2]) for v in sh.pos(q[-1:])[0] + (sh.pos(q[:1])[0] - sh.pos(q[-1:])[0]) * np.linspace(0, 1, 22)[1:-1, None]])]), (0, len(q) - 1), .045, True)
        self.loops["side"] = q
        self._glass(q, sh.shift(q, .012), sh.shift(q, .036), True)
        # 枠の外周の継ぎ目: 上辺 → 横のガラスの後ろを回る → 下辺
        r = sh.shift(q, -.036)
        z = sh.pos(r)[:, 2]
        i0 = int(np.argmin(np.abs(r[:, 0] - 4.735) + 9 * (z < 3.70)))
        i1 = int(np.argmin(np.abs(r[:, 0] - 4.470) + 9 * (z > 3.50)))
        n = len(r)
        back = r[[(i0 + j) % n for j in range((i1 - i0) % n + 1)]]
        e = np.vstack([sh.pos(sh.near(S.FRAME_UP)), sh.pos(back)[::2], sh.pos(sh.near(S.FRAME_LO))])
        g = spline(e, .035)
        w = np.exp(-.5 * (np.arange(-6, 7) / 2.4) ** 2)        # 読み取りの細かい揺れをならす
        g = np.stack([np.convolve(np.pad(g[:, k], 6, mode="reflect", reflect_type="odd"), w / w.sum(), "valid") for k in range(3)], 1)
        e = sh.near(np.stack([S.X_TIP - g[:, 0], np.abs(g[:, 1]), g[:, 2]], 1))
        e[0, 1] = e[-1, 1] = 0.0
        self.groove(e, .005, .005, ends=(0.0, 0.0))
        # ねじ: 枠の外周の内側と、柱
        m = sh.shift(e, .014, False)
        m = m if np.mean(np.abs(sh.pos(m)[:, 1])) < np.mean(np.abs(sh.pos(e)[:, 1])) else sh.shift(e, -.014, False)
        self.screws = [tuple(v) for v in m[3:-3:6]]
        mid = sh.near([(4.613 - .560 * t, .901 + .146 * t, 3.804 - .463 * t) for t in np.linspace(.08, .92, 6)])
        self.screws += [tuple(v) for v in mid]

    @staticmethod
    def _soften(p, corners, r, closed=False):
        """角の点を、前後 r [m 相当] の間の丸みに置き換える"""
        p = np.asarray(p, float)
        n = len(p)
        out = {}
        for c in corners:
            k = 2
            a, b = p[(c - k) % n] if closed or c - k >= 0 else p[0], p[(c + k) % n] if closed or c + k < n else p[-1]
            t = np.linspace(0, 1, 7)[:, None]
            out[c] = (k, (1 - t) ** 2 * a + 2 * t * (1 - t) * p[c] + t ** 2 * b)
        seq, i = [], 0
        skip = set()
        for c, (k, _q) in out.items():
            skip |= {(c + j) % n for j in range(-k, k + 1)}
        done = set()
        while i < n:
            if i in skip:
                c = next(c for c, (k, _q) in out.items() if i in {(c + j) % n for j in range(-k, k + 1)})
                if c not in done:
                    done.add(c)
                    seq.append(out[c][1])
            else:
                seq.append(p[i:i + 1])
            i += 1
        q = np.vstack(seq)
        if closed and 0 in corners:                            # 先頭の角は配列の頭と尻にまたがる
            pass
        return q

    def _glass(self, o, g, f, closed):
        """面いちのガラス: 縁 o から g まで黒いゴム、f まで黒い縁取り、その内側が透明"""
        sh = self.sh
        self.region(o, "void", closed)
        self.region(g, ("mat", "frit", .003), closed)
        self.region(f, ("mat", "glass_cab", .003), closed)
        if self.lite:
            sh.ring(self.skin, o, g, 0, "gasket", closed)
            return
        sh.wall(self.skin, o, g, 0, -.010, "gasket", closed)
        sh.wall(self.skin, g, o, -.003, -.010, "gasket", closed)
        sh.ring(self.skin, o, g, -.002, "gasket", closed)

    def headlight(self):
        """前照灯の窓: 四角い枠、面いちのガラス、奥の灯室 [写真。奥行きは推]"""
        sh = self.sh
        loop = lambda pts, r: sh.top(resample(self._round(pts, r), .04, True))
        self.groove(loop(S.LAMP_RIM, .035), .004, .004, closed=True)
        o = loop(S.LAMP_WIN, .012)
        g = sh.shift(o, .010)
        self.loops["lamp"] = g
        self.region(o, "void")
        self.border(g)
        self.regions.append((self.clip(sh.uv(g)), ("mat", "glass_lamp", .004)))
        sh.wall(self.skin, o, g, 0, -.012, "gasket")
        sh.wall(self.skin, g, o, -.004, -.012, "gasket")
        sh.ring(self.skin, o, g, -.012, "gasket")
        A = sh.pos(g, -.010)
        B = A * [0, 1, 1] + [S.X_TIP - S.LAMP_BACK, 0, 0]
        c = .5 * (A.min(0) + A.max(0))
        self.skin.quads(A, B, unit((c - A) * [0, 1, 1]), None, "lamp_house", True)
        self.fill(self.skin, B, [1, 0, 0], "lamp_house")
        rim = loop(S.LAMP_RIM, .035)
        m = sh.shift(rim, .013)
        self.screws += [tuple(v) for v in m[::max(1, len(m) // 10)]]

    @staticmethod
    def _round(pts, r):
        from mesh import round_corners
        return round_corners(pts, r, 4)

    def cover_seam(self):
        """連結器カバーの継ぎ目。E1 系は併合をしないので、非常用のふたで、開かない。帯の下を通って、あごの方へ降りる"""
        sh = self.sh
        a, d = np.array(SHAPE["seam_angle"]), np.array(SHAPE["seam_d"])
        from scipy.interpolate import PchipInterpolator
        f, zc = PchipInterpolator(a, d), SHAPE["seam_centre"]
        out = []
        for t in np.linspace(0, a[-1], 70):                      # 角度は断面の中心 (0, zc) から、真上が 0
            e = float(f(t))
            r, _ = sh._row(e)
            th = np.arctan2(r[:, 0], r[:, 1] - zc)
            th[0] = 0.0
            out.append((e, float(np.interp(t, np.maximum.accumulate(th), sh.q))))
        g = spline(sh.pos(np.array(out))[::5], .03)
        q = sh.near(np.stack([S.X_TIP - g[:, 0], np.abs(g[:, 1]), g[:, 2]], 1))
        q[0, 1] = 0.0
        self.groove(q, .006, .008, ends=(0.0, None))

    # ---- 側面 ----------------------------------------------------------------------
    def side_parts(self):
        super().side_parts()
        sh = self.sh
        ln = lambda p, st=.25: sh.side(resample(np.array(p, float), st))
        # 屋根肩のボルト止めパネル: 黒い溝の下縁、客室側は斜めに上がって屋根の縁へ。縦の継ぎ目 2 本
        for f, _s, cells in S.GRILLES3:
            zb = S.E_SHOULDER[3]
            low = sh.side(resample(np.array([(f(S.B_END - .02), zb), *[(f(b), z) for b, z in S.E_PANEL]]), .30))
            top = sh.top([(f(S.E_PANEL[-1][0] - .005), S.ROOF_PANEL_Y)])
            self.groove(np.vstack([low, top]), .012, .010, "gasket")
            for b in S.E_PANEL_V:
                d = f(b)
                q0, q1 = sh.top([(d, S.ROOF_PANEL_Y)])[0, 1], sh.side([(d, zb + .008)])[0, 1]
                self.groove(np.stack([np.full(9, d), np.linspace(q0, q1, 9)], 1), .005, .006)
            for i, (b0, b1) in enumerate(cells):                   # 冷房の格子 3 枚。客室側の 1 枚は下の角が斜め
                z0, z1 = S.E_GRILLE_Z
                p = [(f(b0), z1), (f(b1), z1), (f(b1), z0), (f(b0 + (.24 if i == 0 else 0)), z0)] + ([(f(b0), z0 + .115)] if i == 0 else [])
                self.box_hole(sh.side(resample(np.array(p), .2, True)), .036, "under_dark")
                self.shoulder_grilles.append((f, b0, b1, z0, z1, i == 0))
        if S.LIVERY == "green":                                # 登場時のマークのところは、帯が切れる
            for f in S.LOGOS:
                a, c = sorted((f(S.LOGO_GAP[0]), f(S.LOGO_GAP[1])))
                q = sh.side(resample(np.array([(a, S.OLD_Z[1]), (c, S.OLD_Z[1]), (c, S.OLD_Z[3]), (a, S.OLD_Z[3])]), .3, True))
                self.border(q)
                self.areas.append((self.clip(sh.uv(q)), "blue"))
        if not S.HEAD:
            return
        d0, d1, z0, z1, dm = S.GRILLE_F                          # 運転室の後ろの吸込口
        self.groove(self.rr(d0, d1, z0, z1, .05, 5, .2), .006, .006, closed=True)
        self.groove(ln([(dm, z1 - .006), (dm, z0 + .006)]), .006, .006)
        for a, c, u, v, _n in S.SLATS_F:
            self.box_hole(self.rr(a, c, u, v, .035, 4, .2), .030, "under_dark")

    # ---- 屋根 ----------------------------------------------------------------------
    def roof(self):
        """すべり止めの塗り分け、縁の溝、冷房の格子の開口、ふた、くぼみ"""
        sh = self.sh
        ln = lambda *p: sh.top(resample(np.array(p, float), .5))
        for poly, mat in S.ANTISLIP:
            self.area(poly, mat)
        a, b = S.ROOF_EDGE
        self.groove(ln((a, S.ROOF_Y), (b - .01, S.ROOF_Y)), S.ROOF_GUTTER, .012)
        a, b = S.ROOF_INNER
        self.groove(ln((a, S.BAR_Y - .004), (b, S.BAR_Y - .004)), .006, .004, "seam")
        for q in S.AIRCONS:
            self.aircon(*q)
        for d0, d1, s in S.PITS:
            self.pit(d0, d1, s)
        for f, s in S.WELLS:
            self.well(f, s)
        for d0, d1, y in S.LIDS:
            self.groove(ln((d0, 0), (d0, y), (d1, y), (d1, 0)), .010, .006, "gap", ends=(0.0, 0.0))
        for f, e, _s in S.ENDS:
            if e.get("pit"):
                continue
            b, y = S.E_PLATE
            sg = np.sign(f(1) - f(0))
            if not S.HEAD:
                y1 = S.ROOF_PANEL_Y - .012
                a0 = S.H_LIDS[0][2] if S.HEAD else S.E_LID[2] + .02 if e.get("lid") else 0
                b1 = 3.125 if e.get("lid") else b
                self.groove(ln((f(b1), a0 * 0), (f(b1), y1)), .004, .004, "seam", ends=(0.0, None))
                if not e.get("lid"):
                    self.groove(ln((f(S.E_AC[3] + .02), y), (f(b) - .004 * sg, y)), .007, .004)
        if S.HEAD:
            self.groove(ln(*S.LID_LINE), .008, .006, "gap", ends=(0.0, 0.0))      # 運転室の上の、ねじ止めの蓋
            a, c, y0, y1, nx, ny = S.AC_F                      # 冷房の格子（左右に 1 組）
            for i in range(nx):
                for j in range(ny):
                    w, h = (y1 - y0) / nx, (c - a) / ny
                    self.box_hole(sh.top(resample(rrect(a + h * j + .022, a + h * (j + 1) - .022, y0 + w * i + .020, y0 + w * (i + 1) - .020, .02, 3), .2, True)), .075, "under_dark")
            d0, d1, y = S.H_ANT
            f = S.ENDS[-1][0]
            self.sink([(f(d0), y), (f(d1), y)], .060, "gap", "antenna_pit")

    def aircon(self, a0, a1, a2, a3):
        """屋根の冷房 [模型]: 枠の溝 2 本と、横に 4 ます・前後に 2 ますの開口（片側 2 ます）。羽根は fittings.py"""
        sh = self.sh
        y = S.E_AC_Y
        for d in (a0, a3):
            self.groove(sh.top([(d, 0), (d, .45), (d, .9), (d, S.ROOF_PANEL_Y - .012)]), .010 if d == a3 else .024, .008, ends=(0.0, None))
        g = np.sign(a2 - a1)
        for i in range(2):
            for j in range(2):
                y0, y1 = i * y / 2 + .035, (i + 1) * y / 2 - .035
                h = (a2 - a1) / 2
                d0, d1 = a1 + h * j + g * .018, a1 + h * (j + 1) - g * .018
                self.box_hole(sh.top(resample(rrect(min(d0, d1), max(d0, d1), y0, y1, .02, 3), .25, True)), .075, "under_dark")

    def build(self):
        super().build()
        return self
