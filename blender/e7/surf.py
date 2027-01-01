"""外板の曲面（hull.py の式）を表にして、展開面 (u, v) と行き来する。

点は (t, q) で表す（hull.py のパラメータ）。t は先端からの距離で、折れ線（q = hull.QB）より上と、台車から後ろでは、そのまま
その点の d になる。先頭部の折れ線より下では、縦断面が前から後ろへ引っ込むので d は t とずれる。そこで、側面の (d, z) や曲面の
近くの点から (t, q) を求めるときは、表の上で解く。
q = 1 がスカートの下端で、その先に、運転台より後ろのスカートの下の部分 [写真] と平らな床を足してある（q = QE が床の中心）。
(u, v) は三角形分割に使う平面で、1 目盛がほぼ 1 m になるようにしてある。
"""
import numpy as np
from scipy.spatial import cKDTree

import hull
import spec as S
from lib.soup import unit

SMEAN = 4.43                                  # q = 1 までの弧長（後ろの半断面）
QE = 1.36                                     # 表の q の終わり（床の中心）
TEX_D, TEX_S, TEX_PAD = 26.2, 6.6, .30        # 汚れの画像の 1 段が覆う車長と弧長。上に余白を置き、隣の段の色がにじまないようにする
ROWS = 7                                      # 汚れの画像の段の数。車体の種類ごとに 1 段
_NEAR = 1.5                                   # ここまでは sqrt(t) の間隔
_M, _NX = 4, 60                               # q の 1 目盛（hull.NQ）の分割数と、q > 1 の点の数


def _step(x, a, b):
    k = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return k * k * (3 - 2 * k)


def _skirt(P, t):
    """高さ .80 m より下を、写真から求めた直線のスカートに置き換え、床の中心まで延ばす。先頭部 (t < 6) へ向かって hull.py の形に戻る"""
    w = _step(t, 4.4, 6.0)[:, None]
    z = P[..., 2]
    y = S.SKIRT_Y - S.SKIRT_K * (S.SKIRT_Z - z)
    k = w * (1 - _step(z, .77, .86))
    P[..., 1] += (y - P[..., 1]) * k
    e = P[:, -1:]
    a = np.linspace(0, 1, 14)[1:]                          # 下端から裾の丸みの手前まで
    zb = S.SKIRT_BOTTOM + .022
    z = e[..., 2] + (zb - e[..., 2]) * a
    y = e[..., 1] - S.SKIRT_K * (e[..., 2] - z)
    b = np.linspace(0, np.pi / 2, 9)[1:]                   # 裾の丸みと床
    y2 = y[:, -1:] - .022 * (1 - np.cos(b)) - .008 * np.sin(b)
    z2 = zb - .022 * np.sin(b)
    c = np.linspace(0, 1, _NX - len(a) - len(b) + 1)[1:]
    y3, z3 = y2[:, -1:] * (1 - c), np.full((len(P), len(c)), S.SKIRT_BOTTOM)
    ext = np.stack([np.repeat(e[..., 0], _NX, 1), np.concatenate([y, y2, y3], 1), np.concatenate([z, np.broadcast_to(z2, y2.shape), z3], 1)], -1)
    return np.concatenate([P, ext], 1)


