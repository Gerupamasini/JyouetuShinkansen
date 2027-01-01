"""北陸の駅の組み立て。ホーム・上屋・側壁・1 階は blender/joetsu/stations.py の Station をそのまま使い、ここでは足りない形だけを足す。

  over    線路をまたぐ橋上駅舎・通路          up     ホームから橋上駅舎へ上がる階段の囲い
  bumps   大屋根の上の、明かり取りの出っ張り   peaks  三角の明かり取りの列（糸魚川）   boat  舟の形の明かり取り（敦賀）
  dome / gate    金沢の「もてなしドーム」と鼓門     rotunda  八角形の「もてなしドーム」（上越妙高）
"""
import numpy as np

import parts as P
import stations
from data import T
from stations import TOP, D
from materials import sign2_uv


class Hall(stations.Station):
    # ---- 大屋根 ----

    def full(self, q):
        super().full(q)
        m, x, O, Z = self.m, q["x"], *np.array(q["prof"]).T
        for a, b, left, right in T["platform"][self.q["name"]]:    # 壁がホームの端より外にある所は、床を壁まで広げる
            for e, w, s in ((left, O[0], -1), (right, O[-1], 1)):
                if not isinstance(e, str) and (w - e) * s > .1:
                    m.box("asphalt", (x[0], -max(e, w), -1.0), (x[1], -min(e, w), TOP), "b")
        zr = lambda o: float(np.interp(o, O, Z))
        for (x0, x1), (o0, o1) in q.get("bumps", ()):
            z0, z1 = min(zr(o0), zr(o1)), max(zr(o0), zr(o1)) + 1.1
            c = [(x0, -o1), (x1, -o1), (x1, -o0), (x0, -o0)]
            for i in range(4):
                P.facade(m, c[i], c[(i + 1) % 4], [(z0, z1 - .35, "glassdark", dict(win=(3.0, 1))), (z1 - .35, z1, q["mat"])], self.lod, 0)
            P.slab(m, q["mat"], [(x0 - .4, -o1 - .4), (x1 + .4, -o1 - .4), (x1 + .4, -o0 + .4), (x0 - .4, -o0 + .4)], z1, z1 + .2)
        if "peaks" in q:
            (x0, x1), (o0, o1), n = q["peaks"]
            u, z = np.linspace(x0, x1, n + 1), min(zr(o0), zr(o1))
            for a, b in zip(u, u[1:]):                            # 白い三角と暗いガラスの三角が交互に並ぶ四角すい
                p = np.array([(a, -o1, z), (b, -o1, z), (b, -o0, z), (a, -o0, z)])
                t = np.array([(a + b) / 2, -(o0 + o1) / 2, zr((o0 + o1) / 2) + 2.6])
                for i in range(4):
                    m.add("roofwhite" if i % 2 else "glassdark", [[p[i], p[(i + 1) % 4], t]])
        if "boat" in q:
            self.boat(q, zr)

    def boat(self, q, zr):
        """両端のとがった舟の形の、黒い明かり取り。"""
        m, b = self.m, q["boat"]
        x0, x1 = b["x"]
        c = (q["prof"][0][0] + q["prof"][-1][0]) / 2
        u = np.linspace(x0, x1, 9 if self.lod else 25)
        k = np.clip(np.minimum(u - x0, x1 - u) / ((x1 - x0) * .28), 0, 1)        # 幅と高さ: 両端で 0、中ほどは一定
        W, H = b["half"] * k, .25 + b["h"] * k ** .7
        for i in range(len(u) - 1):
            for s in (-1, 1):
                p = [(u[j], -(c + s * W[j]), zr(c + s * W[j]) + .1) for j in (i, i + 1)]
                r = [(u[j], -c, zr(c) + H[j]) for j in (i, i + 1)]
                g = [p[0], p[1], r[1], r[0]]
                m.quads("glassdark", [g if s > 0 else g[::-1]])
                if not self.lod:
                    m.beam("roofsky", p[0], r[0], .14, .14, caps=False)
        if not self.lod:
            for s in (-1, 0, 1):
                w = np.array([(u[j], -(c + s * W[j]), zr(c + s * W[j]) + (.15 if s else H[j])) for j in range(len(u))])
                m.beam("roofsky", w[:-1], w[1:], .3, .3, caps=False)

    # ---- 橋上駅舎 ----

    def over(self, q):
        m, (x0, x1), (o0, o1), (z0, z1) = self.m, q["x"], q["o"], q["z"]
        c = [(x0, -o1), (x1, -o1), (x1, -o0), (x0, -o0)]
        h = z1 - z0
        face = dict(lodge=[(0, .22, "panelgray"), (.22, .62, "glassdark", (2.0, 1)), (.62, 1, "timber")], civic=[(0, .22, "wall"), (.22, .7, "glassdark", (2.0, 1)), (.7, 1, "wall")])[q["rows"]]
        for i in range(4):
            P.facade(m, c[i], c[(i + 1) % 4], [(z0 + a * h, z0 + b * h, k, dict(win=w[0]) if w else {}) for a, b, k, *w in face], self.lod, 2.4)
        P.slab(m, q["mat"], [(x0 - .5, -o1 - .5), (x1 + .5, -o1 - .5), (x1 + .5, -o0 + .5), (x0 - .5, -o0 + .5)], z1, z1 + .35, "alu")
        m.quads("concrete2", [[(x0, -o0, z0), (x1, -o0, z0), (x1, -o1, z0), (x0, -o1, z0)]])
        # 柱: ホームの中ほどと両端
        mid = [float((self.edge(l, 1)(0.0) + self.edge(r, -1)(0.0)) / 2) for _, _, l, r in T["platform"][self.q["name"]]]
        rows = [o for o in (o0 + .6, *mid, *np.arange(max(mid) + 11, o1 - 4, 11.0), *np.arange(min(mid) - 11, o0 + 4, -11.0), o1 - .6)]
        g = min(self.G)
        for v in np.linspace(x0 + .8, x1 - .8, max(2, round((x1 - x0) / 9) + 1)):
            for o in rows:
                m.box("concrete2", (v - .35, -o - .35, TOP if o in mid else g - 1), (v + .35, -o + .35, z0), "b t")
        if q.get("sign") and not self.lod or q.get("sign") is True:
            uv = sign2_uv()["st_" + self.key]
            for o, s in ((o0, -1), (o1, 1)):
                w = min(x1 - x0 - 2, 14.0)
                m.sign("signs2", ((x0 + x1) / 2, -o - s * .14, z1 - h * .19), w, w * .11, (s, 0, 0), uv)

    def stairs_up(self, x, o, z=7.3, run=13.0):
        """橋上駅舎へ上がる階段とエスカレーターの囲い（ガラスの壁と、斜めの屋根）。x: 上がりきる所"""
        m = self.m
        for y in (-o - 1.7, -o + 1.7):
            s = 1 if y > -o else -1
            p = np.array([(x - run, y, TOP), (x, y, TOP), (x, y, z), (x - run, y, TOP + 2.7)])
            r = np.array([(x - run, y, TOP + 2.7), (x, y, z), (x, y, z + .01), (x - run, y, TOP + 2.71)])
            for g, k in ((p, "glass"), (r, "alu")):
                m.quads(k, [g if s < 0 else g[::-1]]).quads(k, [g[::-1] if s < 0 else g])
            if not self.lod:
                for v in np.linspace(x - run, x, 7):
                    m.box("alu", (v - .05, y - .05, TOP), (v + .05, y + .05, TOP + 2.7 + (z - TOP - 2.7) * (v - x + run) / run), "b t")
        n = 6 if self.lod else 22
        for i in range(n):
            u, h = x - run + run * (i + 1) / n, TOP + (z - TOP) * (i + 1) / n
            m.box("concrete2", (u - run / n, -o - 1.6, max(TOP, h - .5)), (u, -o + 1.6, h), "b")

    # ---- 駅のまわり ----

    def block(self, q):
        """線路の横の駅舎・駅ビル・通路。駅名は外側の面に付ける。"""
        m, (x0, x1), (o0, o1) = self.m, q["x"], q["o"]
        left = o1 <= 0
        g = self.G[0 if left else 1]
        z1 = g + q["z"]
        c = [(x0, -o1), (x1, -o1), (x1, -o0), (x0, -o0)]
        for i in range(4):
            P.facade(m, c[i], c[(i + 1) % 4], self.rows(q["rows"], g, z1), self.lod, 2.8)
        P.slab(m, q.get("roof", "roofgray"), [(x0 - .6, -o1 - .6), (x1 + .6, -o1 - .6), (x1 + .6, -o0 + .6), (x0 - .6, -o0 + .6)], z1, z1 + .35, "alu")
        if x1 - x0 > 40 and o1 - o0 > 18:
            for a, b in ((.3, .4), (.62, .7)):
                m.box("concrete", (x0 + (x1 - x0) * a, -o0 - 12, z1), (x0 + (x1 - x0) * b, -o0 - 4, z1 + 3.0), "b")
        if "sign" in q:
            w = min(14.0, x1 - x0 - 3)
            o, s = (o0, -1) if left else (o1, 1)
            m.sign("signs2", (q["sign"][0], -o - s * .14, z1 - w * .07), w, w * .11, (s, 0, 0), sign2_uv()["st_" + self.key])

    def rotunda(self, q):
        """八角形の屋根の広場。"""
        m, (x, o), r, g = self.m, q["c"], q["r"], self.G[1]
        t = np.arange(8) * np.pi / 4 + np.pi / 8
        p = np.c_[x + r * np.cos(t), -o + r * np.sin(t)]
        z = g + q["z"]
        for a, b in zip(p, np.roll(p, -1, 0)):
            P.facade(m, a, b, [(z - 3.6, z - 1.2, "glassdark", dict(win=(2.4, 1))), (z - 1.2, z, "timber")], self.lod, 0)
            m.add("roofgray", [[(*a, z), (*b, z), (x, -o, z + 2.2)]]).add("timber", [[(*b, z - 3.6), (*a, z - 3.6), (x, -o, z - 2.2)]])
            m.beam("timber", (*(p.mean(0) + (a - p.mean(0)) * .93), g - 1), (*(p.mean(0) + (a - p.mean(0)) * .93), z - 3.4), .55, .55, caps=False)
        m.tube("roofwhite", (x, -o, z + 1.4), (x, -o, z + 3.4), 3.4, 12, caps=True)

    def dome(self, q):
        """金沢「もてなしドーム」: アルミの骨とガラスの、駅から広場へ細くなる屋根。高さは公表値 29.5 m、形は空中写真から。"""
        m, (x0, x1), (o0, o1), g = self.m, q["x"], q["o"], self.G[0]
        c, n, k = (x0 + x1) / 2, 7 if self.lod else 15, 9 if self.lod else 21
        V, U = np.linspace(0, 1, n), np.linspace(-1, 1, k)        # V: 駅側 0 → 広場側 1
        half = q["waist"] / 2 + ((x1 - x0) / 2 - q["waist"] / 2) * (1 - V) ** 2.2
        top = np.interp(V, [0, .55, 1], [13.0, q["z"] - 4, q["z"]])
        S = np.array([[(c + h * u, -(o1 + (o0 - o1) * v), g + 3.2 + (t - 3.2) * (1 - np.abs(u) ** 2.4)) for u in U] for v, h, t in zip(V, half, top)])
        a = np.stack([S[:-1, :-1], S[:-1, 1:], S[1:, 1:], S[1:, :-1]], 2).reshape(-1, 4, 3)
        up = np.cross(a[:, 1] - a[:, 0], a[:, 3] - a[:, 0])[:, 2] > 0
        a[~up] = a[~up][:, ::-1]
        m.quads("glass", a).quads("glass", a[:, ::-1])
        w = .22
        for i in range(n):
            m.beam("alu", S[i, :-1], S[i, 1:], w, .5 if i in (0, n - 1) else .3, caps=False)
        for j in range(0, k, 1 if not self.lod else 2):
            m.beam("alu", S[:-1, j], S[1:, j], w, .3, caps=False)
        for v in range(0, n, 2):                                  # 両脇の柱
            for j in (0, -1):
                b = S[v, j]
                m.tube("alu", (b[0], b[1], g - 1), b, .3, 8)

    def gate(self, q):
        """鼓門: ねじれた格子の柱 2 本と、むくりのある木の屋根。高さは公表値 13.7 m。"""
        m, (x, o), g = self.m, q["c"], self.G[0]
        n = 10 if self.lod else 18
        for s in (-1, 1):
            cx = x + s * 7.6
            for d in (1, -1):                                     # 右ねじりと左ねじりの材で、つづみの胴を編む
                t = np.arange(n) * 2 * np.pi / n
                ring = lambda a, r, z: np.c_[cx + r * np.cos(t + a), -o + r * np.sin(t + a), np.full(n, g + z)]
                A, B, C = ring(0, 2.3, .6), ring(d * 1.0, 1.45, 5.6), ring(d * 2.0, 2.3, 10.6)
                m.beam("timber", A, B, .24, .24, caps=False).beam("timber", B, C, .24, .24, caps=False)
            m.tube("concrete", (cx, -o, g - 1), (cx, -o, g + .6), 2.7, 16, caps=True).tube("timber", (cx, -o, g + 10.5), (cx, -o, g + 11.1), 2.6, 16, caps=True)
        u = np.linspace(-12.5, 12.5, 7 if self.lod else 15)
        z = g + 11.1 + .9 * (np.abs(u) / 12.5) ** 2
        for a, b, p, r in zip(u, u[1:], z, z[1:]):
            for h, mat, f in ((2.0, "roofgray", 1), (0, "timber", -1)):
                w = np.array([(x + a, -o - 4.6, p + h), (x + b, -o - 4.6, r + h), (x + b, -o + 4.6, r + h), (x + a, -o + 4.6, p + h)])
                m.quads(mat, [w[::f]])
            for y, f in ((-o - 4.6, 1), (-o + 4.6, -1)):
                w = np.array([(x + a, y, p), (x + b, y, r), (x + b, y, r + 2.0), (x + a, y, p + 2.0)])
                m.quads("timber", [w[::f]])
        for e, f, zz in ((u[0], -1, z[0]), (u[-1], 1, z[-1])):
            w = np.array([(x + e, -o - 4.6, zz), (x + e, -o + 4.6, zz), (x + e, -o + 4.6, zz + 2), (x + e, -o - 4.6, zz + 2)])
            m.quads("timber", [w[::f]])

    def build(self):
        for q in self.q["roofs"]:
            if q["kind"] == "over":                               # 電線の吊り金具は、橋上駅舎の床の下から下げる
                q["prof"] = [(o, q["z"][0] + .7) for o in q["o"]]
        for v in self.q.get("up", ()):
            for a, b, l, r in T["platform"][self.q["name"]]:
                self.stairs_up(v, float((self.edge(l, 1)(v) + self.edge(r, -1)(v)) / 2))
        for e in self.q.get("extra", ()):
            getattr(self, e["kind"])(e)
        return super().build()


def build(key, lod=0):
    return Hall(key, lod).build()
