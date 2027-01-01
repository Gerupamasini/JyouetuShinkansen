"""床下機器。形式ごと・側ごとに、写真で見える箱の並び（d の範囲と形）を表にして組む。

見える側の写真: クモハE129 の左右、モハE129 の左右、クモハE128 の左右、モハE128 の左。モハE128 の右と、箱の奥は推定。
主な機器: SC102 主変換装置（モハ・クモハE129 と E128 の、格子のある箱）、SC103 補助電源、MH3108 電動空気圧縮機、空気だめ、汚物タンク。
"""
import math

import numpy as np

from lib.shapes import EYE, box, disc, lathe, tube
from lib.soup import Soup, unit

TOP = .940                                                  # 機器の箱の上端（吊りの金具はこの上）
B, G = "under_box", "under_new"                             # 日焼けした箱、青みの灰色の箱


class Side:
    """片側の機器。y は外向きが正（左側）。右側は鏡像にする"""

    def __init__(self, lite):
        self.s, self.lite = Soup(), lite

    def case(self, d0, d1, z0, z1=TOP - .04, y0=.50, y1=1.27, doors=(1,), tags=(), latch=True, mat=B, handles=False, hang=True, slope=0.0):
        """吊り箱: ふた（doors = 幅の比）、掛け金、黄色い札（tags = 札のあるふたの番号）。slope = 外側の下の角の欠き"""
        s, x0, x1 = self.s, 10 - d1, 10 - d0
        if slope:
            p = np.array([(y0, z0), (y1 - slope, z0), (y1, z0 + slope * .8), (y1, z1), (y0, z1)])
            a, b = (np.array([(x, y, z) for y, z in p]) for x in (x0, x1))
            t = np.roll(p, -1, 0) - p
            for i in range(5):
                n = unit([0, t[i, 1], -t[i, 0]])
                j = (i + 1) % 5
                s.add([[a[i], b[i], b[j]], [a[i], b[j], a[j]]], n, None, mat)
            s.polygon(a, [-1, 0, 0], None, mat)
            s.polygon(b, [1, 0, 0], None, mat)
        else:
            box(s, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), EYE, ((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2), mat, 0 if self.lite else .010)
        if self.lite:
            return
        w = np.cumsum([0, *doors]) / sum(doors) * (x1 - x0)
        zl = z0 + slope * .8
        for i, (a, b) in enumerate(zip(w[:-1], w[1:])):
            xa, xb = x1 - a - .014, x1 - b + .014              # ふた 1 枚: 薄い板を張り出す
            zc, hz, xm, hx = (zl + z1) / 2, (z1 - zl) / 2 - .018, (xa + xb) / 2, (xa - xb) / 2
            box(s, (xm, y1 + .007, zc), EYE, (hx, .009, hz), mat, .004)
            if latch:
                for sg in (-1, 1):                           # 上の丁番と、下の掛け金
                    x = xm + sg * (hx - .05)
                    box(s, (x, y1 + .022, z1 + .004), EYE, (.016, .014, .034), mat, .003)
                    box(s, (x, y1 + .020, zl + .045), EYE, (.012, .008, .030), "steel_dark", .003)
            if handles:                                      # 丸い座の付いた取っ手 2 つと、銘板
                for sg in (-1, 1):
                    x = xm + sg * hx * .42
                    disc(s, (x, y1 + .016, zc + hz * .45), [0, 1, 0], .026, "steel_dark", 12, .006)
                    tube(s, [(x, y1 + .018, zc + hz * .45), (x, y1 + .042, zc + hz * .40), (x, y1 + .042, zc + hz * .18)], .007, "steel", 6)
                box(s, (xm, y1 + .017, zc - hz * .10), EYE, (.055, .0015, .022), "steel")
            elif hx > .13:                                   # 縦の取っ手
                x = xb + .045
                tube(s, [(x, y1 + .016, zc - .06), (x, y1 + .034, zc - .05), (x, y1 + .034, zc + .05), (x, y1 + .016, zc + .06)], .006, "steel_dark", 5)
            if i in tags:
                box(s, (xm, y1 + .017, zc + hz * .52), EYE, (.034, .0015, .055), "tag_yellow")
        for x in (x0 + .035, x1 - .035, (x0 + x1) / 2):       # すその留めボルト
            disc(s, (x, y1 + .006, zl + .012), [0, 1, 0], .009, "bolt", 6, .014)
        if hang:
            for x in np.linspace(x0 + .10, x1 - .10, max(2, int((x1 - x0) / .55) + 1)):
                box(s, (x, y1 - .10, (z1 + 1.0) / 2), EYE, (.022, .045, (1.0 - z1) / 2 + .01), "under", .003)
                tube(s, [(x, y1 - .04, z1 - .01), (x, y1 - .04, 1.0)], .010, "steel_dark", 6)

    def inverter(self, d0, d1, dg, z0=.33, z1=TOP - .02, rear=False):
        """主変換装置の冷却器: 前後の面がひし形の網、外側に 3×3 の白い格子、下の角が斜めに欠けた箱。dg = 格子の範囲"""
        s, x0, x1, y1 = self.s, 10 - d1, 10 - d0, 1.22
        c = .20
        p = np.array([(.50, z0), (y1 - c, z0), (y1, z0 + c), (y1, z1), (.50, z1)])
        a, b = (np.array([(x, y, z) for y, z in p]) for x in (x0, x1))
        t = np.roll(p, -1, 0) - p
        for i in range(5):
            j = (i + 1) % 5
            s.add([[a[i], b[i], b[j]], [a[i], b[j], a[j]]], unit([0, t[i, 1], -t[i, 0]]), None, "under")
        s.polygon(a, [-1, 0, 0], None, "mesh")
        s.polygon(b, [1, 0, 0], None, "mesh")
        g0, g1 = 10 - dg[1], 10 - dg[0]                       # 白い格子
        zc, hz = (z0 + c + z1) / 2 + .02, (z1 - z0 - c) / 2 - .02
        box(s, ((g0 + g1) / 2, y1 + .010, zc), EYE, ((g1 - g0) / 2, .012, hz), "fin", 0 if self.lite else .003)
        w, h = (g1 - g0 - .06) / 3, (2 * hz - .06) / 3
        for i in range(3):
            for k in range(3):
                xc, zz = g0 + .03 + (i + .5) * w, zc - hz + .03 + (k + .5) * h
                box(s, (xc, y1 + .023, zz), EYE, (w / 2 - .018, .001, h / 2 - .014), "gap")
                if self.lite:
                    continue
                for q in range(4):                             # 冷却ひれ
                    box(s, (xc + (q - 1.5) * w * .19, y1 + .026, zz), EYE, (w * .045, .004, h / 2 - .016), "fin")
        if self.lite:
            return
        for x, sg in ((x0, -1), (x1, 1)):                      # 前後の面の網（斜めの格子）
            n = 7
            for q in range(-n, n + 1):
                for tilt in (-1, 1):
                    pts = []
                    for u in np.linspace(0, 1, 25):
                        y, z = .52 + u * (y1 - .54), .5 * (z0 + z1) + tilt * ((u - .5) * (y1 - .54)) + q * .085
                        if z0 + .02 < z < z1 - .02 and z > z0 + (y - (y1 - c)) + .02:
                            pts.append((x + sg * .004, y, z))
                    if len(pts) > 2:
                        tube(s, [pts[0], pts[-1]], .008, "under", 4, False)
        for x in (x0 + .03, x1 - .03):
            box(s, (x, y1 + .006, (z0 + z1) / 2 + .08), EYE, (.012, .008, (z1 - z0) / 2 - .10), "under", .003)
        for x in np.linspace(x0 + .15, x1 - .15, 3):
            box(s, (x, 1.12, .97), EYE, (.022, .045, .04), "under", .003)

    def awning(self, d0, d1):
        """台形のひさし（冷却風の取り入れ口の上）"""
        z = .985
        p = np.array([(10 - d0, 1.02, z), (10 - d1, 1.02, z), (10 - d1 + .22, 1.36, z - .16), (10 - d0 - .22, 1.36, z - .16)])
        self.s.polygon(p, [0, .4, 1], None, B)
        self.s.polygon(p - [0, 0, .012], [0, -.4, -1], None, "under")
        self.s.polygon(np.array([p[2], p[3], p[3] - [0, 0, .03], p[2] - [0, 0, .03]]), [0, 1, 0], None, B)

    def louvers(self, d0, d1, z0=.30, z1=.80, y1=1.24):
        """縦 2 列・横 2 段のよろい戸の箱。下の段は斜め内側へ折れる"""
        s, x0, x1 = self.s, 10 - d1, 10 - d0
        self.case(d0, d1, z0, z1, y1=y1, doors=(1,), latch=False, slope=.16)
        w = (x1 - x0) / 2
        for i in range(2):
            xc = x0 + (i + .5) * w
            for zc, h in ((z1 - .115, .085), (z1 - .295, .075)):
                box(s, (xc, y1 + .018, zc), EYE, (w / 2 - .035, .002, h), "gap")
                if self.lite:
                    continue
                for z in np.arange(zc - h + .012, zc + h, .024):
                    box(s, (xc, y1 + .023, z), np.array([[1, 0, 0], [0, .8, -.6], [0, .6, .8]]), (w / 2 - .035, .008, .002), B)

    def tank(self, d0, d1, z, r, y=.98, mat="under"):
        """空気だめ: 両端が丸い円筒、締め帯"""
        x0, x1 = 10 - d1, 10 - d0
        e = r * .45
        prof = [(0, 0)] + [(r * math.sin(a), e * (1 - math.cos(a))) for a in np.radians([25, 50, 75, 90])]
        prof += [(q, x1 - x0 - t) for q, t in prof[::-1]]
        lathe(self.s, (x0, y, z), [1, 0, 0], prof, mat, 12 if self.lite else 24)
        if self.lite:
            return
        for x in (x0 + e + .10, x1 - e - .10):
            lathe(self.s, (x - .02, y, z), [1, 0, 0], [(r + .006, 0), (r + .006, .04)], "steel_dark", 24)
            for dy in (-1, 1):
                tube(self.s, [(x, y + dy * (r + .004), z), (x, y + dy * (r + .004), 1.0)], .010, "steel_dark", 6)
        tube(self.s, [(x0 + .02, y, z), (x0 - .08, y, z), (x0 - .12, y - .05, z + .10), (x0 - .12, y - .05, .98)], .013, "conduit", 6)
        lathe(self.s, ((x0 + x1) / 2, y, z - r - .05), [0, 0, 1], [(0, 0), (.018, 0), (.018, .06)], "brass", 8)

    def can(self, d, z0, z1, r, y=1.10, mat=B):
        """立てた円筒（除湿装置、ちりこしなど）"""
        lathe(self.s, (10 - d, y, z0), [0, 0, 1], [(0, 0), (r * .6, 0), (r, .03), (r, z1 - z0 - .03), (r * .8, z1 - z0), (0, z1 - z0)], mat, 10 if self.lite else 20)
        if not self.lite:
            lathe(self.s, (10 - d, y, .5 * (z0 + z1)), [0, 0, 1], [(r + .006, 0), (r + .006, .03)], "steel_dark", 20)
            tube(self.s, [(10 - d, y, z1), (10 - d, y, .99)], .012, "conduit", 6)

    def cocks(self, d, z=.66, n=3, y=1.20):
        """だいだい色の柄のコックの集まり"""
        if self.lite:
            box(self.s, (10 - d, y, z), EYE, (.10, .04, .08), "cock")
            return
        for i in range(n):
            c = np.array([10 - d + (i - (n - 1) / 2) * .085, y - .02, z + .03 * (i % 2)])
            tube(self.s, [c + [0, -.10, .22], c + [0, -.02, .16], c, c + [0, 0, -.10]], .013, "conduit", 6)
            lathe(self.s, c + [0, 0, 0], [0, 1, 0], [(0, -.03), (.026, -.03), (.026, .025), (0, .025)], "steel_dark", 10)
            tube(self.s, [c + [0, .030, 0], c + [.030, .048, -.035], c + [.050, .050, -.085]], [.012, .011, .010], "cock", 6)

    def valves(self, d0, d1, n=4):
        """弁のならぶ枠: 管、弁の箱、曲がった空気管"""
        s = self.s
        x0, x1 = 10 - d1, 10 - d0
        for z in (.86, .56):
            box(s, ((x0 + x1) / 2, 1.02, z), EYE, ((x1 - x0) / 2, .022, .018), "under")
        for i in range(n):
            x = x0 + (i + .5) * (x1 - x0) / n
            box(s, (x, 1.12, .68 - .05 * (i % 2)), EYE, (.050, .060, .075), "under" if i % 2 else B, 0 if self.lite else .008)
            if self.lite:
                continue
            lathe(s, (x, 1.12, .75 - .05 * (i % 2)), [0, 0, 1], [(.036, 0), (.036, .05), (.020, .06), (.020, .09), (0, .09)], "steel_dark", 12)
            tube(s, [(x, 1.18, .66), (x + .02, 1.22, .60), (x + .06, 1.20, .50), (x + .12, 1.10, .46), (x + .16, 1.0, .52), (x + .16, 1.0, .95)], .012, "conduit", 6)

    def fuses(self, d0, d1):
        """奥まった高圧の箱: 太い電線と、黄色い札の付いたふた"""
        s, x0, x1 = self.s, 10 - d1, 10 - d0
        box(s, ((x0 + x1) / 2, .80, .64), EYE, ((x1 - x0) / 2, .30, .27), "under")
        box(s, ((x0 + x1) / 2 - .06, 1.18, .52), EYE, ((x1 - x0) / 2 - .10, .06, .13), B, 0 if self.lite else .008)
        box(s, ((x0 + x1) / 2 - .06, 1.14, .895), EYE, ((x1 - x0) / 2 - .10, .10, .012), B)
        if self.lite:
            return
        for i in range(3):
            x = x0 + .22 + i * .20
            lathe(s, (x, 1.14, .66), [0, 0, 1], [(.034, 0), (.034, .06), (.024, .065), (.024, .15), (.034, .155), (.034, .21)], "steel_dark", 12)
        box(s, ((x0 + x1) / 2, 1.20, .775), EYE, (.045, .0015, .055), "tag_yellow")
        for k in range(3):
            y = 1.10 + .03 * k
            tube(s, [(x1 - .05, y, .97), (x1 - .02, y + .02, .85), (x1 - .06, y + .03, .74), (x1 - .16, y + .02, .70)], .017, "hose", 7)

    def loops(self, d0, d1, n=5):
        """台車へ下がる主電動機の太い電線"""
        if self.lite:
            return
        t = np.linspace(0, 1, 13)
        for i in range(n):
            x = 10 - d0 - (d1 - d0) * (i + .5) / n
            y = .72 + .07 * (i % 4)
            q = np.stack([x - .26 * t + .05 * np.sin(np.pi * t), np.full(13, y), .98 - .52 * np.sin(np.pi * t) ** .8 - .10 * t], 1)
            tube(self.s, q, .024, "hose", 8)

    def pipes(self, d0, d1):
        """側ばりのすぐ内側を通る電線管と空気管"""
        if self.lite:
            return
        for y, z, r in ((1.24, .975, .013), (1.19, .955, .010), (1.14, .975, .016)):
            tube(self.s, [(10 - d1, y, z), (10 - d0, y, z)], r, "conduit", 6)
        for d in np.arange(d0 + .2, d1, .62):
            box(self.s, (10 - d, 1.19, .985), EYE, (.014, .080, .012), "under", .003)