class Shell:
    """選ばれている車両 (spec.use) の曲面。中間車は、先頭車の客室部分の断面 (t >= hull.END) が端から端まで続く"""

    def __init__(self, n_near=420, n_far=820):
        self.h, self.head, self.row = hull.load(), S.HEAD, 0
        if self.head:
            t = np.concatenate([np.linspace(0, 1, n_near) ** 2 * _NEAR, np.linspace(_NEAR, hull.END, n_far)[1:], [S.LENGTH + .1]])
            P = self.h.surface(np.minimum(t, hull.END), _M)
            P[-1, :, 0] = t[-1]
        else:
            t = np.linspace(-.1, S.LENGTH + .1, 27)
            P = np.repeat(self.h.surface([hull.END], _M), len(t), 0)
            P[..., 0] = t[:, None]
        P = _skirt(P, t if self.head else t * 0 + 20)
        self.d = t                                         # 行の t
        n = hull.NQ * _M
        # q > 1 は、後ろの断面の弧長に比例して割り振る
        r = P[-1, n:]
        a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(r, axis=0), axis=1))])
        self.q = np.concatenate([np.linspace(0, 1, n + 1), 1 + (QE - 1) * a[1:] / a[-1]])
        self.n1 = n
        G = P.copy()
        G[..., 0] = S.X_TIP - P[..., 0]
        G[..., 1] = np.maximum(G[..., 1], 0)
        G[:, 0, 1] = G[:, -1, 1] = 0.0
        if self.head:
            G[0, :n + 1, 1] = 0.0
        self.G, self.N = G, self._normals(G)
        self.s = np.concatenate([np.zeros((len(t), 1)), np.cumsum(np.linalg.norm(np.diff(G, axis=1), axis=2), 1)], 1)
        step = np.linalg.norm(np.diff(G[:, :n + 1], axis=0), axis=2).mean(1)
        k = SMEAN / np.clip(.5 * (self.s[1:, n] + self.s[:-1, n]), SMEAN / 5, None)
        self._u = np.concatenate([[0], np.cumsum(step * k)])
        self._tree = None

    def _normals(self, G):
        x = np.sqrt(np.maximum(self.d, 0)) if self.head else self.d
        a, b = np.gradient(G, x, axis=0), np.gradient(G, axis=1)
        n = np.cross(b, a)
        n = unit(n)
        n *= np.sign((n[len(n) // 2, 100] * [0, 1, .3]).sum())
        if self.head:
            n[0] = n[1]
            n[0, :, 1] = 0.0
            i = int(np.searchsorted(self.d, .012))         # 先端では折れ線より上の断面がほとんど 1 点につぶれるので、正面を向く先端の法線とすぐ後ろの断面の間をつなぐ
            w = np.sqrt(self.d[:i] / self.d[i])[:, None, None]
            kb = round(hull.QB * self.n1)
            f = np.broadcast_to(unit([1.0, 0, .55]), n[:i, :kb].shape) * np.ones((i, 1, 1))
            n[:i, :kb] = f * (1 - w) + n[i, :kb] * w
        n[:, 0, 1] = n[:, -1, 1] = 0.0
        return unit(n)

    # ---- 表の補間 -------------------------------------------------------------
    def _ij(self, pt):
        t, q = np.asarray(pt[..., 0], float), np.asarray(pt[..., 1], float)
        i = np.clip(np.searchsorted(self.d, t, side="right") - 1, 0, len(self.d) - 2)
        a = np.clip((t - self.d[i]) / (self.d[i + 1] - self.d[i]), 0, 1)
        j = np.clip(np.searchsorted(self.q, q, side="right") - 1, 0, len(self.q) - 2)
        b = np.clip((q - self.q[j]) / (self.q[j + 1] - self.q[j]), 0, 1)
        return i, a, j, b

    def _at(self, T, pt):
        i, a, j, b = self._ij(np.asarray(pt, float))
        if T.ndim == 3:
            a, b = a[..., None], b[..., None]
        return (T[i, j] * (1 - a) + T[i + 1, j] * a) * (1 - b) + (T[i, j + 1] * (1 - a) + T[i + 1, j + 1] * a) * b

    def pos(self, pt, off=0.0):
        p = self._at(self.G, pt)
        return p if np.ndim(off) == 0 and off == 0 else p + self.nor(pt) * np.asarray(off)[..., None]

    def nor(self, pt):
        return unit(self._at(self.N, pt))

    def arc(self, pt):
        return self._at(self.s, pt)

    # ---- (t, q) <-> (u, v) ------------------------------------------------------
    def uv(self, pt):
        pt = np.asarray(pt, float)
        return np.stack([np.interp(pt[..., 0], self.d, self._u), pt[..., 1] * SMEAN], -1)

    def pt(self, uv):
        uv = np.asarray(uv, float)
        return np.stack([np.interp(uv[..., 0], self._u, self.d), uv[..., 1] / SMEAN], -1)

    def tex(self, pt):
        """汚れの画像の UV: 横 = 車長、縦 = 車体の種類の段と、屋根の中心からの弧長"""
        return np.stack([(S.X_TIP - self.pos(pt)[..., 0]) / TEX_D, 1 - (self.row + (self.arc(pt) + TEX_PAD) / TEX_S) / ROWS], -1)

    # ---- 3D の点から (t, q) を求める ----------------------------------------------
    def _row(self, t):
        i = int(np.clip(np.searchsorted(self.d, t, side="right") - 1, 0, len(self.d) - 2))
        a = float(np.clip((t - self.d[i]) / (self.d[i + 1] - self.d[i]), 0, 1))
        return self.G[i] * (1 - a) + self.G[i + 1] * a

    def side(self, dz):
        """側面の点 (d, z) → (t, q)。下から見て最初に高さ z になるところ"""
        out = []
        for d, z in np.asarray(dz, float):
            t, q = d, 1.0
            for _ in range(30):
                r = self._row(t)
                k = np.where(r[:, 2] >= z)[0]
                if not len(k):
                    q = 0.0
                else:
                    i = min(k[-1], len(r) - 2)
                    f = np.clip((r[i, 2] - z) / max(r[i, 2] - r[i + 1, 2], 1e-12), 0, 1)
                    q = self.q[i] + f * (self.q[i + 1] - self.q[i])
                e = d - (S.X_TIP - float(np.interp(q, self.q, r[:, 0])))
                if abs(e) < 1e-7:
                    break
                t = max(t + e, 0.0)
            out.append((t, q))
        return np.array(out)

    def top(self, dy):
        """上面の点 (d, |y|) → (t, q)"""
        out = []
        for d, y in np.asarray(dy, float):
            r = self._row(d)
            k = np.where(r[:, 1] >= y)[0]
            i = k[0] if len(k) else int(np.argmax(r[:, 1]))
            if i == 0 or y <= 0:
                out.append((d, 0.0))
                continue
            f = (y - r[i - 1, 1]) / max(r[i, 1] - r[i - 1, 1], 1e-12)
            out.append((d, self.q[i - 1] + min(f, 1) * (self.q[i] - self.q[i - 1])))
        return np.array(out)

    def _grid(self):
        """近い点を探すための木。頭の q > 1 は、抜いてしまう所なので入れない"""
        if self._tree is None:
            use = np.ones(self.G.shape[:2], bool)
            if self.head:
                use[self.d < 5.0, self.n1 + 1:] = False
            i, j = np.where(use)
            if not self.head:                              # 断面が一定の車は、行の間が広いので 1 つの断面だけで探す
                i, j = np.zeros(self.G.shape[1], int), np.arange(self.G.shape[1])
            self._ix = (i, j)
            P = self.G[i, j].copy()
            if not self.head:
                P[:, 0] = 0
            self._tree = cKDTree(P)
        return self._tree

    def near(self, P):
        """曲面の近くの点 (d, |y|, z) → いちばん近い点の (t, q)"""
        P = np.asarray(P, float)
        X = np.stack([S.X_TIP - P[:, 0], np.maximum(P[:, 1], 0), P[:, 2]], 1)
        tree = self._grid()
        if self.head:
            far = P[:, 0] > hull.END - .02
            _, k = tree.query(np.where(far[:, None], [S.X_TIP - hull.END + .02, 0, 0] * np.ones(3) + X * [0, 1, 1], X))
            pt = np.stack([np.where(far, P[:, 0], self.d[self._ix[0][k]]), self.q[self._ix[1][k]]], 1)
        else:
            _, k = tree.query(X * [0, 1, 1])
            pt = np.stack([P[:, 0], self.q[self._ix[1][k]]], 1)
        return self._newton(pt, X, None)

    def _newton(self, pt, X, use, it=12):
        """表のますの中の 1 次式で、点 X にいちばん近い (t, q) へ寄せる。use = 合わせる座標（None なら 3 つとも）"""
        ax = [0, 1, 2] if use is None else list(use)
        for _ in range(it):
            i, a, j, b = self._ij(pt)
            a1, b1 = a[:, None], b[:, None]
            g = self.G
            p = (g[i, j] * (1 - a1) + g[i + 1, j] * a1) * (1 - b1) + (g[i, j + 1] * (1 - a1) + g[i + 1, j + 1] * a1) * b1
            da = ((g[i + 1, j] - g[i, j]) * (1 - b1) + (g[i + 1, j + 1] - g[i, j + 1]) * b1)[:, ax]
            db = ((g[i, j + 1] - g[i, j]) * (1 - a1) + (g[i + 1, j + 1] - g[i + 1, j]) * a1)[:, ax]
            r = (X - p)[:, ax]
            aa, ab, bb = (da * da).sum(1) + 1e-14, (da * db).sum(1), (db * db).sum(1) + 1e-14
            ra, rb = (da * r).sum(1), (db * r).sum(1)
            det = aa * bb - ab * ab
            det = np.where(det < 1e-9 * aa * bb, aa * bb, det)
            sa, sb = np.clip((bb * ra - ab * rb) / det, -8, 8), np.clip((aa * rb - ab * ra) / det, -8, 8)
            t = pt[:, 0] + sa * (self.d[i + 1] - self.d[i])
            q = pt[:, 1] + sb * (self.q[j + 1] - self.q[j])
            pt = np.stack([np.clip(t, self.d[0], self.d[-1]), np.clip(q, 0, QE)], 1)
        return pt

    def front(self, yz, dmax=1.6):
        """正面から見た点 (|y|, z) → (t, q)。先頭の面だけ（前から見て最初に当たる所）"""
        yz = np.asarray(yz, float)
        m = self.d < dmax
        P = self.G[m][:, :self.n1 + 1]
        out = []
        for y, z in yz:
            e = np.hypot(P[..., 1] - y, P[..., 2] - z)
            k = np.where(e < max(.02, e.min() * 1.5))
            a = np.argmax(P[k][:, 0])
            out.append((self.d[k[0][a]], self.q[k[1][a]]))
        X = np.c_[np.zeros(len(yz)), yz]
        return self._newton(np.array(out), X, (1, 2), 20)

    def shift(self, pt, w, closed=True):
        """曲線を面に沿って w だけ平行移動する。閉曲線では内向きが正"""
        pt = np.asarray(pt, float)
        P, n = self.pos(pt), self.nor(pt)
        if closed:
            a, b = unit(P - np.roll(P, 1, 0)), unit(np.roll(P, -1, 0) - P)
        else:
            e = unit(np.diff(P, axis=0))
            a, b = np.vstack([e[:1], e]), np.vstack([e, e[-1:]])
        t = unit(a + b)
        m = unit(np.cross(n, t))
        c = np.maximum(np.einsum("ij,ij->i", m, unit(np.cross(n, b))), .4)
        sg = 1.0
        if closed:
            uv = self.uv(pt)
            ar = np.sum(uv[:, 0] * np.roll(uv[:, 1], -1) - np.roll(uv[:, 0], -1) * uv[:, 1])
            sg = 1.0 if ar > 0 else -1.0
        # (u, v) は (後ろ, 下) なので n x t の向きは面積の符号と逆になる
        Q = P - m * (sg * w / c)[:, None]
        return self.near(np.stack([S.X_TIP - Q[:, 0], Q[:, 1], Q[:, 2]], 1))

    # ---- 面に沿った壁と帯 ------------------------------------------------------------
    def wall(self, soup, a, b, d0, d1, mat, closed=True):
        """曲線 a に立つ壁。深さ d0〜d1（外向きが正）、法線は曲線 b の側を向く"""
        n = unit(self.pos(b) - self.pos(a))
        soup.quads(self.pos(a, d0), self.pos(a, d1), n, self.tex(a), mat, closed)

    def ring(self, soup, a, b, d, mat, closed=True):
        """曲線 a と b の間の帯（深さ d）"""
        soup.quads(self.pos(a, d), self.pos(b, d), self.nor(a), self.tex(a), mat, closed)
