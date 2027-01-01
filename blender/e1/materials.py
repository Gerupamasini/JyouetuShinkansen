"""E1 系のマテリアル。E4 系の表 (../e4/materials.py) に、E1 系の色と灯を足す。

塗装は 1 色 1 マテリアル（汚れの画像を掛ける）。旧塗装では "white" がスカイグレー、"blue" がシルバーグレーになる。
"""
import spec as S
from common import e4

_b = e4("materials")
PREFIX = _b.PREFIX = "E1_"
P = _b.P
_lamp = dict(coat=1.0)
P.update({
    "line_w": (S.LINE_W, 0.22, 0.0, dict(coat=1.0, tex=True)),
    "line_b": (S.LINE_B, 0.22, 0.0, dict(coat=1.0, tex=True)),
    "roof_plate": ((206, 201, 190), 0.55, 0.0, dict(tex=True)),
    "antislip": ((116, 116, 118), 0.95, 0.0, dict(tex=True)),
    "slat": ((196, 199, 201), 0.45, 0.1, {}),                    # 吸込口と格子の羽根
    "slat_dark": ((92, 94, 96), 0.55, 0.1, {}),
    "plow_edge": ((214, 217, 220), 0.32, 0.4, {}),
    "duct_white": ((222, 222, 218), 0.45, 0.0, dict(coat=0.3)),
    "roof_mesh": ((58, 60, 63), 0.6, 0.4, {}),
    # 台車 [写真 am/02]
    "axle_cap": ((112, 104, 94), 0.6, 0.2, {}),
    "bracket_white": ((196, 198, 198), 0.5, 0.05, {}),
    "bellows": ((58, 60, 64), 0.8, 0.0, {}),
    "chrome": ((190, 192, 194), 0.18, 1.0, {}),
    # 灯: 1 つの窓に 2 灯。尾灯のときは、赤いフィルターを通して同じ場所が赤く光る [写真]
    "lamp_house": ((126, 127, 126), 0.50, 0.15, {}),
    "lamp_house_head": ((126, 127, 126), 0.50, 0.15, dict(emit=(255, 214, 160), power=0.12)),
    "lamp_house_tail": ((96, 60, 58), 0.50, 0.15, dict(emit=(255, 26, 20), power=0.16)),
    "lamp_a": ((214, 210, 200), 0.20, 0.3, _lamp), "lamp_b": ((214, 210, 200), 0.20, 0.3, _lamp),
    "lamp_a_on": ((214, 210, 200), 0.20, 0.3, dict(coat=1.0, emit=(255, 224, 172), power=36.0)),
    "lamp_b_on": ((214, 210, 200), 0.20, 0.3, dict(coat=1.0, emit=(255, 224, 172), power=36.0)),
    "red_a_on": ((90, 10, 12), 0.20, 0.0, dict(coat=1.0, emit=(255, 18, 12), power=3.4)),
    "red_b_on": ((90, 10, 12), 0.20, 0.0, dict(coat=1.0, emit=(255, 18, 12), power=3.4)),
    "beam_bowl_red": ((120, 40, 40), 0.20, 0.8, dict(emit=(255, 20, 14), power=1.1)),
    "beam_glass_red": ((150, 40, 40), 0.06, 0.0, dict(alpha=0.45, coat=1.0, emit=(255, 20, 12), power=1.3)),
    # 室内: 天井は 1 階・2 階ともクリーム色で、床は焦げ茶、通路はつやのある灰緑 [写真 fun/10〜15]
    "ceiling_up": ((226, 222, 202), 0.55, 0.0, dict(emit=(226, 222, 200), power=0.20)),
    "ceiling_low": ((226, 222, 202), 0.55, 0.0, dict(emit=(226, 222, 200), power=0.20)),
    "floor": ((62, 54, 44), 0.90, 0.0, {}),
    "aisle": ((92, 92, 78), 0.28, 0.0, {}),
    "door_blue": ((168, 88, 44), 0.42, 0.0, dict(emit=(168, 88, 44), power=0.14)),             # 仕切りの引き戸は赤茶の木目
    "door_yellow": ((168, 88, 44), 0.42, 0.0, dict(emit=(168, 88, 44), power=0.14)),
    "partition": ((186, 156, 116), 0.5, 0.0, dict(emit=(186, 150, 104), power=0.18)),
    # 外幌の板はクリーム色
    "strip_white": ((214, 205, 180), 0.6, 0.0, {}),
})


def build(variant, tex=None):
    old = variant == "green"
    P["white"] = (S.SKY if old else S.WHITE, *P["white"][1:])
    P["blue"] = (S.SILVER if old else S.BLUE, *P["blue"][1:])
    P["plow"] = (S.SILVER if old else S.BLUE, *P["plow"][1:])
    P["strip_blue"] = ((206, 200, 184) if old else (42, 58, 96), *P["strip_blue"][1:])
    P["mark_line"] = ((150, 160, 168) if old else (92, 108, 160), *P["mark_line"][1:])
    m = _b.build(variant, tex)
    if old:                                                    # 旧塗装の外幌は、帯の高さもクリーム色のまま [写真 jt]
        b = m["strip_band"].node_tree.nodes["Principled BSDF"].inputs["Base Color"]
        b.default_value = m["strip_white"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
    return m