def _right(R, sand):
    """クモハE129・モハE129 の右: 高圧の箱が並ぶ"""
    R.pipes(4.6, 15.2)
    if sand:
        R.cocks(5.40, .70)
        R.case(4.95, 5.20, .52, .90, y1=1.10, latch=False)
    R.awning(5.80, 7.73)
    R.louvers(5.78, 7.10)
    R.case(7.75, 9.27, .36, y1=1.02, latch=False)
    R.fuses(8.04, 8.99)
    R.case(9.28, 10.81, .335, doors=(1, 1, 1), tags=(0, 1, 2))
    R.case(11.00, 11.81, .335, doors=(1, 1), tags=(0, 1))
    R.case(11.96, 12.79, .335)
    R.tank(12.86, 14.55, .62, .215, .92)
    R.loops(15.0, 15.9)


def _left(L):
    """クモハE129・モハE129 の左: 主変換装置 2 組"""
    L.pipes(4.6, 15.2)
    L.case(4.67, 5.50, .46, .82, y1=1.08, doors=(1, 1))
    L.valves(5.60, 6.35, 3)
    L.case(6.40, 6.98, .50, .88, y1=1.16)
    L.case(7.03, 7.72, .36, mat=G, handles=True, latch=False)
    L.case(7.74, 8.33, .36, y1=1.24, latch=False)
    L.inverter(8.36, 10.18, (9.11, 10.15))
    L.inverter(10.32, 12.15, (11.18, 12.12))
    L.case(12.20, 12.60, .42, .90, y1=1.05, latch=False, tags=(0,))
    for z in (.46, .60, .74):
        if not L.lite:
            tube(L.s, [(10 - 12.62, 1.02, z), (10 - 13.30, 1.02, z), (10 - 13.32, 1.0, .97)], .024, "hose", 8)
    L.case(13.33, 13.95, .36, doors=(1, 1), mat=G)
    L.loops(14.6, 15.6, 4)


