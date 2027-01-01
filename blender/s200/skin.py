"""200 系の外板: 塗り分け、前面窓、灯火、鼻先のカバー、扉、窓、吸い込み口、台車の切り欠き。

E2 系の外板（../e2/body.py）と同じく、曲面の上にすべての境目を線として引いてから三角形に分ける。先頭部と塗り分けを差し替える。
"""
import hashlib
import os
import tempfile

import numpy as np

import hull
import spec as S
import surf
from common import e2
from lib.soup import Patch, Soup, inside, resample, round_corners, rrect, unit
from surf import SMEAN

body = e2("body")
spline, grid_q = body.spline, body.grid_q
GLASS = ("glass_side", "glass_cab", "glass_lamp", "led", "sign")
CUT = S.NOSE_SEAM[0][0]                                     # 前の部分のスカートは別に作る（skirt.py）。ここより前の外板は裾まで


class Shell(surf.Shell):
    """曲面の表。先頭車は運転台の折れ目のために細かくし、計算した結果を一時フォルダに取っておく"""

    def __init__(self):
        key = hashlib.sha1()
        for n in ("hull.py", "shape.json"):
            key.update(open(os.path.join(os.path.dirname(os.path.abspath(hull.__file__)), n), "rb").read())
        f = os.path.join(tempfile.gettempdir(), f"s200_{key.hexdigest()[:12]}_{hull.KIND}{int(S.HEAD)}{S.LENGTH:.2f}.npz")
        if not S.HEAD:
            super().__init__(nq=420)
            return
        keep = hull.section
        try:
            c = np.load(f)["sec"]
            hull.section = lambda *a, **k: c
        except (OSError, KeyError):
            def fn(h, d, n, rays):
                out = np.concatenate([keep(h, q, n, rays) for q in np.array_split(d, 24)])
                np.savez(f"{f}.{os.getpid()}.npz", sec=out)
                os.replace(f"{f}.{os.getpid()}.npz", f)
                return out
            hull.section = fn
        try:
            super().__init__(420, 1020, 640)
        finally:
            hull.section = keep


def grid_d(k):
    rear = np.linspace(hull.END if S.HEAD else S.D0, S.D_END, int((30 if S.HEAD else 48) / k) + 1)
    if not S.HEAD:
        return rear
    return np.concatenate([np.linspace(0, 1, int(30 / k) + 1)[:-1] ** 2 * .6, np.arange(.6, 2.55, .045 * k), np.arange(2.55, 5.05, .028 * k), np.arange(5.05, hull.END, .050 * k), rear])


