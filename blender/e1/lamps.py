"""前照灯と尾灯: 形と、点灯・消灯の切り替え。切り替えの仕組みは E4 系 (../e4/lights.py) と同じ。

E1 系は前面窓の下の四角い窓に、左右 2 灯ずつが並ぶ。尾灯は同じ灯に赤いフィルターを掛ける [写真]。
灯の直径・奥行き・反射鏡の形は推定。
"""
import math

import numpy as np

import lights as L
import spec as S
from details import UP, X, box, lathe
from mesh import Soup

FWD = L.FWD
MATS = L.MATS = {
    "beam_bowl": {"head": "beam_bowl_on", "tail": "beam_bowl_red"},
    "lamp_a": {"head": "lamp_a_on", "tail": "red_a_on"},
    "lamp_b": {"head": "lamp_b_on", "tail": "red_b_on"},
    "beam_glass": {"head": "beam_glass_on", "tail": "beam_glass_red"},
    "lamp_house": {"head": "lamp_house_head", "tail": "lamp_house_tail"},
    "glass_lamp": {"head": "glass_lamp_on", "tail": "glass_lamp_on"},
    "lamp_rim": {},
}
STATES = L.STATES = {"Forward": dict(N="head", T="tail"), "Reverse": dict(N="tail", T="head"), "Off": {}}
L.PAIR = ()
register, mesh_for, build, show = L.register, L.mesh_for, L.build, L.show


def end_of(car, sets=1):
    return "T" if car == 1 else "N"


L.end_of = end_of


def _shape(lite):
    s = Soup()
    seg = 18 if lite else 44
    for (p, r), core in zip(S.LAMPS, ("lamp_a", "lamp_b")):
        c = np.array([X(p[0]), p[1], p[2]])
        back = -(S.LAMP_BACK - p[0])
        lathe(s, c, FWD, [(r * 1.04, back), (r * 1.04, .002), (r * 1.13, .006), (r * 1.13, .016), (r * 1.05, .021), (r * .985, .016)], "lamp_rim", seg)
        ks = (.985, .75, .45, .18, 0) if lite else (.985, .93, .85, .75, .63, .50, .36, .24, .12, 0)
        lathe(s, c, FWD, [(r * k, .012 - .060 * (1 - k * k)) for k in ks], "beam_bowl", seg)
        L._dome(c, .015, .020, core, s, 8 if lite else 16, 2 if lite else 5, -.044)
        if not lite:
            lathe(s, c, FWD, [(.018, -.022), (.018, -.018), (.007, -.014), (0, -.013)], "lamp_rim", 16)
            L._ribbed(s, c + FWD * .014, r * .985, .010, .0095, "beam_glass")
    if not lite:                                              # 灯を留める板と、灯の間の仕切り
        (a, _), (b, r) = S.LAMPS
        box(s, [X(S.LAMP_BACK - .020), .5 * (a[1] + b[1]), a[2] - .012], np.eye(3), (.006, .205, .105), "lamp_rim", .003)
        for y in (a[1] + .062, b[1] - .062):
            for z in (-.082, .082):
                lathe(s, [X(S.LAMP_BACK - .026), y, a[2] + z], [1, 0, 0], [(.009, 0), (.009, .006), (0, .007)], "lamp_rim", 8)
    return s


L._shape = _shape


def sockets():
    """灯の目印 [(名前, 中心, 半径)]。前照灯と尾灯は同じ場所で、点いている方の材質が選ばれる"""
    out = []
    for (p, r), k in zip(S.LAMPS, "ab"):
        for role in ("lamp", "red"):
            for side, g in (("L", 1), ("R", -1)):
                out.append((f"Lamp_{role}_{k}_{side}", (X(p[0]), p[1] * g, p[2]), r))
    return out


_ = (math, UP)
