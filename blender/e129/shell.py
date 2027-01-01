"""車体の曲面。(p, v) の展開面と、車両の座標を行き来する。

胴体は断面を前後に伸ばしたもの。先頭は、断面を少し内側へ縮めた形のほぼ平らな面で、隅と上の縁に小さな丸みがある。
p は前面の中心からの長さ、v は裾からの断面に沿った長さ。前面の (|y|, z) は face() で (p, z) に直す。
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

import spec as S
from lib.soup import unit


def section():
    """(y, z) の点列: 裾 → 側板 → 肩 → 屋根の中心"""
    q = S.Z_TUCK - np.linspace(S.Z_TUCK - S.Z_BOT, 0, 25)
    y = S.HALF - (S.HALF - S.HALF_LOW) * ((S.Z_TUCK - q) / (S.Z_TUCK - S.Z_BOT)) ** 2
    pts = [np.stack([y, q], 1)]
    c = S.Z_TOP - S.R_ROOF
    zc = c + np.sqrt((S.R_ROOF - S.R_SHOULDER) ** 2 - (S.HALF - S.R_SHOULDER) ** 2)
    e = np.arctan2(S.HALF - S.R_SHOULDER, zc - c)            # 肩と屋根の丸みが接する角度（鉛直から）
    pts.append(np.stack([np.full(30, S.HALF), np.linspace(S.Z_TUCK, zc, 30)], 1))
    a = np.linspace(0, np.pi / 2 - e, 40)
    pts.append(np.stack([S.HALF - S.R_SHOULDER + S.R_SHOULDER * np.cos(a), zc + S.R_SHOULDER * np.sin(a)], 1))
    b = np.linspace(e, 0, 120)
    pts.append(np.stack([S.R_ROOF * np.sin(b), c + S.R_ROOF * np.cos(b)], 1))
    p = np.concatenate(pts)
    keep = np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-7]
    return p[keep]


SEC = section()
V = np.r_[0, np.cumsum(np.linalg.norm(np.diff(SEC, axis=0), axis=1))]
VMAX = V[-1]
_t = np.gradient(SEC, V, axis=0)
_t[-1] = (-1, 0)
_n = unit(np.stack([_t[:, 1], -_t[:, 0]], 1))              # 断面の外向きの法線 (y, z)
_k = np.clip((SEC[:, 1] - 3.20) / .30, 0, 1)
_k = _k * _k * (3 - 2 * _k)
_R = S.R_EDGE + (S.R_CROWN - S.R_EDGE) * _k                # 縁の丸みの半径
_IN = SEC - _n * (_R + S.STRIP)[:, None]                   # 前面の輪郭（縁の丸みの内側）
_IN[:, 1] = np.maximum.accumulate(_IN[:, 1] + np.arange(len(_IN)) * 1e-9)
_IN[-1, 0] = 0
_face = PchipInterpolator(*np.array(S.FACE).T)


def face_d(z):
    """前面の、連結面からの距離"""
    return _face(np.clip(z, S.FACE[0][0], S.FACE[-1][0]))


def v_of(z):
    return np.interp(z, SEC[:, 1], V)


def z_of(v):
    return np.interp(v, V, SEC[:, 1])


def half(z):
    """高さ z での車体の半幅"""
    return np.interp(z, SEC[:, 1], SEC[:, 0])


def face(yz):
    """前面の (|y|, z) → 展開面の (p, z)。z は、同じ v になる側面の高さに読みかえる"""
    q = np.asarray(yz, float)
    v = np.interp(q[..., 1], _IN[:, 1], V)
    w = np.maximum(np.interp(v, V, _IN[:, 0]), 1e-6)
    y = q[..., 0]
    p = np.where(y <= w, S.U1 * y / w, S.U1 + (y - w))
    return np.stack([p, z_of(v)], -1)


class Shell:
    def __init__(self, head):
        self.head = head

    def base(self, p, v):
        p, v = np.broadcast_arrays(np.asarray(p, float), np.asarray(v, float))
        f = lambda a: np.interp(v, V, a)
        w, z = f(SEC[:, 0]), f(SEC[:, 1])
        if not self.head:
            return np.stack([10 - (p - S.P0), w, z], -1)
        sg, u = np.where(p < 0, -1.0, 1.0), np.abs(p)
        ny, nz, R, iy, iz = f(_n[:, 0]), f(_n[:, 1]), f(_R), f(_IN[:, 0]), f(_IN[:, 1])
        fd = face_d(iz)
        a = np.minimum(u, S.U1) / S.U1
        th = np.clip((u - S.U1) / (S.U2 - S.U1), 0, 1) * np.pi / 2
        pm = S.D_MASK + S.P0
        t = np.clip((u - S.U2) / (pm - S.U2), 0, 1)
        d2 = fd + S.BOW + R                                 # 丸みの終わり
        d = fd + S.BOW * a ** 2 + R * (1 - np.cos(th))
        d = np.where(u > S.U2, d2 + (S.D_MASK - d2) * t, d)
        d = np.where(u > pm, u - S.P0, d)
        o = R * np.sin(th) + S.STRIP * t * (2 - t)
        y = np.where(u <= S.U1, iy * a, iy + ny * o)
        zz = np.where(u <= S.U1, iz, iz + nz * o)
        return np.stack([10 - d, y * sg, zz], -1)

    def nor(self, p, v, h=.0015):
        p, v = np.broadcast_arrays(np.asarray(p, float), np.asarray(v, float))
        v = np.minimum(v, VMAX - .02)
        a = self.base(p + h, v) - self.base(p - h, v)
        b = self.base(p, np.minimum(v + h, VMAX)) - self.base(p, np.maximum(v - h, 0))
        n = np.cross(a, b)
        n = np.where((np.linalg.norm(n, axis=-1) < 1e-14)[..., None], [0, 0, 1.0], n)
        return unit(n)

    def pos(self, p, v, depth=0.0):
        return self.base(p, v) - self.nor(p, v) * np.asarray(depth, float)[..., None] if np.ndim(depth) or depth else self.base(p, v)

    # (p, z) の点で使う入口
    def at(self, pz, depth=0.0):
        pz = np.asarray(pz, float)
        return self.pos(pz[..., 0], v_of(pz[..., 1]), depth)

    def normal(self, pz):
        pz = np.asarray(pz, float)
        return self.nor(pz[..., 0], v_of(pz[..., 1]))


def tex(car, p, v):
    """汚れの画像の UV。4 両分を縦に並べてある（上から S.CARS の順）"""
    row, n = S.CARS.index(car), len(S.CARS)
    return np.stack([np.clip((np.asarray(p) + .1) / 21.2, 0, 1), 1 - (row + 1 - np.clip(np.asarray(v) / VMAX, 0, 1) * .98 - .01) / n], -1)