def _mc(L, R):
    _left(L)
    _right(R, True)


def _m(L, R):
    _left(L)
    _right(R, False)


def _mp(L, R):
    L.pipes(4.6, 15.2)
    L.case(6.40, 8.65, .62, .92, y1=1.24, doors=(1, 1.6), latch=False)
    L.can(10.35, .42, .90, .085)                              # 圧縮機のまわり
    L.valves(10.5, 11.5, 3)
    lathe(L.s, (10 - 11.35, .72, .60), [1, 0, 0], [(0, 0), (.17, 0), (.20, .04), (.20, .52), (.17, .56), (0, .56)], B, 12 if L.lite else 24)
    L.cocks(10.95, .58)
    L.can(12.12, .46, .90, .12)
    L.can(12.52, .52, .90, .08)
    L.case(13.59, 14.99, .335, .93)
    L.tank(15.02, 15.95, .60, .235, .86)
    R.pipes(4.6, 15.2)                                        # 右は写真がなく、推定
    R.case(6.40, 7.90, .62, .92, y1=1.24, latch=False)
    R.tank(8.30, 10.10, .62, .20)
    R.valves(10.4, 11.5, 4)
    R.can(11.80, .46, .90, .10)
    R.case(12.40, 13.70, .36, doors=(1, 1))
    R.loops(14.6, 15.6, 4)


