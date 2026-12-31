"""車体の外板: ステンレスの側板と帯、客用扉、窓、乗務員扉、行先表示器、ルーバー、白い前面。

曲面 (shell.Shell) の展開面に境目をすべて線として引いてから三角形に分けるので、帯の境目も窓も
三角形の辺になる（画像にも boolean にも頼らない）。左側の座標で片側ずつ作り、右側は鏡像にする。
"""
import numpy as np

import shell as H
import spec as S
from lib.shapes import EYE, box, disc, lathe, tube
from lib.soup import Patch, Soup, inside, offset_loop, resample, round_corners, rrect, unit

GLASS = ("glass_side", "glass_cab", "glass_frost")
LIP = "steel_lip"


class Skin:
    def __init__(self, car, side, lite=False):
        self.car, self.side, self.lite = car, side, lite
        self.head = car in S.HEADS
        self.sh = H.Shell(self.head)
        self.w = S.side(car, side)
        self.p1 = S.P0 + S.LENGTH - S.BODY_END
        self.p0 = 0.0 if self.head else S.P0 + S.BODY_END
        k = 2.0 if lite else 1.0
        pm = S.P0 + S.D_MASK
        ps = np.arange(self.p0 + .5, self.p1 - .2, .75)
        if self.head:
            ps = np.r_[np.linspace(0, S.U1, int(16 / k)), np.linspace(S.U1, S.U2, int(8 / k))[1:], np.linspace(S.U2, pm, int(6 / k))[1:], np.arange(pm + .7, self.p1 - .2, .75)]
        ps = np.r_[self.p0, ps, self.p1]
        zs = np.r_[np.linspace(S.Z_BOT, S.Z_TUCK, 6 if lite else 12), np.linspace(S.Z_TUCK, 3.22, 4 if lite else 8)[1:]]
        v0 = H.v_of(3.22)
        vs = np.r_[H.v_of(zs), v0 + (H.VMAX - v0) * np.r_[np.linspace(0, .24, 5 if lite else 11)[1:], np.linspace(.24, 1, int(18 / k))[1:]]]
        self.patch = Patch(np.unique(np.round(ps, 6)), np.unique(np.round(vs, 6)), .008 * k, rows_from=pm if self.head else self.p0)
        self.regs, self.skin, self.glass = [], Soup(), Soup()
        self.zones = []
        for r, q, front in S.zones(car, side):
            q = np.array(q, float)
            if front:
                q = H.face(resample(np.clip(q, [0, 0], [S.U1 + .03, 9]), .04, True))
            self.zones.append((r, q))
        pr = S.P0 + (S.D_MASK if self.head else 0) - (0 if self.head else 1)
        zr = float(np.interp(1.17, H.SEC[::-1, 0], H.SEC[::-1, 1]))         # 肩と屋根の布の境
        self.v_roof = H.v_of(zr)
        self.roof = np.array([(pr, 3.236), (40, 3.236), (40, 3.7), (pr, 3.7)])
        self.top = np.array([(pr, zr), (40, zr), (40, 3.7), (pr, 3.7)])

    # ---- 塗り分け -----------------------------------------------------------------
    def paint(self, pz):
        """点 (p, z) の色の役割"""
        pz = np.asarray(pz, float).reshape(-1, 2)
        out = np.full(len(pz), "steel_body", dtype=object)
        for role, q in self.zones:
            out[inside(q, pz)] = role
        return out

    def _zone_lines(self):
        for q in [resample(q, .12 if self.head else .6, True) for _r, q in self.zones] + [self.roof, self.top]:
            a = q
            e = lambda t: (t[:, 0] <= self.p0 + 1e-6) | (t[:, 0] >= self.p1 - 1e-6) | (t[:, 1] >= S.Z_TOP - 1e-6) | (t[:, 1] <= S.Z_BOT + 1e-6)
            b = np.roll(a, -1, 0)
            c = self.clip(a)
            out = e(a) & e(b)                              # 範囲の中に入っている連なりだけを引く
            run, n = [], len(a)
            st = int(np.argmax(out)) + 1 if out.any() else 0
            for i in range(st, st + n + (0 if out.any() else 1)):
                i %= n
                if not run:
                    run = [c[i]]
                if out[i]:
                    if len(run) > 1:
                        self.patch.line(np.array(run))
                    run = []
                else:
                    run.append(c[(i + 1) % n])
            if len(run) > 1:
                self.patch.line(np.array(run))

    # ---- 下請け -------------------------------------------------------------------
    def clip(self, pz):
        pz = np.array(pz, float)
        return np.stack([np.clip(pz[:, 0], self.p0, self.p1), H.v_of(np.clip(pz[:, 1], S.Z_BOT, S.Z_TOP))], 1)

    def border(self, pz, closed=True):
        uv = self.clip(pz)
        self.patch.line(uv, closed)
        return uv

    def region(self, pz, what):
        """what: "void" = 穴、("mat", 材質, 深さ)、("paint", 深さ)"""
        self.regs.append((self.border(pz), what))

    def strip(self, a, da, b, db, mat, sg=1, closed=True, soup=None):
        """線 a（深さ da）と線 b（深さ db）の間の面。sg = 1: くぼみの壁、-1: 出っ張りの外側"""
        a, b = np.asarray(a, float), np.asarray(b, float)
        A, B, N = self.sh.at(a, da), self.sh.at(b, db), self.sh.normal(a)
        i = (np.arange(len(a)) + 1) % len(a) if closed else np.minimum(np.arange(len(a)) + 1, len(a) - 1)
        j = np.arange(len(a)) - 1 if closed else np.maximum(np.arange(len(a)) - 1, 0)
        t = unit(A[i] - A[j])
        area = np.sum(a[:, 0] * np.roll(a[:, 1], -1) - np.roll(a[:, 0], -1) * a[:, 1]) if closed else 1
        inw = np.cross(N, t) * (1 if area > 0 else -1)              # 輪の内側へ向く
        d = B - A
        if np.abs(d).max() < 1e-9:
            return
        n = unit(np.cross(t, np.where(np.linalg.norm(d, axis=1, keepdims=True) < 1e-9, N, d)))
        ref = N + inw * sg
        n *= np.sign(np.einsum("ij,ij->i", n, ref))[:, None]
        T = H.tex(self.car, a[:, 0], H.v_of(a[:, 1]))
        if mat == "paint":
            mat = self.paint(.5 * (a + np.roll(a, -1, 0)) if closed else .5 * (a[1:] + a[:-1]))
        (soup or self.skin).quads(A, B, n, T, mat, closed)

    def groove(self, pz, w=.006, depth=.006, mat="gap", closed=False):
        """線に沿った継ぎ目（細い溝）"""
        pz = np.asarray(pz, float)
        if closed:
            a, b = offset_loop(pz, -w / 2), offset_loop(pz, w / 2)
            self.regs.append((self.border(a), ("mat", mat, 0.0)))
            self.regs.append((self.border(b), "keep"))
            return
        t = unit(np.gradient(pz, axis=0))
        n = np.stack([-t[:, 1], t[:, 0]], 1) * w / 2
        self.region(np.vstack([pz + n, (pz - n)[::-1]]), ("mat", mat, 0.0 if self.lite else depth))

    def rr(self, a, b, z0, z1, r, n=7, step=.25):
        """角の丸い四角。r は 1 つか、(左下, 右下, 右上, 左上)"""
        return self.split(resample(round_corners([(a, z0), (b, z0), (b, z1), (a, z1)], r, 3 if self.lite else n), step, True))

    def split(self, lp):
        """塗り分けの高さで点を足す（開口の壁の色が、外板の境目とそろう）"""
        if not self.head:
            return lp
        for z in sorted({round(p[1], 4) for r, q in self.zones for p in q if len(q) == 4}):
            a, b = lp[:, 1] - z, np.roll(lp[:, 1], -1) - z
            k = np.where(a * b < -1e-9)[0]
            if len(k):
                f = (a[k] / (a[k] - b[k]))[:, None]
                lp = np.insert(lp, k + 1, lp[k] * (1 - f) + np.roll(lp, -1, 0)[k] * f, 0)
        return lp

    def rolled(self, lp, prof, mat):
        """開口のふちの丸い折り返し。prof = [(外への広がり, 深さ)]。外側から順に"""
        q = [(offset_loop(lp, -o), d) for o, d in prof]
        for (a, da), (b, db) in zip(q[:-1], q[1:]):
            self.strip(a, da, b, db, mat)
        return q[0][0]

    def rim(self, loop, w, up, mat=LIP, base=0.0):
        """窓のまわりの、浮き出た押さえの枠。外側の輪郭を返す"""
        o = offset_loop(loop, -w)
        m1, m2 = offset_loop(loop, -w * .72), offset_loop(loop, -w * .25)
        self.strip(o, base, m1, base - up, mat, -1)
        self.strip(m1, base - up, m2, base - up, mat)
        self.strip(m2, base - up, loop, base + up * .2, mat)
        return o

    def pane(self, loop, gmat, rubber=.022, depth=.010, base=0.0, reveal=.06, rmat="lining", seal="gasket"):
        """枠の内側の黒いゴムとガラス。loop = 枠の内側の輪郭（すでに穴になっている）"""
        b = offset_loop(loop, rubber)
        d = base + depth
        self.regs.append((self.border(b), ("mat", gmat, base if self.lite else d)))
        if self.lite:
            return b
        self.strip(loop, base + .001, b, d - .002, seal)
        self.strip(b, d - .002, b, d + .002, seal)
        if reveal:
            self.strip(b, d + .003, b, d + reveal, rmat)
        return b

    # ---- 客用扉 -------------------------------------------------------------------
    def door(self, d):
        """両開き扉: 平らな枠、丸く折り返した開口、55 mm 奥の扉、ふみ段の板"""
        h, z0, z1 = S.DOOR
        f, f0, f1 = S.FRAME
        c, dp = d + S.P0, .050
        lp = self.rr(c - h, c + h, z0, z1, (.045, .045, .115, .115), 7, .2)
        if self.lite:
            self.region(lp, ("mat", "door_out", dp))
            self.strip(lp, 0, lp, dp, LIP)
        else:
            self.groove(self.rr(c - f, c + f, f0, f1, (.004, .004, .05, .05), 4), .0045, closed=True)
            prof = [(.034, 0), (.026, -.0035), (.016, -.003), (.007, .004), (.001, .016), (0, .030), (0, dp)]
            self.region(offset_loop(lp, -.034), "void")
            self.rolled(lp, prof, LIP)
            self.regs.append((self.border(lp), ("mat", "door_out", dp)))
            zz = np.r_[z0 + .004, np.linspace(z0 + .1, z1 - .1, 9), z1 - .004]
            self.groove(np.stack([np.full(11, c), zz], 1), .022, dp - .004, "gasket")
            q = self.rr(c - h - .02, c + h + .02, f0 + .008, z0 - .028, .004, 2)      # ふみ段の下の板
            self.region(q, ("mat", LIP, -.004))
            self.strip(q, 0, q, -.004, LIP, -1)
        a, b, w0, w1, r = S.DOOR_WIN
        for s in (-1, 1):
            q = sorted((c + s * a, c + s * b))
            q = self.rr(*q, w0, w1, r)
            if not self.lite:
                self.region(self.rim(q, .024, .0045, LIP, dp), "void")
            self.pane(q, "glass_side", .015, .007, dp, .028, "steel")
        y = float(H.half(z0))
        box(self.skin, (10 - d, y - .020, z0 - .008), EYE, (h - .004, .038, .009), "steel", .003)
        if self.lite:
            return
        for s in (-1, 1):                                  # 下の戸当たり
            box(self.skin, (10 - d + s * .10, y - .042, z0 + .012), EYE, (.045, .010, .012), "steel", .003)
        s = -1 if self.side == "R" else 1                  # 押しボタン（外から見て扉の右）と、矢印の札
        for zc, rr_ in ((2.050, .046),):
            P, N = self.sh.at((c + s * .80, zc)), self.sh.normal((c + s * .80, zc))
            lathe(self.skin, P, N, [(rr_, 0), (rr_, .004), (rr_ - .012, .012), (.026, .013), (.025, .017), (.021, .018), (.020, .014)], "tag_yellow", 24)
            lathe(self.skin, P, N, [(.025, .0135), (.025, .0185), (.021, .0185), (.020, .015)], "button_ring", 20)
            disc(self.skin, P + N * .013, N, .0205, "steel", 18, .004, .001)

    # ---- 窓 -----------------------------------------------------------------------
    def window(self, a, b, bar):
        """1 枚窓。bar = 桟の位置 (d)。桟のある窓は、広いほうが下へ開く"""
        z0, z1 = S.Z_WIN
        a, b = a + S.P0, b + S.P0
        lp = self.rr(a, b, z0, z1, S.R_WIN, 8)
        dp = .026
        if self.lite:
            self.region(lp, ("mat", "glass_side", .012))
            self.strip(lp, 0, lp, .012, LIP)
        else:
            self.region(self.rim(lp, .038, .0055), "void")
            self.strip(lp, .001, offset_loop(lp, .004), dp - .004, LIP)
            self.pane(offset_loop(lp, .004), "glass_side", .012, .004, dp - .004, .084)
        if bar:
            y = float(H.half(2.4)) - (.013 if self.lite else dp)
            box(self.skin, (10 - bar, y + .002, .5 * (z0 + z1)), EYE, (.021, .009, (z1 - z0) / 2 - .012), "sash", .003)
            if not self.lite:
                box(self.skin, (10 - bar, y - .034, .5 * (z0 + z1)), EYE, (.017, .024, (z1 - z0) / 2 - .012), "sash", .003)

    def louver(self, a, b):
        """外気の取り入れ口（横長のすき間 5 段）"""
        a, b = a + S.P0, b + S.P0
        z0, z1 = 3.052, 3.214
        o = self.rr(a, b, z0, z1, .006, 2)
        self.region(o, ("mat", "steel_body", -.003 if not self.lite else 0))
        if self.lite:
            for k in range(4):
                z = z0 + .032 + k * .033
                self.region(self.rr(a + .03, b - .03, z - .006, z + .006, .002, 1), ("mat", "gap", .003))
            return
        self.strip(o, 0, o, -.003, LIP, -1)
        n = 5
        for k in range(n):
            z = z0 + .026 + k * .0275
            q = self.rr(a + .028, b - .028, z - .0085, z + .0085, .004, 2)
            self.region(q, "void")
            self.strip(q, -.003, q, .020, "steel_dark")
            self.skin.polygon(self.sh.at(q, .020), [0, 1, 0], None, "gap")
            y = float(H.half(z))
            box(self.skin, (10 - .5 * (a + b) + S.P0, y - .004, z + .003), np.array([[1, 0, 0], [0, .8, -.6], [0, .6, .8]]), ((b - a) / 2 - .030, .010, .0012), "steel_body")

    def led(self, a, b):
        """側面の行先表示器"""
        z0, z1 = S.Z_LED
        lp = self.rr(a + S.P0, b + S.P0, z0, z1, .028, 5)
        if self.lite:
            self.region(lp, ("mat", "dest_side", 0.0))
            return
        self.region(self.rim(lp, .010, .003), "void")
        b2 = offset_loop(lp, .014)
        self.strip(lp, .001, b2, .006, "gasket")
        self.regs.append((self.border(b2), ("mat", "dest_side", .008)))

    # ---- 組み立て -------------------------------------------------------------------
    def build(self):
        P0, w = S.P0, self.w
        self._zone_lines()
        if self.head:                                        # 隅の丸みは縦の線で区切る（なめらかな輪郭にする）
            vv = np.linspace(0, H.VMAX, 40 if self.lite else 90)
            for p in self.patch.us[(self.patch.us > S.U1 - .001) & (self.patch.us < P0 + S.D_MASK - .001)]:
                self.patch.line(np.stack([np.full(len(vv), p), vv], 1))
        zz = np.linspace(S.Z_BOT, 3.236, 12)
        if not self.lite:
            for d in ([.335] if not self.head else []) + [19.665]:            # 端の柱
                self.groove(np.stack([np.full(12, d + P0), zz], 1), .005, .004)
            x0, x1 = (S.D_MASK if self.head else .335) + P0 + .004, 19.66 + P0
            for r0, r1 in zip([x0] + [d + S.FRAME[0] + P0 for d in S.DOORS], [d - S.FRAME[0] + P0 for d in S.DOORS] + [x1]):
                if self.head and r0 == x0:                 # 乗務員扉の両側
                    self.region(self.rr(x0, S.CREW[0] - .045 + P0, S.Z_BOT - .05, .984, .001, 1), ("mat", LIP, 0.0))
                    r0 = S.CREW[1] + .045 + P0
                self.region(self.rr(r0 + .006, r1 - .006, S.Z_BOT - .05, .984, .001, 1), ("mat", LIP, 0.0))     # 裾の細い板
        if self.head:
            self.groove(np.stack([np.full(24, S.D_MASK + P0), np.linspace(S.Z_BOT, 3.6, 24)], 1), .008, .008, "gap")
            self.cab()
        for d in S.DOORS:
            self.door(d)
        for q in w["win"]:
            self.window(*q)
        for q in w["louver"]:
            self.louver(*q)
        for q in w["led"]:
            self.led(*q)
        if not self.lite:
            self.panels()
        self.finish()
        return self

    def cab(self):
        """前面窓、貫通路と連結器の切り欠き、裾の段、乗務員扉"""
        P0 = S.P0
        f = lambda q, step=.05: H.face(resample(q, step if not self.lite else .14, True))
        g = round_corners(S.GLASS, [.045, .055] + [.12] * 6 + [.03], 3 if self.lite else 5)
        lp = f(g)
        self.region(lp, ("mat", "sash", 0.0) if self.lite else "void")
        if self.lite:
            self.pane(lp, "glass_cab", .012)
        else:                                              # 枠: 黒い面から少しくぼみ、細い銀の線が 1 本
            a, b = offset_loop(lp, .010), offset_loop(lp, .015)
            self.strip(lp, 0, a, .004, "black")
            self.strip(a, .004, b, .004, "frame_line")
            self.pane(b, "glass_cab", .012, .004, .004, .062, "cab_dark")
        e = S.LED                                            # 行先表示の箱が入る穴
        self.region(H.face([(0, e["z0"] + .008), (e["half"] - .008, e["z0"] + .008), (e["half"] - .008, e["z1"] - .012), (0, e["z1"] - .008)]), "void")
        w = S.FDOOR["half"] - .010
        zt = S.FDOOR["z1"] - .008
        self.region(np.vstack([H.face([(0, zt), (w * .5, zt), (w, zt)]), H.face([(w, z) for z in np.linspace(zt, S.Z_BOT + .02, 14)[1:]]), H.face([(w, S.Z_BOT - .1)]), [(0, S.Z_BOT - .1)]]), "void")
        q = f(np.array(S.LEDGE), .1)                       # 裾の段: 上がくぼみ、下が張り出す
        if not self.lite:
            self.region(q, ("paint", .026))
            self.strip(q, 0, q, .026, "paint")
        c0, c1, z0, z1 = S.CREW
        lp = self.rr(P0 + c0, P0 + c1, z0, z1, (.006, .006, .012, .012), 3)
        dp = .042
        if self.lite:
            self.region(lp, ("mat", "door_out", dp))
            self.strip(lp, 0, lp, dp, LIP)
        else:
            self.groove(self.rr(P0 + c0 - .045, P0 + c1 + .045, .985, z1 + .045, .006, 2), .0045, closed=True)
            self.region(offset_loop(lp, -.012), "void")
            self.rolled(lp, [(.012, 0), (.007, -.003), (0, .003), (0, dp)], LIP)
            self.regs.append((self.border(lp), ("mat", "door_out", dp)))
            q = self.rr(P0 + c0 - .02, P0 + c1 + .02, .993, z0 - .028, .004, 2)
            self.region(q, ("mat", LIP, -.004))
            self.strip(q, 0, q, -.004, LIP, -1)
        w0, w1, y0, y1, r = S.CREW_WIN
        q = self.rr(P0 + w0, P0 + w1, y0, y1, r, 5)
        if not self.lite:
            self.region(self.rim(q, .022, .004, LIP, dp), "void")
        self.pane(q, "glass_side", .014, .006, dp, .022, "cab_wall")
        box(self.skin, (10 - .5 * (c0 + c1), float(H.half(z0)) - .016, z0 - .008), EYE, ((c1 - c0) / 2 - .003, .034, .009), "steel", .003)
        if self.lite:
            return
        m = .5 * (c0 + c1)
        for k in range(3):                                 # 扉の下の通風口
            z = 1.262 + .036 * k
            q = self.rr(P0 + m - .115, P0 + m + .115, z - .012, z + .012, .004, 2)
            self.region(q, "void")
            self.strip(q, dp, q, dp + .02, "steel_dark")
            self.skin.polygon(self.sh.at(q, dp + .018), self.sh.normal(q).mean(0), None, "gap")
        self.groove(self.rr(P0 + m - .150, P0 + m + .150, 1.232, 1.366, .008, 3), .004, closed=True, depth=0)
        P, N = self.sh.at((P0 + c1 - .115, 1.862), dp), self.sh.normal((P0 + c1 - .1, 1.862))      # 取っ手と錠
        box(self.skin, P + N * .004, EYE, (.016, .005, .062), "steel", .003)
        tube(self.skin, [P, P + N * .040, P + N * .046 + [-.02, 0, 0], P + N * .046 + [.085, 0, -.004]], .0085, "steel", 8)
        disc(self.skin, P + [0, 0, -.040], N, .010, "steel_dark", 12, .008)
        P = self.sh.at((P0 + .5 * (w0 + w1), 2.045), dp)
        disc(self.skin, P, self.sh.normal((P0 + m, 2.045)), .012, "steel_dark", 12, .004)

    def panels(self):
        """スピーカー、車側灯、点検ふた"""
        P0 = S.P0
        for c in self.w["speaker"]:
            q = self.rr(P0 + c - .115, P0 + c + .115, 3.052, 3.214, .008, 2)
            self.region(q, ("mat", "speaker", -.004))
            self.strip(q, 0, q, -.004, LIP, -1)
            y = float(H.half(3.13)) + .004
            for k in range(7):                             # 縦の細い穴の列
                box(self.skin, (10 - c + (k - 3) * .026, y, 3.133), EYE, (.0028, .0012, .058), "gap")
            for dx in (-.10, .10):
                for z in (3.064, 3.202):
                    disc(self.skin, (10 - c + dx, y, z), [0, 1, 0], .006, "bolt", 6, .002)
        for i, c in enumerate(self.w["lamp"]):
            P = self.sh.at((P0 + c, 3.135))
            box(self.skin, P, EYE, (.024, .010, .050), "steel_dark", .008)
            pts = [P + [0, .012, z] for z in (-.026, 0, .026)]
            tube(self.skin, pts, .013, "side_lamp" if i == 0 else "side_lamp_dark", 10)
        own = [(1.80, 2.045, 1.075, 1.300)] if self.head else [(.45, .72, 1.05, 1.30)]
        own += [(19.05, 19.42, 1.05, 1.30)] if self.car != "Mcp" else [(17.4, 17.75, 1.05, 1.32), (18.7, 19.2, 1.05, 1.32)]
        for a, b, z0, z1 in own:
            self.groove(self.rr(P0 + a, P0 + b, z0, z1, .010, 3, .2), .0035, closed=True)
            for x in (a + .020, b - .020):
                for z in (z0 + .020, z1 - .020):
                    disc(self.skin, self.sh.at((x + P0, z)), self.sh.normal((x + P0, z)), .007, "bolt", 6, .002)

    def finish(self):
        uv, tri = self.patch.triangulate()
        q = uv[tri]
        c = q.mean(1)
        z = H.z_of(c[:, 1])
        n = len(tri)
        mat, dep, live = np.full(n, "", object), np.zeros(n), np.ones(n, bool)
        for lp, what in self.regs:
            k = inside(lp, c)
            if what == "void":
                live[k] = False
            elif what == "keep":
                live[k], mat[k], dep[k] = True, "", 0.0
            elif what[0] == "mat":
                live[k], mat[k], dep[k] = True, what[1], what[2]
            else:
                live[k], mat[k], dep[k] = True, "", what[1]
        pz = np.stack([c[:, 0], z], 1)
        col = self.paint(pz)
        col[inside(self.roof, pz)] = "roof_side"
        col[inside(self.top, pz)] = "roof"
        m = np.where(mat == "", col, mat)
        P = self.sh.base(q[..., 0], q[..., 1])
        N = self.sh.nor(q[..., 0], q[..., 1])
        P = P - N * dep[:, None, None]
        T = H.tex(self.car, q[..., 0], q[..., 1])
        T = self.sign_uv(T, m, P)
        g = np.isin(m, GLASS)
        for soup, k in ((self.skin, live & ~g), (self.glass, live & g)):
            soup.add(P[k], N[k], T[k], m[k])

    def sign_uv(self, T, m, P):
        """側面の行先表示は、板いっぱいに画像を貼る（右側は鏡像にするので左右を入れ替える）"""
        for a, b in self.w["led"]:
            d = 10 - P[..., 0].mean(1)
            k = (m == "dest_side") & (d > a) & (d < b)
            if k.any():
                s = (10 - P[k][..., 0] - a - .014) / (b - a - .028)
                if self.side == "R":
                    s = 1 - s
                z0, z1 = S.Z_LED
                T[k] = np.stack([s, .5 * (P[k][..., 2] - z0 - .014) / (z1 - z0 - .028)], -1)               # 画像の下半分
        return T
