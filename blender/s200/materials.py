"""200 系のマテリアル。E2 系の表 (../e2/materials.py) に、200 系の色を足す。

塗装は 1 色 1 マテリアルで、汚れと影の画像（textures.grime）を掛ける。塗り分けの境目は形で切ってある。
"""
import spec as S
from common import e2

for _n in ("RED", "PINK", "WALKWAY", "COVER"):                # E2 系だけの色。表を読むために置き、下で除く
    setattr(S, _n, S.WHITE)
_b = e2("materials")
PREFIX = "S200_"
_paint = dict(coat=1.0, tex=True)
_lamp = (255, 226, 178)
P = dict(_b.P)
for k in ("red", "pink", "blue_dull", "walk", "end_white", "roof_pad", "pillar", "pillar_rim", "cover_grey", "cover_slope", "cover_step", "cover_walk", "cover_foot", "cover_in", "lamp_house", "lamp_bezel", "reflector", "lens", "tail",
          "led_small", "led_res", "seat_g", "seat_p", "seat_b", "hood_white", "hood_blue", "hood_red", "hood_pink", "wood", "ceiling_dark", "poster"):
    P.pop(k, None)
P.update({
    # 塗装
    "cream": (S.CREAM, 0.24, 0.0, _paint),
    "green14": (S.GREEN14, 0.22, 0.0, _paint),
    "white": (S.WHITE, 0.20, 0.0, _paint),
    "blue": (S.BLUE, 0.20, 0.0, _paint),
    "line": (S.LINE, 0.22, 0.0, _paint),
    "roof": ((96, 95, 92), 0.62, 0.0, dict(tex=True, coat=0.1, coat_rough=0.4)),            # 屋根の灰色 [写真 funini 02・03]
    "roof_pale": ((158, 156, 146), 0.55, 0.0, dict(tex=True, coat=0.2, coat_rough=0.3)),
    "roof_dark": ((66, 65, 62), 0.75, 0.1, {}),
    "roof_cover": ((196, 190, 170), 0.5, 0.0, dict(coat=0.3, coat_rough=0.2)),                 # パンタグラフまわりのベージュの覆い
    "ac_cover": ((98, 97, 93), 0.55, 0.1, dict(coat=0.15, coat_rough=0.3)),
    "ac_slat": ((80, 79, 76), 0.55, 0.3, {}),
    "coupling": ((112, 108, 98), 0.55, 0.5, {}),
    "bogie": ((138, 134, 126), 0.55, 0.1, {}),                                                # 展示台車の明るい灰色 [写真]。走っている車両の汚れの分だけ暗くした [推]
    "bogie_frame": ((132, 128, 120), 0.55, 0.1, {}),
    "airspring": ((140, 136, 128), 0.5, 0.05, {}),
    "axle_cap": ((34, 34, 34), 0.5, 0.2, {}),
    "bellows": ((26, 25, 25), 0.55, 0.0, {}),
    "brass": ((134, 112, 72), 0.45, 0.7, {}),
    "end_body": (S.CREAM, 0.5, 0.0, dict(coat=0.2)),
    "end_metal": ((168, 168, 160), 0.4, 0.5, {}),
    # すき間、ゴム、金具
    "seam": ((120, 116, 104), 0.6, 0.0, {}),
    "line_dark": ((58, 56, 52), 0.7, 0.0, {}),
    "frit": ((11, 11, 12), 0.06, 0.0, dict(coat=1.0)),
    "frame_metal": ((150, 142, 128), 0.34, 0.85, {}),                     # 前面窓の枠: 無塗装の金属 [写真 F・K]
    "window_frame": ((122, 118, 110), 0.36, 0.7, {}),
    "screw": ((112, 106, 96), 0.35, 0.9, {}),
    "slat": ((152, 152, 144), 0.45, 0.4, {}),
    "drip": ((188, 186, 176), 0.35, 0.6, {}),
    "sign": ((255, 255, 255), 0.12, 0.0, dict(img="sign", glow=0.7, coat=1.0)),
    "step_plate": ((176, 178, 178), 0.38, 0.7, {}),
    "wiper_base": ((132, 128, 118), 0.38, 0.8, {}),
    # 灯
    "lamp_ring": ((156, 152, 142), 0.30, 0.85, {}),
    "lamp_bezel": ((146, 143, 136), 0.38, 0.8, {}),
    "lamp": ((206, 202, 190), 0.16, 0.3, dict(coat=1.0)),
    "lamp_on": ((214, 210, 200), 0.16, 0.3, dict(coat=1.0, emit=_lamp, power=30.0)),
    "red_on": ((90, 10, 12), 0.20, 0.0, dict(coat=1.0, emit=(255, 18, 12), power=4.6)),
    "lamp_tube": ((158, 156, 148), 0.42, 0.25, {}),
    "lamp_tube_head": ((196, 160, 110), 0.24, 0.9, dict(emit=(255, 170, 84), power=0.22)),
    "lamp_tube_tail": ((120, 30, 26), 0.24, 0.8, dict(emit=(255, 22, 14), power=0.34)),
    "lamp_back": ((58, 54, 50), 0.5, 0.3, {}),
    "lamp_back_head": ((88, 72, 54), 0.5, 0.3, dict(emit=(255, 184, 110), power=0.16)),
    "lamp_back_tail": ((84, 16, 14), 0.5, 0.2, dict(emit=(255, 20, 12), power=0.55)),
    "glass_lamp": ((24, 30, 32), 0.02, 0.0, dict(alpha=0.26, coat=1.0)),
    # 室内
    "ceiling": ((232, 228, 212), 0.6, 0.0, dict(emit=(232, 226, 204), power=0.26)),
    "ceiling_mid": ((196, 192, 176), 0.6, 0.0, dict(emit=(200, 192, 170), power=0.16)),
    "lower": ((128, 128, 122), 0.6, 0.0, dict(emit=(128, 126, 118), power=0.06)),             # 窓の下の灰色の壁 [写真 funini 12]
    "partition": ((168, 128, 82), 0.5, 0.0, dict(emit=(168, 122, 74), power=0.10)),
    "door_in": ((150, 148, 138), 0.35, 0.6, {}),
    "seat_f": ((255, 255, 255), 0.9, 0.0, dict(img="seat_f")),
    "seat_o": ((255, 255, 255), 0.9, 0.0, dict(img="seat_o")),
    "seat_n": ((255, 255, 255), 0.9, 0.0, dict(img="seat_n")),
    "arm_brown": ((98, 62, 42), 0.45, 0.0, dict(coat=0.3)),
    "arm_blue": ((60, 84, 120), 0.5, 0.0, {}),
    "curtain": ((178, 176, 168), 0.95, 0.0, dict(emit=(178, 174, 162), power=0.10)),
    "poster": ((206, 78, 60), 0.4, 0.0, {}),
    "poster_g": ((112, 158, 84), 0.4, 0.0, {}),
    "seat_dark": ((88, 84, 76), 0.95, 0.0, {}),                                                 # 登場時の座席の両脇の暗い布 [写真]
    "seat_net": ((58, 56, 52), 0.9, 0.0, {}),
    "arm_gold": ((168, 136, 92), 0.45, 0.1, dict(coat=0.3)),
    "rack_low": ((142, 138, 130), 0.55, 0.2, {}),
    "tag": ((222, 214, 186), 0.5, 0.0, {}),
    "door_brown": ((96, 74, 56), 0.5, 0.0, dict(coat=0.2)),
    "tail_lamp": ((150, 24, 22), 0.3, 0.0, dict(coat=0.6)),
})


def build(variant, tex=None):
    """{役割: マテリアル}"""
    from lib import bl
    jnr = S.VARIANTS[variant]["jnr"]
    tab = dict(P)
    tab["end_body"] = (S.CREAM if jnr else (216, 215, 206), *P["end_body"][1:])
    if jnr:
        tab["roof_pale"] = ((98, 97, 95), *P["roof_pale"][1:])           # 登場時は、屋根の前の端の板も灰色 [写真 F]
        tab["lower"] = ((150, 146, 142), *P["lower"][1:])
        tab["partition"] = ((168, 164, 164), 0.55, 0.0, dict(emit=(168, 162, 158), power=0.10))          # 登場時の仕切りは灰色 [写真]
    keep = _b.P
    _b.P = tab
    try:
        out = _b.build(tex)
    finally:
        _b.P = keep
    for role, m in out.items():
        m.name = PREFIX + role
    _ = bl
    return out
