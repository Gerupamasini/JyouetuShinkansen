"""E1 系先頭車の外板の形（numpy / scipy だけで動く。bpy は使わない）。

断面の式は E4 系と同じ（../e4/hull.py: 船体と天蓋を滑らかな最大値でつなぐ）。係数の節点と値だけが違う。
E1 系の先頭は、E4 系のような左右のフェンダーが無い 1 枚の凸面で、天蓋との間の谷はごく浅い。
係数は photo.py が写真から最小二乗で決めて shape.json に書く。

座標: d = 先端からの距離（後ろ向きが正）、y = 左が正、z = レール上面から上 [m]
"""
import importlib.util
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location("e4_hull", os.path.join(HERE, "..", "e4", "hull.py"))
_m = importlib.util.module_from_spec(_s)
_s.loader.exec_module(_m)

KN = _m.KN = {
    "W":  [0, .03, .12, .3, .6, 1.0, 1.6, 2.3, 3.0, 4.0, 5.0, 6.5, 8.5, 10.5],
    "zw": [0, .3, 1.0, 2.0, 3.0, 5.0, 7.5, 10.5],
    "Hu": [0, .03, .12, .3, .6, 1.0, 1.6, 2.3, 3.0, 3.6, 4.2, 4.9, 5.6, 6.4, 7.2, 8.0, 8.8, 9.6, 10.5],
    "Hl": [0, .03, .12, .3, .6, 1.0, 1.6, 2.3, 3.2, 10.5],
    "fy": [0, 1.0, 1.7, 2.3, 2.9, 3.5, 4.5, 6.0, 8.0, 10.5],
    "fz": [0, 1.0, 1.7, 2.3, 2.9, 3.5, 4.5, 6.0, 8.0, 10.5],
    "cr": [0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.5, 8.0, 9.2, 10.5],
    "ln": [0, 1.0, 2.0, 3.0, 4.0, 5.5, 7.0, 8.8, 10.5],
    "gy": [0, .5, 1.0, 1.5, 2.0, 2.6, 3.4, 5.0, 10.5],
    "gz": [0, .5, 1.0, 1.5, 2.0, 2.6, 3.4, 5.0, 10.5],
    "Zc": [2.0, 2.6, 3.2, 3.7, 4.2, 4.7, 5.3, 6.0, 6.8, 7.7, 8.6, 9.5, 10.5],
    "ac": [2.0, 3.0, 4.0, 5.0, 6.0, 7.5, 9.0, 10.5],
    "pc": [2.0, 4.0, 6.0, 10.5],
    "kv": [2.0, 4.0, 7.0, 10.5],
}
BUMPS = _m.BUMPS = ()
RELIEF = _m.RELIEF = {"gr": ((.60, .45, 18), (0.0, .28, 7))}       # 最初の節、間隔、個数（d, |y|）
REACH = _m.REACH = (.05, 9.2)
END = _m.END = 10.5
SQ, QU, QL = _m.SQ, _m.QU, _m.QL
Hull, section = _m.Hull, _m.section


def load(path=None):
    with open(path or os.path.join(HERE, "shape.json"), encoding="utf-8") as f:
        return Hull(json.load(f)["coef"])
