"""E129 系のマテリアル（glTF でそのまま使える Principled BSDF）。

ステンレスの地肌と帯は 1 色 1 マテリアルで、汚れとヘアラインの画像（textures.grime）を掛ける。塗り分けの境目は
形で切ってあるので、画像の解像度に左右されない。床下と台車はほこりの画像（textures.dust）を箱型の投影で貼る。
"""
import numpy as np

import spec as S
from lib import bl, parts

DUST = dict(img="dust", box=True)
C = S.COLORS
P = {   # 役割: (sRGB の色, 粗さ, 金属, その他)
    # 外板
    "steel_body": (C["steel_body"], 0.40, 0.62, dict(tex=True)),
    "yellow": (C["yellow"], 0.30, 0.0, dict(coat=0.5, tex=True)),
    "pink": (C["pink"], 0.30, 0.0, dict(coat=0.5, tex=True)),
    "white": (C["white"], 0.22, 0.0, dict(coat=0.8, tex=True)),
    "black": (C["black"], 0.10, 0.0, dict(coat=1.0)),
    "rib": (C["rib"], 0.24, 0.95, dict(tex=True)),
    "steel_lip": ((196, 195, 190), 0.24, 0.95, dict(tex=True)),
    "door_out": ((176, 176, 173), 0.36, 0.66, dict(tex=True)),
    "roof": ((104, 107, 112), 0.86, 0.0, dict(tex=True)),
    "roof_side": ((138, 143, 150), 0.42, 0.1, dict(coat=0.25, tex=True)),
    "end_wall": ((156, 156, 152), 0.40, 0.6, {}),
    "gap_cover": ((126, 138, 152), 0.42, 0.0, dict(coat=0.3)),
    # すき間、ゴム、金具
    "gap": ((9, 9, 10), 0.9, 0.0, {}),
    "gasket": ((17, 17, 18), 0.5, 0.0, {}),
    "sash": ((22, 23, 25), 0.35, 0.3, {}),
    "frame_line": ((92, 96, 100), 0.35, 0.6, {}),
    "bolt": ((150, 148, 142), 0.4, 0.8, {}),
    "steel": ((190, 190, 187), 0.27, 1.0, {}),
    "steel_dark": ((78, 74, 70), 0.55, 0.6, {}),
    "alu": ((186, 187, 188), 0.38, 1.0, {}),
    "brass": ((184, 142, 74), 0.38, 0.9, {}),
    "cock": ((206, 124, 52), 0.5, 0.2, {}),
    "copper": ((150, 98, 66), 0.45, 0.9, {}),
    "wiper": ((20, 21, 22), 0.45, 0.3, {}),
    "speaker": ((170, 170, 166), 0.45, 0.4, {}),
    "side_lamp": ((190, 60, 34), 0.2, 0.0, dict(coat=1.0)),
    "side_lamp_dark": ((104, 96, 88), 0.25, 0.2, dict(coat=1.0)),
    "button_ring": ((70, 200, 110), 0.3, 0.0, dict(emit=(60, 220, 110), power=0.8)),
    "tag_yellow": ((238, 186, 32), 0.35, 0.0, dict(coat=0.4)),
    "tag_red": ((186, 34, 30), 0.35, 0.0, dict(coat=0.4)),
    # ガラスと灯
    "glass_side": ((16, 34, 30), 0.03, 0.0, dict(alpha=0.52, coat=1.0)),
    "glass_cab": ((14, 26, 28), 0.02, 0.0, dict(alpha=0.40, coat=1.0)),
    "glass_in": ((90, 104, 102), 0.04, 0.0, dict(alpha=0.18)),
    "glass_dark": ((15, 21, 21), 0.05, 0.0, dict(coat=1.0)),              # 軽量版の窓（室内がないので透かさない）
    "glass_frost": ((214, 212, 200), 0.5, 0.0, {}),
    "lamp_case": ((26, 28, 30), 0.35, 0.2, {}),
    "reflector": ((226, 226, 224), 0.10, 1.0, dict(emit=(236, 242, 255), power=0.6)),
    "lamp": ((255, 255, 250), 0.2, 0.0, dict(emit=(238, 244, 255), power=9.0)),
    "reflector_off": ((206, 208, 208), 0.12, 1.0, {}),
    "lamp_off": ((226, 226, 222), 0.2, 0.0, {}),
    "tail_lens": ((92, 10, 14), 0.12, 0.0, dict(coat=1.0)),
    "tail_lit": ((190, 14, 16), 0.12, 0.0, dict(coat=1.0, emit=(255, 24, 20), power=3.0)),
    "dest_front": ((255, 255, 255), 0.25, 0.0, dict(img="dest", glow=1.1, coat=0.8)),
    "dest_side": ((255, 255, 255), 0.25, 0.0, dict(img="dest", glow=0.9, coat=0.8)),
    # 前面の床下、幌、連結器
    "hood": ((86, 88, 88), 0.75, 0.0, {}),
    "hood_frame": ((168, 170, 170), 0.36, 0.4, {}),
    "door_front": ((158, 154, 146), 0.36, 0.8, {}),
    "apron": ((168, 160, 148), 0.5, 0.5, {}),
    "hose": ((24, 24, 25), 0.6, 0.0, {}),
    "coupler": ((206, 206, 206), 0.55, 0.45, DUST),
    "coupler_face": ((226, 164, 116), 0.5, 0.45, DUST),
    "coupler_box": ((222, 226, 232), 0.5, 0.2, DUST),
    "skirt_front": ((104, 111, 121), 0.34, 0.05, dict(coat=0.4)),
    "plow": ((104, 111, 121), 0.34, 0.05, dict(coat=0.4)),
    # 屋根の上
    "cooler": ((158, 157, 152), 0.40, 0.7, {}),
    "cooler_cap": ((168, 167, 162), 0.38, 0.7, {}),
    "cooler_base": ((84, 86, 89), 0.7, 0.1, {}),
    "resistor_box": ((128, 128, 124), 0.5, 0.6, {}),
    "roof_metal": ((118, 122, 128), 0.5, 0.2, {}),
    "roof_box": ((146, 149, 153), 0.5, 0.3, {}),
    "antenna": ((136, 143, 152), 0.45, 0.0, {}),
    "panta": ((176, 172, 160), 0.40, 0.6, {}),
    "panta_dark": ((92, 93, 94), 0.5, 0.5, {}),
    "slider": ((104, 76, 56), 0.5, 0.7, {}),
    "insulator": ((60, 134, 122), 0.16, 0.0, dict(coat=1.0)),
    # 床下と台車（ほこりの画像に掛ける色）
    "under": ((158, 153, 147), 0.8, 0.05, DUST),
    "under_box": ((214, 206, 192), 0.72, 0.05, DUST),
    "under_new": ((206, 214, 222), 0.6, 0.05, DUST),
    "fin": ((226, 228, 230), 0.55, 0.4, DUST),
    "mesh": ((150, 148, 144), 0.7, 0.3, DUST),
    "bogie": ((160, 154, 146), 0.75, 0.1, DUST),
    "airspring": ((104, 102, 100), 0.7, 0.0, DUST),
    "spring": ((132, 127, 121), 0.65, 0.2, DUST),
    "damper": ((196, 190, 178), 0.6, 0.1, DUST),
    "motor": ((150, 145, 139), 0.75, 0.1, DUST),
    "brake_shoe": ((140, 130, 122), 0.8, 0.2, DUST),
    "conduit": ((146, 142, 136), 0.75, 0.1, DUST),
    "wheel": ((112, 106, 100), 0.38, 0.8, {}),
    "axle": ((102, 96, 90), 0.5, 0.5, {}),
    "brake_disc": ((126, 120, 114), 0.33, 0.85, {}),
    # 客室
    "lining": ((214, 212, 204), 0.45, 0.0, {}),
    "wall": ((236, 230, 218), 0.36, 0.0, dict(emit=(236, 230, 218), power=0.13)),
    "panel": ((238, 236, 230), 0.32, 0.0, dict(coat=0.2, emit=(238, 236, 230), power=0.12)),
    "ceiling": ((232, 231, 226), 0.45, 0.0, dict(emit=(232, 231, 226), power=0.24)),
    "ceiling_mid": ((222, 222, 218), 0.42, 0.0, dict(emit=(222, 222, 218), power=0.18)),
    "grille": ((58, 60, 62), 0.5, 0.4, {}),
    "light": ((255, 254, 250), 0.4, 0.0, dict(emit=(250, 252, 255), power=6.0)),
    "door_in": ((238, 238, 234), 0.24, 0.0, dict(coat=0.5, emit=(238, 238, 234), power=0.10)),
    "door_yellow": ((222, 178, 34), 0.35, 0.0, dict(coat=0.3)),
    "floor": ((116, 118, 122), 0.30, 0.0, dict(coat=0.25)),
    "floor_yellow": ((226, 176, 28), 0.5, 0.0, {}),
    "floor_red": ((160, 74, 82), 0.32, 0.0, dict(coat=0.25)),
    "floor_pink": ((190, 120, 126), 0.32, 0.0, dict(coat=0.25)),
    "seat": ((255, 255, 255), 0.85, 0.0, dict(img="seat")),
    "seat_cushion": ((208, 164, 170), 0.85, 0.0, dict(img="seat", tint=True)),     # 座ぶとんは、同じ柄の濃い赤
    "seat_black": ((44, 44, 48), 0.85, 0.0, {}),
    "seat_stripe": ((255, 255, 255), 0.85, 0.0, dict(img="stripe")),
    "seat_head": ((46, 56, 74), 0.55, 0.0, dict(coat=0.1)),
    "seat_shell": ((214, 217, 214), 0.34, 0.0, dict(coat=0.3, emit=(214, 217, 214), power=0.05)),
    "seat_base": ((150, 150, 148), 0.42, 0.5, {}),
    "armrest": ((26, 26, 28), 0.45, 0.0, {}),
    "grip": ((62, 65, 72), 0.45, 0.0, dict(coat=0.2)),
    "strap": ((30, 30, 32), 0.35, 0.0, dict(coat=0.3)),
    "strap_orange": ((232, 148, 44), 0.35, 0.0, dict(coat=0.3)),
    "pole_yellow": ((236, 164, 28), 0.4, 0.0, dict(coat=0.3)),
    "toilet": ((226, 200, 200), 0.38, 0.0, dict(coat=0.2, emit=(226, 200, 200), power=0.08)),
    "steel_door": ((186, 186, 182), 0.34, 0.85, {}),
    "device_gray": ((120, 118, 112), 0.45, 0.2, {}),
    "fare_blue": ((30, 84, 160), 0.4, 0.0, {}),
    "panel_gray": ((112, 116, 120), 0.4, 0.2, {}),
    "poster": ((255, 255, 255), 0.4, 0.0, dict(img="poster", glow=0.18)),
    "sign": ((255, 255, 255), 0.35, 0.0, dict(img="sign", glow=0.25)),
    "led_in": ((255, 255, 255), 0.35, 0.0, dict(img="sign", glow=1.2)),
    # 乗務員室
    "cab_wall": ((196, 199, 196), 0.5, 0.0, dict(emit=(196, 199, 196), power=0.05)),
    "cab_ceiling": ((206, 208, 204), 0.55, 0.0, dict(emit=(206, 208, 204), power=0.05)),
    "cab_dark": ((26, 29, 32), 0.55, 0.0, {}),
    "floor_cab": ((74, 78, 82), 0.7, 0.0, {}),
    "desk": ((52, 58, 66), 0.45, 0.0, dict(coat=0.1)),
    "device": ((176, 180, 178), 0.45, 0.0, {}),
    "screen": ((8, 10, 12), 0.08, 0.0, dict(coat=1.0, emit=(30, 60, 70), power=0.25)),
    "visor": ((40, 48, 44), 0.12, 0.0, dict(alpha=0.72)),
    "gauges": ((255, 255, 255), 0.25, 0.0, dict(img="gauges", glow=0.55, coat=0.5)),
    "knob_dark": ((20, 20, 21), 0.3, 0.0, dict(coat=1.0)),
    "cab_seat": ((52, 66, 92), 0.9, 0.0, {}),
    "blind": ((58, 66, 70), 0.8, 0.0, {}),
    # 文字とマーク（透過画像）
    "mark": ((255, 255, 255), 0.35, 0.0, dict(img="mark", cut=True, coat=0.3)),
}
BOX_UV = tuple(k for k, v in P.items() if v[3].get("box"))
PRE = "E129_"