class Builder(body.Builder):
    """片側の外板。loops に窓や灯火の縁を残し、部品（fittings.py）が使う"""

    def __init__(self, side="L", k=1.0, shell=None):
        self.sh = sh = shell or Shell()
        self.side, self.S, self.k = side, S.SIDES[side], k
        self.df = grid_d(k)
        us = np.unique(np.round(sh.uv(np.stack([self.df, self.df * 0], 1))[:, 0], 7))
        vs = grid_q(sh, k, .0005 * k) * SMEAN
        self.patch = Patch(us, vs, .010 * k, float(sh.uv(np.array([[hull.END, 0.0]]))[0, 0]) if S.HEAD else us[0])
        self.umin, self.umax = us[0], us[-1]
        self.regions, self.edges, self.areas, self.screws = [], [], [], []
        self.skin, self.glass, self.loops = Soup(), Soup(), {}
        self.base = "white" if S.NEW else "cream"

    def level(self, z, d0=None, d1=None, step=.75):
        """側面の一定の高さ（または d の関数）の線"""
        d = self.rows(S.D0 if d0 is None else d0, S.D_END if d1 is None else d1, step)
        return self.sh.side(np.stack([d, z(d) if callable(z) else d * 0 + z], 1))

    # ---- 塗り分け ------------------------------------------------------------------
    @staticmethod
    def line_z(name):
        """中間車と、先頭車の後ろの方では一定の高さ"""
        return (lambda d: hull.line(name, d)) if S.HEAD else (lambda d: np.asarray(d) * 0 + float(hull.line(name, 9.0)))

    def paint_lines(self):
        """areas = [(多角形, 材質)]。下地の色の上に、順に重ねる"""
        sh = self.sh
        low = lambda b, d1=S.D_END: np.vstack([b, [(b[-1, 0], 1.0), (b[0, 0], 1.0)]])

        def area(pt, mat):
            self.areas.append((self.border(pt), mat))

        def from_nose(name):
            """先端から車端まで続く線。先端では左右がつながる"""
            f = self.line_z(name)
            if not S.HEAD:
                return self.level(f)
            t = np.linspace(0, .6, 6000)
            z = sh.pos(np.stack([t, t * 0 + 1.0], 1))[:, 2]
            k = np.where(z <= f(t))[0]
            d0 = t[k[0]] if f(0.0) < sh.pos([(0., .5)])[0, 2] else t[np.argmax(sh.pos(np.stack([t, t * 0], 1))[:, 2] >= f(t))]
            q0 = 1.0 if f(0.0) < sh.pos([(0., .5)])[0, 2] else 0.0
            d = np.concatenate([d0 + np.linspace(0, 1, 70)[1:] ** 2 * (.8 - d0), self.rows(.8, S.D_END)[1:]])
            p = np.vstack([[(d0, q0)], sh.side(np.stack([d, f(d)], 1))])
            return np.vstack([[(0.0, q0)], p]) if d0 > 1e-4 else p
        if S.NEW:
            t, b = from_nose("band_top"), from_nose("band_bottom")
            self.edges = [self.clip(sh.uv(v)) for v in (t, b)]
            area(low(t), "line")
            area(low(b), "blue")
        else:
            h = self.level(self.line_z("hem"), .30 if S.HEAD else None)
            if S.HEAD:                                       # 裾は鼻の下でスカートに隠れる。中心線まで延ばす
                h = np.vstack([[(h[0, 0], 1.0)], h])
            if S.HEAD:
                p = spline(S.BLOB, .03)
                up, dn = p[int(np.argmin(p[:, 0])):], p[:int(np.argmin(p[:, 0])) + 1][::-1]
                a = np.vstack([sh.side(up), self.level(S.BAND[1], 4.45)])
                b = np.vstack([sh.side(dn), self.level(S.BAND[0], 4.45)])
            else:
                a, b = self.level(S.BAND[1]), self.level(S.BAND[0])
            self.edges = [self.clip(sh.uv(v)) for v in (a, b, h)]
            area(np.vstack([b, a[::-1]])[:-1 if S.HEAD else None], "green14")
            area(low(h), "green14")
        # 屋根
        if S.HEAD:
            c, e = S.ROOF_D
            d = self.rows(e, S.D_END)
            edge = sh.side(np.stack([d, d * 0 + S.ROOF_Z], 1))
            cross = lambda x, y0, y1, n=12: sh.top(np.stack([np.full(n, x), np.linspace(y0, y1, n)], 1))
            q = cross(e, 0, 1.05)
            x = np.stack([np.full(8, e), np.linspace(q[-1, 1], edge[0, 1], 9)[1:]], 1)
            g = np.linspace(c, e, 9)[1:-1]
            pale = np.vstack([cross(c, 0, 1.05), sh.top(np.stack([g, g * 0 + 1.05], 1)), q[::-1]])
            area(pale, "roof_pale")
            area(np.vstack([q, x[:-1], edge, [(S.D_END, 0.0)]]), "roof")
        else:
            area(np.vstack([[(S.D0, 0.0)], self.level(S.ROOF_Z), [(S.D_END, 0.0)]]), "roof")
        if not S.NEW:
            d0 = 5.87 if S.HEAD else S.D0
            a, b = self.level(S.ROOF_Z - .0006, d0), self.level(S.ROOF_LINE, d0)
            area(np.vstack([a, b[::-1]]), "green14")

    def paint(self, c):
        out = np.full(len(c), self.base, dtype=object)
        for poly, m in self.areas:
            out[inside(poly, c)] = m
        return out

    # ---- 前面窓 -------------------------------------------------------------------
    def windscreen(self):
        (self.windscreen_n if S.NEW else self.windscreen_o)()

    def windscreen_n(self):
        """更新車: 面一の曲面ガラス。黒い目地 → 黒い縁取り → 透明な部分。正面と側面の間は黒い柱、中央に細い継ぎ目 [写真]"""
        sh = self.sh
        lo, sd, up = sh.front(S.N_LOW), sh.side(S.N_SIDE), sh.front(S.N_TOP)
        P = sh.pos(np.vstack([lo, sd, up]))
        g = spline(np.vstack([P[0] * [1, 0, 1], P[1:-1], P[-1] * [1, 0, 1]]), .03)
        out = sh.near(np.stack([S.X_TIP - g[:, 0], np.abs(g[:, 1]), g[:, 2]], 1))
        out[0, 1] = out[-1, 1] = 0.0

        def ins(w):
            r = min((sh.shift(out, s * w, False) for s in (1, -1)), key=lambda q: np.ptp(q[:, 0]))
            r[0, 1] = r[-1, 1] = 0.0
            return r
        self.loops["screen"] = out
        g0, g1 = ins(S.RIM), ins(S.RIM + .030)
        self.region(out, "void", False)
        self.region(g0, ("mat", "frit", .002), False)
        sh.wall(self.skin, out, g0, 0, -.008, "gasket", False)
        sh.wall(self.skin, g0, out, -.002, -.008, "gasket", False)
        sh.ring(self.skin, out, g0, -.0025, "gasket", False)
        # 透明な部分: 縁取りの内側の線を、柱の両端で切り分ける
        (y0, z0), (y1, z1) = S.N_PILLAR
        t = np.linspace(-.02, 1.02, 26)
        mid = sh.front(np.stack([y0 + (y1 - y0) * t, z0 + (z1 - z0) * t], 1))
        Q = sh.pos(g1)
        cut = lambda c: [int(np.argmin(np.linalg.norm(Q - sh.pos(c[[i]]), axis=1))) for i in (0, -1)]
        a, b = mid - [.004, 0], mid + [.100, 0]
        b[:, 1] = sh.near(np.stack([b[:, 0], sh.pos(mid)[:, 1] + .034, sh.pos(mid)[:, 2]], 1))[:, 1]
        i0, i1 = cut(a)
        j0, j1 = cut(b)
        c = .030                                             # 中央の縁取り
        cl, cu = sh.top([(g1[0, 0], c)])[0], sh.top([(g1[-1, 0], c)])[0]
        m = np.stack([np.linspace(cu[0], cl[0], 16)[1:-1], np.zeros(14)], 1)
        m[:, 1] = sh.top(np.stack([m[:, 0], m[:, 0] * 0 + c], 1))[:, 1]
        k = np.abs(Q[:, 1]) > c + .004
        idx = np.arange(len(g1))
        front = np.vstack([[cl], g1[k & (idx < i0 - 1)], a[1:-1], g1[k & (idx > i1 + 1)], [cu], m])
        side = np.vstack([g1[(idx > j0 + 1) & (idx < j1 - 1)], b[1:-1][::-1]])
        soft = lambda q: round_corners(q, np.where(body.corner(q), .020, 1e-4), 4)
        for key, q in (("glass", front), ("side", side)):
            uv = soft(sh.uv(q))
            uv = uv[np.linalg.norm(uv - np.roll(uv, 1, 0), axis=1) > 2e-3]
            p = sh.pt(uv)
            self.loops[key] = p
            self.region(p, ("mat", "glass_cab", .002))
        for e in (mid, b - [.006, 0]):                       # 柱の両側のガラスの継ぎ目
            self.groove(e[2:-2], .0045, .005, "gasket")
        d = np.linspace(g0[0, 0] + .004, g0[-1, 0] - .004, 24)
        p = np.vstack([np.stack([d, d * 0], 1), sh.top(np.stack([d, d * 0 + .0045], 1))[::-1]])
        self.region(p, ("mat", "gasket", .001))

    def frames_o(self):
        """平らな窓枠の角（枠の外側）。正面と側面が折れ目を共有する"""
        h = self.sh.h
        (cf, nf), (cs, ns) = h.g["front"], h.g["side"]
        pts = {k: np.array(v) for k, v in hull.shape()["points"].items()}
        on = lambda p, c, n: p - n * ((p - c) @ n)
        for k in ("OCB", "OCT"):                             # 中心線の上
            p = pts[k] * [1, 0, 1]
            pts[k] = np.array([cf[0] - ((0 - cf[1]) * nf[1] + (p[2] - cf[2]) * nf[2]) / nf[0], 0, p[2]])
        for k in ("OFB", "OFT"):                             # 2 つの面の折れ目の線の上
            A = np.array([nf, ns, np.cross(nf, ns)])
            p = pts[k]
            pts[k] = np.linalg.solve(A, [nf @ cf, ns @ cs, A[2] @ p])
        for k in ("OST", "OSB"):
            pts[k] = on(pts[k], cs, ns)
        return pts, nf, ns

    def windscreen_o(self):
        """登場時: 平らなガラスを、ねじで留めた平らな金属の枠で組む。枠とガラスは曲面によらず、正確な平面で作る [写真]"""
        sh, W = self.sh, S.O_FRAME
        P, nf, ns = self.frames_o()
        X = lambda p: np.asarray(p) * [-1, 1, 1] + [S.X_TIP, 0, 0]
        ring = [P[k] for k in ("OCB", "OFB", "OSB", "OST", "OFT", "OCT")]
        line = resample(np.array(ring), .03)
        out = sh.near(line)
        out[0, 1] = out[-1, 1] = 0.0
        out[:, 0] = line[:, 0]
        self.loops["screen"] = out
        self.region(out, "void", False)
        for w in (.007, .018, .036, .070):                   # 軒先と、窓の下のつなぎ目の丸みを拾う線
            r = max((sh.shift(out, s * w, False) for s in (1, -1)), key=lambda q: np.ptp(q[:, 0]))
            r[0, 1] = r[-1, 1] = 0.0
            self.border(body_dedup(r), False)
        E = sh.pos(out)
        nn = unit(np.gradient(X(line), axis=0))
        mid = X(np.mean(ring, 0) * [1, 0, 1])
        for A, B, mat in ((E, X(line) * 1.0, "frame_metal"),):           # 曲面と枠のわずかなすき間をふさぐ
            o = unit(np.cross(nn, sh.nor(out)))
            o *= np.sign(np.einsum("ij,ij->i", o, mid - A))[:, None]
            self.skin.quads(A, A - sh.nor(out) * .030, o, None, self.base)
        for key, ks, n, ws in (("front", ("OCB", "OFB", "OFT", "OCT"), nf, ("low", "post", "top", "bar")), ("side", ("OFB", "OSB", "OST", "OFT"), ns, ("side_low", "side_rear", "side_top", "side_post"))):
            Q = np.array([X(P[k]) for k in ks])
            n = -n * [-1, 1, 1]                              # 外向き
            self.loops["pane_" + key] = self.frame_plate(Q, n, [W[k] for k in ws], key == "front")

    def frame_plate(self, Q, n, ws, centre):
        """四角い金属の枠の板、ゴム、ガラス。Q = 外側の角（3D）、ws = 辺ごとの見付け"""
        s = self.skin
        u = unit(Q[1] - Q[0])
        v = np.cross(n, u)
        q2 = np.stack([(Q - Q[0]) @ u, (Q - Q[0]) @ v], 1)
        sg = np.sign(np.sum(q2[:, 0] * np.roll(q2[:, 1], -1) - np.roll(q2[:, 0], -1) * q2[:, 1]))

        def inset(w):
            e = unit(np.roll(q2, -1, 0) - q2)
            m = np.stack([-e[:, 1], e[:, 0]], 1) * sg
            out = []
            for i in range(4):
                a, b = m[i - 1], m[i]
                out.append(np.linalg.solve([a, b], [a @ q2[i] + w[i - 1], b @ q2[i] + w[i]]))
            return np.array(out)
        up = lambda p, h: Q[0] + p[:, :1] * u + p[:, 1:] * v + n * h
        ws = np.array(ws)
        o, i0 = q2, round_corners(inset(ws), .012, 4)
        i1, i2 = (round_corners(inset(ws + w), .012 - w * .2, 4) for w in (.0025, .014))
        oo = round_corners(inset(ws * 0), 1e-4, 4)
        t = .003
        s.quads(up(oo, t), up(i0, t), n, None, "frame_metal", True)
        c = Q.mean(0)
        side = lambda p: unit(p - c - n * np.sum((p - c) * n, 1)[:, None])
        k = len(oo) - 5 if centre else None
        A, B = up(o, t), up(o, -.030)
        for a in range(4 if not centre else 3):              # 外側の小口（中央の桟は左右がつながるので要らない）
            b = (a + 1) % 4
            s.quads(A[[a, b]], B[[a, b]], side(np.array([.5 * (A[a] + A[b])]))[0], None, "frame_metal")
        s.quads(up(i0, t), up(i1, .0005), side(up(i0, 0)) * -.7 + n * .7, None, "frame_metal", True)
        s.quads(up(i1, .0005), up(i2, -.002), n, None, "gasket", True)
        s.quads(up(i2, -.002), up(i2, -.050), -side(up(i2, 0)), None, "gasket", True)
        self.glass.polygon(up(i2, -.004), n, None, "glass_cab")
        for a in range(4):                                   # 皿ねじ
            b = (a + 1) % 4
            e = .5 * (q2 + inset(ws))
            if centre and a == 3:
                e = inset(ws - [0, 0, 0, .014])
            L = np.linalg.norm(e[b] - e[a])
            g = np.linspace(.06, L - .06, max(2, int(round(L / .16))))
            self.screws += [(up(np.array([e[a] + (e[b] - e[a]) * x / L]), t)[0], n) for x in g]
        _ = k
        return dict(origin=Q[0], u=u, v=v, n=n, glass=i2, up=up)

    # ---- 灯火・鼻先 ------------------------------------------------------------------
    def lamp(self):
        """前照灯・尾灯の丸い窓: 平らなガラスを丸い金枠で留める。中は前を向いた筒"""
        sh = self.sh
        R, r = S.LAMP_R
        q = sh.near([S.LAMP])
        c, n = sh.pos(q)[0], sh.nor(q)[0]
        for _ in range(3):                                   # 円の縁にいちばん合う平面
            a = unit(np.cross(n, [0, 0, 1.0]))
            b = np.cross(a, n)
            th = np.linspace(0, 2 * np.pi, 73)[:-1]
            P = c + R * (np.cos(th)[:, None] * a + np.sin(th)[:, None] * b)
            o = sh.near(np.stack([S.X_TIP - P[:, 0], P[:, 1], P[:, 2]], 1))
            E = sh.pos(o)
            m = E.mean(0)
            n = np.linalg.svd(E - m)[2][2]
            n = n * np.sign(n[1])
            c = c + n * ((m - c) @ n)
        ring = lambda rad, h: c + n * h + rad * (np.cos(th)[:, None] * a + np.sin(th)[:, None] * b)
        rad = np.cos(th)[:, None] * a + np.sin(th)[:, None] * b
        self.region(o, "void")
        s = self.skin
        h = .004
        s.quads(E - sh.nor(o) * .02, ring(R - .001, h - .002), rad, None, "lamp_ring", True)
        s.quads(ring(R - .001, h - .002), ring(R - .004, h), unit(rad + n), None, "lamp_ring", True)
        s.quads(ring(R - .004, h), ring(r + .004, h), n, None, "lamp_ring", True)
        s.quads(ring(r + .004, h), ring(r, h - .004), unit(n - rad), None, "lamp_ring", True)
        s.quads(ring(r, h - .004), ring(r, -.02), -rad, None, "gasket", True)
        self.glass.polygon(ring(r, -.001), n, None, "glass_lamp")
        self.loops["lamp"] = dict(c=c, n=n, a=a, b=b, r=r, R=R, ring=ring, th=th, h=h)

    def nose(self):
        """鼻先のカバーの継ぎ目、警笛の吸い込み口のふた、点検ふた、スカートの上の縁"""
        sh, e = self.sh, hull.seam()
        self.groove(np.stack([np.full(90, e), np.linspace(0, 1, 90)], 1), .0044, .012, ends=(0.0, 1.0))
        self.loops["hole"] = []
        d0, d1, z0, z1, r = S.HORN["plate"]
        q = self.rr(d0, d1, z0, z1, r, 7, .04)
        self.groove(q, .0020, .0015, "seam", closed=True)
        for a, b, r in S.HORN["holes"]:
            q = self.rr(a, b, *S.HORN["z"], r, 7, .03)
            self.region(q, "void")
            sh.wall(self.skin, q, sh.shift(q, .004), 0, -.045, "slat" if S.NEW else "cream")
            self.fill(self.skin, sh.pos(q, -.045), sh.nor(q).mean(0), "under_dark")
        # つまみの間の三角の切り欠き。奥に鍵の軸がある
        q = sh.side(resample(round_corners(np.array(S.NOTCH), [.006, .016, .006], 4), .02, True))
        self.region(q, "void")
        w = "cream" if not S.NEW else "gap"
        c = sh.pos(q).mean(0) - sh.nor(q).mean(0) * .030
        sh.wall(self.skin, q, sh.shift(q, .006), 0, -.012, w)
        A, B = sh.pos(q, -.012), c + (sh.pos(q, -.012) - sh.pos(q, -.012).mean(0)) * .55
        self.skin.quads(A, B, unit(sh.nor(q) + unit(c - A) * .6), None, w, True)
        self.fill(self.skin, B, sh.nor(q).mean(0), w)
        self.loops["notch"] = c, unit(sh.nor(q).mean(0))
        (d0, y0), (d1, y1) = S.HATCH                          # 鼻の上の点検ふた。縁は塗り込めた細い盛り上がり（fittings.nose）
        q = spline([(d0, 0), (d0, .25), (d0, .50), (d0 + .002, y0 - .02)], .04)
        g = np.linspace(d0 + .02, d1 - .02, 26)
        e_ = np.linspace(y1 - .02, 0, 16)
        self.loops["hatch"] = np.vstack([q, np.stack([g, y0 + (y1 - y0) * (g - d0) / (d1 - d0)], 1), np.stack([e_ * 0 + d1, e_], 1)])

    def horn_mat(self):
        return "blue" if S.NEW else "cream"

    def mouth(self):
        """前の部分: 裾から下を抜く。スカートと排雪器は skirt.py が作る。台車の切り欠きまで続く 1 つの穴"""
        sh = self.sh
        t = np.linspace(.2, .6, 4000)
        z = sh.pos(np.stack([t, t * 0 + 1.0], 1))[:, 2]
        d0 = float(t[np.argmax(z <= hull.line("hem", t))])
        d = np.concatenate([d0 + np.linspace(0, 1, 60)[1:] ** 2 * (1.0 - d0), np.arange(1.03, CUT, .035), [CUT]])
        hem = np.vstack([[(d0, 1.0)], sh.side(np.stack([d, hull.line("hem", d)], 1))])
        hem[0, 1] = 1.0
        (a, za), (b, zb) = S.NOSE_SEAM
        zh = float(hull.line("hem", a))
        z = np.linspace(zh, zb, 14)[1:]
        seam = sh.side(np.stack([a + (b - a) * (za - np.minimum(z, za)) / (za - zb), z], 1))
        low = sh.side(resample(np.array([(1.66, .452), (1.90, .456), (2.00, .475), *S.ARCH_NOSE[3:]]), .08))
        self.loops["hem"], self.loops["seam"], self.loops["low"] = hem, seam, low
        v = np.vstack([hem, seam, low])
        self.region(np.vstack([v, [(low[-1, 0], 1.0)]]), "void")
        w = self.horn_mat()
        sh.wall(self.skin, hem, sh.shift(hem, .01, False), 0, -.016, w, False)                # 裾の縁の折り返し
        g = "blue" if S.NEW else "green14"
        for c in (seam, low):
            sh.wall(self.skin, c, sh.shift(c, -.01, False), 0, -.02, g, False)

    # ---- 側面 ----------------------------------------------------------------------
    def side_parts(self):
        st, sh = S.STYLE, self.sh
        if S.HEAD:
            self.crew_door()
            x0, x1, z0, z1 = S.CREW_STEP                     # 足掛け: 金属の板に、縦長の丸い穴が 2 つ [写真 B・G]
            self.region(self.rr(x0, x1, z0, z1, .014, 4), ("mat", "step_plate", .003))
            for a in (x0 + .050, x1 - .190):
                self.box_hole(self.rr(a, a + .140, z0 + .018, z1 - .012, .050, 6), .090, "under_dark")
        for q in st["doors"]:
            self.door(q["box"], q["win"], .008, q["leaf"], q["frame"])
        for x0, x1, z0, z1, r, _ in self.S["windows"]:
            self.pane(self.rr(x0, x1, z0, z1, r, 9, .12), "glass_side", .020, .006, fmat="gasket" if S.NEW else "window_frame")
        for q in self.S["small"]:
            self.pane(self.rr(*q["box"], 9, .12), "glass_side", .026, .008, "frame_metal")
        w, (z0, z1) = S.SIGN if S.NEW else S.SIGN_O
        for c in st["signs"] if S.NEW else st["signs_o"]:
            f = .030 if S.NEW else .018
            self.pane(self.rr(c - w / 2 - f, c + w / 2 + f, z0 - f, z1 + f, .030, 5), "led" if S.NEW else "sign", f, .003, reveal=0, lip=-.001, fmat="gasket" if S.NEW else "frame_metal")
        for x0, x1 in self.S["lou"]:
            self.big_louver(x0, x1)
        for c in self.S["small_lou"]:
            self.groove(self.rr(c - .5 * S.SMALL_W, c + .5 * S.SMALL_W, *S.SMALL_Z, .020, 4), .003, .003, "seam", closed=True)
            self.box_hole(self.rr(c - .5 * S.SMALL_W + .022, c + .5 * S.SMALL_W - .022, S.SMALL_Z[0] + .022, S.SMALL_Z[1] - .022, .012, 3), .030, "under_dark")

    def big_louver(self, x0, x1):
        """雪切り室の吸い込み口: 角の丸い縁の中に、縦の羽根と横の桟 3 本 [写真 B]"""
        z0, z1 = S.LOUVRE_Z
        self.groove(self.split(self.rr(x0, x1, z0, z1, S.LOUVRE_R, 8, .12)), .003, .004, "seam", closed=True)
        q = self.split(self.rr(x0 + .065, x1 - .065, z0 + .060, z1 - .060, S.LOUVRE_R - .05, 8, .12))
        self.region(q, "void")
        self.sh.wall(self.skin, q, self.sh.shift(q, .004), 0, -.060, "under_dark")
        self.fill(self.skin, self.sh.pos(q, -.060), self.sh.nor(q).mean(0), "under_dark")
        self.loops.setdefault("louver", []).append((x0 + .065, x1 - .065, z0 + .060, z1 - .060, S.LOUVRE_R - .05))

    def arch(self, d):
        return max([float(np.interp(d, *np.array(a).T)) if a[0][0] < d < a[-1][0] else 0 for a in self.S["arches"]])

    def skirt(self):
        """裾の継ぎ目、スカートの縦の継ぎ目、吸気口、点検ふた"""
        sh = self.sh
        f = self.line_z("hem")
        self.groove(self.level(f, CUT + .004 if S.HEAD else None), .006, .010)
        cuts = [q for q in np.arange(S.BOGIE_D[0] + 2.75, S.BOGIE_D[1] - 2.3, 2.10)] + [S.BOGIE_D[1] + 2.45] + ([] if S.HEAD else [S.BOGIE_D[0] - 2.45])
        busy = lambda d: any(a - .06 < d < b + .06 for a, b in [*self.S["louvers"], *self.S["panels"]])
        self.cuts = []
        for d in cuts:
            d = next((d + s for s in (0, .15, -.15, .3, -.3, .45, -.45, .6, -.6) if not busy(d + s)), None)
            if d is None:
                continue
            self.cuts.append(d)
            z = np.linspace(float(f(d)) - .008, max(self.arch(d) + .006, .30), 12)
            self.groove(sh.side(np.stack([z * 0 + d, z], 1)), .005, .008)
        for x0, x1 in self.S["louvers"]:
            self.louver(x0, x1, *S.SKIRT_LOUVRE_Z, 15)
        for x0, x1 in self.S["panels"]:                       # 前後が斜めに傾いた小判形のふた [写真 B]
            z0, z1 = S.PANEL_Z
            s = .07
            p = round_corners([(x0 + s, z0), (x1, z0), (x1 - s, z1), (x0, z1)], .085, 6)
            self.groove(sh.side(resample(p, .10, True)), .004, .005, "seam", closed=True)

    def arches(self):
        """台車の切り欠き。先頭車の前の台車は mouth と 1 つの穴にする"""
        sh = self.sh
        self.wells = []
        g = "blue" if S.NEW else "green14"
        for i, a in enumerate(self.S["arches"]):
            a = np.array(a)
            if S.HEAD and i == 0:
                self.wells.append((1.70, a[-1][0], self.loops["low"]))
                continue
            c = sh.side(resample(round_open2(a, .05), .10))
            d0, d1 = c[0, 0], c[-1, 0]
            self.region(np.vstack([c, [[d1, 1.0], [d0, 1.0]]]), "void")
            sh.wall(self.skin, c, sh.shift(c, .01, False), 0, -.03, g, False)
            self.wells.append((d0, d1, c))

    def floor(self):
        """床下の平らな底"""
        a = 5.6 if S.HEAD else S.D0
        d = self.rows(a, S.D_END)
        q = self.sh.side(np.stack([d, d * 0 + .245], 1))
        self.region(np.vstack([q, [(S.D_END, 1.0), (a, 1.0)]]), ("mat", "under", 0.0))

    # ---- まとめ --------------------------------------------------------------------
    def build(self):
        sh = self.sh
        self.paint_lines()
        if S.HEAD:
            self.mouth()
        if S.PAN_D:                                           # パンタグラフの平らな床（roofgear.deck）の所は、屋根を抜く
            a, c = S.PAN_D
            g, y = np.linspace(a, c, 6), np.linspace(0, S.DECK_W, 14)
            p = np.vstack([np.stack([y * 0 + a, y], 1), np.stack([g, g * 0 + S.DECK_W], 1)[1:-1], np.stack([y * 0 + c, y], 1)[::-1]])
            self.region(sh.top(p), "void")
        self.floor()
        self.skirt()
        self.arches()
        self.side_parts()
        if S.HEAD:
            self.windscreen()
            self.nose()
            self.lamp()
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
        tx = T[tri]
        gl = np.isin(mat, GLASS)
        w, (z0, z1) = S.SIGN if S.NEW else S.SIGN_O
        k = np.isin(mat, ("led", "sign"))                      # 表示器の画面は画像全体を貼る
        for cs in S.STYLE["signs"] if S.NEW else S.STYLE["signs_o"]:
            m = k & (np.abs(S.X_TIP - pos[..., 0].mean(1) - cs) < w)
            u = (S.X_TIP - pos[m][..., 0] - cs) / w * (1 if self.side == "L" else -1) + .5          # 右側は左右を返して、文字を正しく読めるようにする
            tx[m] = np.stack([u, (pos[m][..., 2] - z0) / (z1 - z0)], -1)
        low = "blue" if S.NEW else "green14"                   # スカートの吸気口の羽根は車体の色 [写真 G]
        self.skin.M = [np.where(m == "louver", low, m) for m in self.skin.M]
        self.skin.add(pos[~gl], N[tri][~gl], tx[~gl], mat[~gl])
        self.glass.add(pos[gl], N[tri][gl], tx[gl], mat[gl])
        return self


def body_dedup(p, e=2e-4):
    """ほとんど重なる点を除く"""
    k = np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > e]
    k[-1] = True
    return p[k]


def round_open2(P, r):
    """開いた折れ線の角を丸める"""
    P = np.asarray(P, float)
    out = [P[0]]
    for a, b, c in zip(P[:-2], P[1:-1], P[2:]):
        la, lc = np.linalg.norm(a - b), np.linalg.norm(c - b)
        w = min(r, .45 * la, .45 * lc)
        A, C = b + (a - b) / la * w, b + (c - b) / lc * w
        t = np.linspace(0, 1, 5)[:, None]
        out += list((1 - t) ** 2 * A + 2 * t * (1 - t) * b + t ** 2 * C)
    return np.array(out + [P[-1]])


_ = rrect
