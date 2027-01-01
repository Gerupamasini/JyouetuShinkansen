"""E7 のマテリアル（glTF でそのまま使える Principled BSDF）。

塗装は 1 色 1 マテリアルで、汚れと影の画像（textures.grime）を掛ける。
塗り分けの境目は形で切ってあるので、画像の解像度に左右されない。
"""
import spec as S
from lib import bl, parts

P = {   # 役割: (sRGB の色, 粗さ, 金属, その他)
    # 塗装
    "white": (S.WHITE, 0.20, 0.0, dict(coat=1.0, tex=True)),
    "blue": (S.BLUE, 0.18, 0.0, dict(coat=1.0, tex=True)),
    "copper": (S.COPPER, 0.26, 0.25, dict(coat=1.0, tex=True)),           # 写真では金属の粉が入ったような光り方をする
    "roof": (S.ROOF, 0.50, 0.0, dict(coat=0.2, coat_rough=0.35, tex=True)),
    "roof_band": (S.ROOF_BAND, 0.60, 0.0, dict(coat=0.1, coat_rough=0.4, tex=True)),
    "plow": ((206, 206, 202), 0.45, 0.0, dict(coat=0.3, coat_rough=0.3)),  # 排障板。側面の白より少し灰色 [写真 c12]
    "end_white": ((214, 212, 206), 0.5, 0.0, dict(coat=0.2)),
    # すき間、ゴム、金具
    "gap": ((12, 12, 13), 0.85, 0.0, {}),
    "seam": ((112, 112, 112), 0.6, 0.0, {}),
    "gasket": ((18, 18, 20), 0.5, 0.0, {}),
    "seal_tan": ((92, 86, 78), 0.6, 0.0, {}),                             # 前面の窓の目地 [写真 c12]
    "recess": ((150, 150, 146), 0.5, 0.1, {}),
    "alu": ((182, 184, 186), 0.32, 1.0, {}),
    "bolt": ((124, 124, 122), 0.45, 0.8, {}),
    "drip": ((196, 194, 188), 0.4, 0.2, {}),
    "sill": ((128, 140, 158), 0.35, 0.6, {}),                             # 客用扉の敷居 [写真 c12]
    # ガラス
    "canopy": ((5, 8, 14), 0.03, 0.0, dict(coat=1.0)),                    # 前面のガラスの、裏を黒く塗ってあるところ
    "glass_side": ((20, 24, 26), 0.03, 0.0, dict(alpha=0.55, coat=1.0)),
    "glass_cab": ((6, 34, 40), 0.02, 0.0, dict(alpha=0.55, coat=1.0)),    # 青緑の色つきガラス [写真 c12]
    "glass_lamp": ((226, 234, 236), 0.02, 0.0, dict(alpha=0.10, coat=1.0)),
    "glass_dark": ((10, 12, 14), 0.05, 0.0, dict(coat=1.0)),              # 軽量版の窓
    # 屋根上の機器
    "cover_blue": ((36, 68, 142), 0.34, 0.0, dict(coat=0.5, coat_rough=0.15)),       # ケーブルの覆い [写真 c09・t2]
    "cover_grey": ((150, 154, 160), 0.38, 0.0, dict(coat=0.4, coat_rough=0.2)),
    "duct": ((108, 118, 134), 0.45, 0.1, dict(coat=0.2, coat_rough=0.3)),
    "roof_plate": ((124, 126, 130), 0.5, 0.1, dict(coat=0.2, coat_rough=0.35)),
    "cover_in": ((64, 66, 70), 0.7, 0.0, {}),
    "insulator": ((206, 204, 196), 0.18, 0.0, dict(coat=0.8)),
    "panta": ((150, 150, 148), 0.40, 0.7, {}),
    "panta_dark": ((62, 58, 54), 0.6, 0.4, {}),
    "panta_red": ((168, 40, 34), 0.45, 0.1, {}),                          # ひじの継ぎ手とホーン [写真 c08・t2]
    "cable": ((24, 24, 26), 0.6, 0.0, {}),
    "antenna": ((44, 60, 104), 0.35, 0.0, dict(coat=0.5)),
    # 灯
    "lamp_rim": ((22, 18, 28), 0.35, 0.0, dict(coat=0.6)),
    "lamp_floor": ((26, 33, 35), 0.35, 0.2, {}),
    "lamp_house": ((58, 72, 74), 0.4, 0.3, {}),
    "reflector": ((206, 206, 200), 0.10, 1.0, {}),
    "lamp_dish": ((168, 168, 158), 0.24, 0.75, dict(emit=(255, 238, 178), power=0.7)),          # 灯に照らされる皿の内側
    "lamp_ring": ((104, 72, 54), 0.25, 0.8, {}),
    "lens": ((118, 124, 126), 0.03, 0.0, dict(coat=1.0, emit=(255, 243, 210), power=6.0)),
    "lens_ball": ((112, 116, 110), 0.03, 0.0, dict(coat=1.0, emit=(255, 238, 180), power=2.6)),
    "button_red": ((120, 24, 22), 0.35, 0.0, {}),
    "tail": ((118, 34, 24), 0.25, 0.0, dict(coat=1.0)),                    # 前照灯を点けている間は消えている
    "side_lamp": ((190, 60, 24), 0.2, 0.0, dict(coat=1.0)),
    "led": ((255, 255, 255), 0.12, 0.0, dict(img="led", glow=1.3, coat=1.0)),
    "led_small": ((255, 255, 255), 0.12, 0.0, dict(img="led_small", glow=1.3, coat=1.0)),        # 自由席
    "led_res": ((255, 255, 255), 0.12, 0.0, dict(img="led_res", glow=1.3, coat=1.0)),            # 指定席
    "led_green": ((255, 255, 255), 0.12, 0.0, dict(img="led_green", glow=1.3, coat=1.0)),        # グリーン車
    "led_gran": ((255, 255, 255), 0.12, 0.0, dict(img="led_gran", glow=1.3, coat=1.0)),          # グランクラス
    "louver": ((96, 98, 100), 0.6, 0.2, {}),
    # 室内（共通）
    "reveal": ((222, 220, 212), 0.55, 0.0, {}),
    "liner": ((232, 230, 222), 0.6, 0.0, dict(emit=(232, 226, 210), power=0.14)),
    "liner_cab": ((70, 74, 78), 0.7, 0.0, dict(emit=(70, 74, 78), power=0.05)),
    "ceiling": ((236, 234, 226), 0.6, 0.0, dict(emit=(236, 230, 212), power=0.26)),
    "ceiling_cove": ((240, 238, 230), 0.6, 0.0, dict(emit=(244, 238, 222), power=0.55)),       # 光の線に照らされる、荷棚の上の曲面
    "ceil_bronze": ((128, 114, 104), 0.45, 0.2, dict(emit=(128, 108, 92), power=0.10)),
    "bin": ((234, 226, 214), 0.35, 0.0, dict(coat=0.3, emit=(230, 214, 196), power=0.22)),
    "light": ((255, 252, 238), 0.5, 0.0, dict(emit=(255, 247, 226), power=5.0)),
    "light_warm": ((255, 236, 200), 0.5, 0.0, dict(emit=(255, 214, 150), power=4.0)),
    "floor": ((255, 255, 255), 0.55, 0.0, dict(img="floor")),
    "floor_side": ((112, 74, 62), 0.85, 0.0, {}),
    "floor_deck": ((108, 98, 92), 0.6, 0.0, {}),
    "floor_cab": ((36, 38, 40), 0.95, 0.0, {}),
    "gold": ((186, 162, 118), 0.42, 0.15, dict(emit=(196, 168, 122), power=0.05)),       # 荷棚の下と仕切りの、金色がかった板 [写真 c21・c24]
    "panel_grey": ((206, 202, 194), 0.5, 0.0, dict(emit=(200, 194, 180), power=0.10)),
    "door_in": ((150, 146, 138), 0.32, 0.5, {}),
    "rack": ((190, 188, 182), 0.32, 0.6, {}),
    "sign": ((240, 238, 230), 0.4, 0.0, {}),
    "sign_dark": ((40, 38, 38), 0.4, 0.0, {}),
    "steel": ((196, 198, 200), 0.22, 1.0, {}),
    # 普通車の座席 [写真 c21・c24]
    "tartan": ((255, 255, 255), 0.9, 0.0, dict(img="tartan")),
    "seat_char": ((255, 255, 255), 0.92, 0.0, dict(img="charcoal")),
    "seat_shell": ((74, 72, 74), 0.6, 0.0, {}),
    "seat_arm": ((52, 52, 56), 0.35, 0.0, {}),
    "seat_table": ((168, 164, 158), 0.45, 0.0, {}),
    "seat_net": ((44, 44, 48), 0.9, 0.0, {}),
    "strap": ((116, 34, 54), 0.8, 0.0, {}),
    "cover_white": ((224, 218, 206), 0.9, 0.0, {}),
    # グリーン車 [写真 c23]
    "navy": ((255, 255, 255), 0.85, 0.0, dict(img="navy")),
    "navy_mid": ((255, 255, 255), 0.85, 0.0, dict(img="navy_mid")),
    "carpet": ((255, 255, 255), 0.95, 0.0, dict(img="carpet")),
    "brass": ((196, 170, 122), 0.32, 0.7, {}),
    # グランクラス [写真 c07・c22]
    "leather": ((226, 214, 192), 0.42, 0.0, dict(coat=0.15, coat_rough=0.4)),
    "leather_line": ((198, 184, 160), 0.55, 0.0, {}),
    "shell_white": ((236, 232, 222), 0.25, 0.0, dict(coat=0.8)),
    "carpet_wine": ((255, 255, 255), 0.95, 0.0, dict(img="carpet_wine")),
    "wall_plum": ((128, 100, 100), 0.55, 0.0, dict(emit=(128, 98, 92), power=0.12)),
    "wood_dark": ((84, 52, 40), 0.35, 0.0, dict(coat=0.5)),
    # 運転台
    "desk": ((66, 74, 80), 0.6, 0.0, {}),
    "desk_dark": ((26, 27, 30), 0.5, 0.0, {}),
    "screen": ((8, 14, 20), 0.15, 0.0, dict(emit=(40, 104, 128), power=0.5)),
    "screen_led": ((24, 14, 4), 0.2, 0.0, dict(emit=(255, 170, 60), power=0.6)),
    "cab_seat": ((40, 46, 58), 0.85, 0.0, {}),
    "lever": ((190, 190, 188), 0.35, 0.6, {}),
    # 文字（透過画像）
    "mark": ((255, 255, 255), 0.30, 0.0, dict(img="mark", cut=True, coat=0.8)),
    # 連結面・床下
    "hood": ((214, 196, 168), 0.8, 0.0, {}),                              # 車体の間の、うすい橙色の幌 [写真 c09・c16]
    "hood_low": ((26, 26, 28), 0.85, 0.0, {}),
    "hood_orange": ((206, 122, 64), 0.7, 0.0, {}),
    "hood_in": ((60, 60, 60), 0.85, 0.0, {}),
    "hood_frame": ((148, 150, 150), 0.45, 0.6, {}),
    "under": ((78, 80, 83), 0.75, 0.2, {}),
    "under_dark": ((18, 18, 19), 0.9, 0.0, {}),
    "coupling": ((112, 74, 58), 0.6, 0.4, {}),
    # 台車
    "bogie": ((112, 113, 114), 0.55, 0.15, {}),
    "bogie_frame": ((118, 119, 120), 0.55, 0.15, {}),
    "steel_dark": ((58, 57, 56), 0.5, 0.6, {}),
    "wheel": ((96, 90, 84), 0.42, 0.75, {}),
    "axle": ((84, 82, 80), 0.45, 0.7, {}),
    "brake_disc": ((112, 108, 104), 0.33, 0.85, {}),
    "brake_shoe": ((50, 44, 40), 0.85, 0.2, {}),
    "spring": ((52, 53, 55), 0.5, 0.4, {}),
    "damper": ((78, 80, 83), 0.4, 0.3, {}),
    "gearbox": ((74, 76, 78), 0.55, 0.3, {}),
    "rubber": ((18, 18, 18), 0.8, 0.0, {}),
    "black_plastic": ((20, 20, 21), 0.55, 0.0, {}),
    "conduit": ((34, 35, 37), 0.7, 0.2, {}),
}