def _mcp(L, R):
    L.pipes(4.6, 15.2)
    L.can(4.55, .46, .90, .17)
    L.valves(5.0, 6.05, 4)
    L.can(6.62, .42, .92, .15)
    L.cocks(6.90, .60)
    L.can(7.02, .50, .90, .07)
    L.valves(7.20, 8.0, 3)
    L.case(8.04, 11.08, .32, doors=(3.4, .75, .75), tags=(1,), y1=1.29)
    L.case(11.12, 13.09, .335, doors=(1.3, .7), y1=1.27)
    L.case(13.40, 14.30, .52, .90, y1=1.10, latch=False)
    L.loops(14.6, 15.6, 4)
    L.case(17.55, 18.25, .50, .86, y1=1.12, latch=False)
    R.pipes(4.6, 15.2)
    R.case(4.43, 4.98, .52, .90, y1=1.12, latch=False)
    R.cocks(5.45, .70)
    R.case(5.62, 6.32, .36, handles=True, latch=False)
    R.case(6.83, 7.82, .345, mat=G, latch=False)
    R.inverter(7.95, 9.75, (8.55, 9.72))
    R.case(9.78, 10.48, .36, doors=(1, 1), tags=(1,), mat=G)
    R.case(10.91, 12.35, .345, handles=True, latch=False)
    R.case(12.90, 13.95, .38, doors=(1, 1), mat=G)
    R.loops(14.6, 15.4, 3)
    # 便所の汚物タンクと、その後ろの小さな箱
    lathe(R.s, (10 - 18.28, .74, .66), [1, 0, 0], [(0, 0), (.15, 0), (.23, .05), (.23, .55), (.15, .60), (0, .60)], "under", 12 if R.lite else 24)
    if not R.lite:
        for d in (17.85, 18.13):
            lathe(R.s, (10 - d, .74, .66), [1, 0, 0], [(.238, 0), (.238, .03)], "steel_dark", 24)
        tube(R.s, [(10 - 17.72, .86, .50), (10 - 17.62, 1.02, .42), (10 - 17.62, 1.14, .42)], .034, "steel_dark", 10)
        tube(R.s, [(10 - 18.0, .74, .88), (10 - 18.0, .74, 1.0)], .05, "conduit", 10)
    R.case(18.42, 19.12, .42, .84, y1=1.16, mat=G, latch=False)


def build(car, lite=False):
    L, R = Side(lite), Side(lite)
    {"Mc": _mc, "Mp": _mp, "M": _m, "Mcp": _mcp}[car](L, R)
    out = Soup().merge(L.s).merge(R.s.mirrored())
    if not lite:                                             # 中央を通る管
        for y, r in ((-.18, .025), (.12, .018), (.24, .016), (-.32, .016)):
            tube(out, [(-4.8, y, .90), (4.9, y, .90)], r, "conduit", 6)
    return out