def _image(nt, img):
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = img
    return n


def _multiply(nt, img, col, b):
    n = _image(nt, img)
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
    mx.inputs["Factor"].default_value = 1.0
    nt.links.new(n.outputs["Color"], mx.inputs[6])
    mx.inputs[7].default_value = (*bl.srgb_to_lin(col), 1)
    nt.links.new(mx.outputs[2], b.inputs["Base Color"])


def build(tex=None):
    """tex: {名前: bpy の画像}。None なら単色"""
    tex = tex or {}
    out = parts.Mats()
    for role, (col, rough, metal, o) in P.items():
        m = bl.principled(PRE + role, col, rough, metal, srgb=True, alpha=o.get("alpha", 1.0), coat=o.get("coat", 0.0))
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Coat Roughness"].default_value = 0.06
        if "emit" in o:
            b.inputs["Emission Color"].default_value = (*bl.srgb_to_lin(o["emit"]), 1)
            b.inputs["Emission Strength"].default_value = o["power"]
        if o.get("tex") and "grime" in tex:
            _multiply(nt, tex["grime"], col, b)
        if o.get("img") in tex:
            if o.get("box") or o.get("tint"):
                _multiply(nt, tex[o["img"]], col, b)
            else:
                n = _image(nt, tex[o["img"]])
                nt.links.new(n.outputs["Color"], b.inputs["Base Color"])
                if "glow" in o:
                    nt.links.new(n.outputs["Color"], b.inputs["Emission Color"])
                    b.inputs["Emission Strength"].default_value = o["glow"]
                if o.get("cut"):
                    nt.links.new(n.outputs["Alpha"], b.inputs["Alpha"])
        m.use_backface_culling = "alpha" not in o
        out[role] = m
    return out


def box_uv(soup, scale=1.0):
    """ほこりの画像を貼る材質に、いちばん近い軸の向きから見た位置を UV として付ける"""
    for i, (p, n, m) in enumerate(zip(soup.P, soup.N, soup.M)):
        k = np.isin(m, BOX_UV)
        if not k.any():
            continue
        a = np.abs(n[k].mean(1)).argmax(1)
        q = p[k]
        u = np.where((a == 0)[:, None], q[..., 1], q[..., 0])
        v = np.where((a == 2)[:, None], q[..., 1], q[..., 2])
        t = np.array(soup.T[i], float)
        t[k] = np.stack([u, v], -1) / scale
        soup.T[i] = t
    return soup