def build(tex=None):
    """tex: {名前: bpy の画像}。None なら単色"""
    tex = tex or {}
    out = parts.Mats()
    for role, (col, rough, metal, o) in P.items():
        m = bl.principled("E7_" + role, col, rough, metal, srgb=True, alpha=o.get("alpha", 1.0), coat=o.get("coat", 0.0))
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Coat Roughness"].default_value = o.get("coat_rough", 0.03)
        if "emit" in o:
            b.inputs["Emission Color"].default_value = (*bl.srgb_to_lin(o["emit"]), 1)
            b.inputs["Emission Strength"].default_value = o["power"]
        if o.get("tex") and "grime" in tex:
            n = nt.nodes.new("ShaderNodeTexImage")
            n.image = tex["grime"]
            n.extension = "EXTEND"                       # 繰り返しにすると、屋根の中心で床側の暗い画素が混ざって筋になる
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
            mx.inputs["Factor"].default_value = 1.0
            nt.links.new(n.outputs["Color"], mx.inputs[6])
            mx.inputs[7].default_value = (*bl.srgb_to_lin(col), 1)
            nt.links.new(mx.outputs[2], b.inputs["Base Color"])
        if o.get("img") in tex:
            n = nt.nodes.new("ShaderNodeTexImage")
            n.image = tex[o["img"]]
            nt.links.new(n.outputs["Color"], b.inputs["Base Color"])
            if "glow" in o:
                nt.links.new(n.outputs["Color"], b.inputs["Emission Color"])
                b.inputs["Emission Strength"].default_value = o["glow"]
            if o.get("cut"):
                nt.links.new(n.outputs["Alpha"], b.inputs["Alpha"])
        m.use_backface_culling = "alpha" not in o
        out[role] = m
    return out
