"""E1 系の室内。部屋の作り方は E4 系 (../e4/interior.py) と同じで、壁の位置・座席の並び・運転台の高さを E1 系にする。

座席の並びは、公開されている 2 階・1 階・平屋別の写真と、号車ごとの定員 [公] に合う割り付け [推]。
壁・階段・運転台の寸法は、窓と扉の位置から割り付けた推定。
"""
import common  # noqa: F401
import interior as I
import numpy as np
import spec as S
from mesh import Soup

# 先頭車: 運転室の後ろの壁、乗務員室の後ろの壁、前の出入り台の後ろの壁（扉と窓の間）[推]
I.D_CAB, I.D_CREW, I.D_STAIR = 6.700, 8.130, 9.760
I.D_CEIL, I.D_LIGHT = 8.130, 8.950
I.Z_CAB = 2.300                                              # 運転室の床 [推]: 前面窓の高さ (3.30〜3.78) から
SAL = (10.980, 19.100)                                       # 先頭車の客室
CAB_D, CAB_Z = -.120, .500                                   # E4 系の運転台を、この量だけ前と上へ動かす


def zones():
    r = S.BOGIE_D[1]
    if S.HEAD:
        return SAL, (I.D_STAIR, r + I.B_VEST)
    f = S.BOGIE_D[0]
    return (f - I.B_SAL, r + I.B_SAL), (f - I.B_VEST, r + I.B_VEST)


I.zones = zones


def lining(b, soup, *a, _lining=I.lining, **k):
    """内張り。台車の切り欠きの上では、下の端を出入り台の床のすぐ下に切りそろえる（三角形が台車の空間へ垂れないように）"""
    n = len(soup.P)
    _lining(b, soup, *a, **k)
    for P in soup.P[n:]:
        d, lo = S.X_TIP - P[..., 0], S.Z_FLOOR_ENT - .085
        m = np.any([(d > q[0][0] - .02) & (d < q[-1][0] + .02) for q in S.ARCHES], 0) & (P[..., 2] < lo)
        P[..., 2][m] = lo


I.lining = lining


class _Moved:
    """E4 系の運転台を作る間だけ、曲面を後ろと下へずらして見せる"""

    def __init__(self, sh):
        self.sh = sh

    def pos(self, q, off=0.0):
        return self.sh.pos(np.asarray(q) + [CAB_D, 0], off) + [CAB_D, 0, -CAB_Z]

    def nor(self, q):
        return self.sh.nor(np.asarray(q) + [CAB_D, 0])


def cab(sh, soup, _cab=I.cab):
    keep = I.D_CAB, I.Z_CAB
    I.D_CAB, I.Z_CAB = keep[0] - CAB_D, keep[1] - CAB_Z
    s = Soup()
    _cab(_Moved(sh), s)
    I.D_CAB, I.Z_CAB = keep
    soup.merge(s.moved([-CAB_D, 0, CAB_Z]))


def head(bL):
    """先頭車の運転室から後ろの出入り台まで（E153 と E154 で共通）"""
    sh = bL.sh
    half, full = Soup(), Soup()
    I.lining(bL, half, 3.480, S.BOGIE_D[1] + I.B_VEST2, I.floors())
    I.saloon(bL, half, full)
    I.slab(sh, half, 3.900, I.D_CAB, I.Z_CAB, 1, "floor_cab", off=I.WALL_CAB)
    I.wall(sh, half, I.D_CAB, S.Z_FLOOR_ENT, 5, None, "liner_cab", I.WALL_CAB)
    I.wall(sh, half, I.D_CREW, S.Z_FLOOR_ENT, 5, None, "vestibule")
    cab(sh, full)
    return I.mirror_add(Soup(), half, full)


def seat_rows():
    """選ばれている車両の座席の列 [(種類, 左の席数, 右の席数, d, 床の高さ)]。左右は新潟を向いたときの向き。

    2 階は右 (a) が 3 人掛け、1 階と平屋は左 (b) が 3 人掛け。1〜4 号車の 2 階は 3+3 [公]"""
    zu, zl, ze = S.Z_FLOOR_UP, S.Z_FLOOR_LOW, S.Z_FLOOR_ENT
    no, r = S.NO, S.BOGIE_D[1]
    if S.HEAD:
        d = [11.550 + .984 * i for i in range(8)]
        low = [("low", 3, 2, q, zl) for q in d]
        if no == 1:                                          # d は自分の先端（東京方）から。両端の列は左の通路側の席がない
            return I.ends3(d[::-1], zu)[::-1] + low
        return [("low", 2, 3, q, zu) for q in d] + low
    d = [7.530 + .984 * i for i in range(11)]
    low = [("low", 3, 2, q, zl) for q in d]
    g = [7.740 + 1.164 * i for i in range(9)]
    green = [("green", 2, 2, q, zu) for q in g]
    if no in (2, 3, 4):
        up = [("up3", 3, 3, q, zu) for q in d]
    elif no in (10, 11):
        up = green
    elif no == 9:                                            # グリーン 30 席。1 階は新潟方の 2 列分に窓がない
        up, low = green[:7] + [("green", 2, 0, g[7], zu)], low[2:]
    else:
        up = [("low", 2, 3, q, zu) for q in d]
    if no == 8:                                              # 1 階の東京方は売店 [推: 列の割り付け]
        low = low[:6] + [("low", 3, 0, q, zl) for q in d[6:8]]
    flat = {4: [("low", 3, 2, S.BOGIE_D[0] - 2.740, ze), ("low", 3, 2, S.BOGIE_D[0] - 1.780, ze), ("low", 2, 2, S.BOGIE_D[0] - .800, ze)],
            5: [("low", 3, 2, r + .660, ze), ("low", 3, 2, r + 1.640, ze), ("low", 2, 2, r + 2.620, ze)]}.get(no, [])
    return up + low + flat


middle, end_room = I.middle, I.end_room


def seat_yw(sh, z, kind):
    """床の高さ z で、座席の壁側の端の y。3+3 列は壁ぎわまで使う"""
    if kind.startswith("up3"):
        return I.half_width(sh, 14 if S.HEAD else 12, z + 1.02) - .004
    return min(I.half_width(sh, 14 if S.HEAD else 12, z + h) for h in (.15, .62, 1.1)) - .040


if __name__ == "__main__":
    for n, c in S.CARS.items():                              # 定員の確認
        S.use(n)
        k = sum(q[1] + q[2] for q in seat_rows())
        print(n, c["form"], k, "OK" if k == c["seats"] else f"≠ {c['seats']}")
