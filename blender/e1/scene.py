"""表示用の場面: 空、太陽、線路、カメラ（Cycles）。作り方は E4 系 (../e4/scene.py) と同じで、視点だけが違う。"""
import bpy
from mathutils import Vector

import spec as S
from common import e4

_b = e4("scene")
# 名前: (号車, カメラの位置, 注視点, 焦点距離 mm)。位置はその車両の座標（中心が原点、1 号車は自分の先端が +x）
VIEWS = {
    "front34": (12, (25.4, 8.4, 2.3), (6.4, 0.3, 1.95), 46),
    "side": (12, (0.0, 40.0, 2.3), (0.0, 0.0, 2.1), 52),
    "front": (12, (44.0, 0.0, 2.6), (0.0, 0.0, 2.2), 130),
    "nose": (12, (18.2, 5.6, 2.3), (10.4, 0.2, 1.75), 45),
    "nose_top": (12, (16.2, 3.8, 7.4), (8.2, 0.0, 2.9), 42),
    "nose_low": (12, (16.4, 3.2, 0.9), (11.8, 0.2, 0.75), 50),
    "lamp": (12, (13.6, 1.9, 3.7), (10.0, 0.4, 2.95), 60),
    "tail": (1, (13.6, 1.9, 3.7), (10.0, 0.4, 2.95), 60),
    "window": (12, (13.2, 4.0, 4.6), (8.7, 0.5, 3.5), 60),
    "doors": (12, (4.6, 8.2, 2.4), (4.6, 1.5, 2.3), 45),
    "logo": (12, (-10.9, 7.0, 2.9), (-10.9, 1.5, 2.7), 45),
    "cab": (12, (6.75, 0.05, 3.62), (9.0, 0.12, 2.98), 18),
    "train": (12, (36.0, 14.0, 5.0), (0.0, 2.1, 1.3), 41),
    "tail34": (1, (25.4, -8.4, 2.3), (6.4, -0.3, 1.95), 46),
    "roof_head": (12, (1.0, 5.0, 9.0), (2.6, 0.0, 4.2), 35),
    "panta": (6, (-19.0, 6.6, 8.2), (-11.2, 0.0, 4.2), 50),
    "roof": (10, (-24.0, 7.0, 10.5), (-8.0, 0.0, 3.4), 40),
    "joint": (7, (-12.5, 8.4, 2.6), (-12.5, 1.5, 2.45), 42),
    "shoulder": (7, (-12.5, 6.0, 4.2), (-12.5, 1.5, 3.8), 45),
    "vents": (3, (-9.6, -8.6, 2.6), (-9.6, -1.5, 2.45), 42),
    "vents1": (6, (-9.6, -8.6, 2.6), (-9.6, -1.5, 2.45), 42),
    "bogie": (12, (8.225, 6.4, 0.95), (8.225, 1.4, 0.75), 45),
    "bogie_m": (6, (-8.75, 6.4, 0.95), (-8.75, 1.4, 0.75), 45),
    "saloon": (10, (-5.35, 0.0, 3.72), (1.0, 0.0, 3.25), 18),
    "saloon_up3": (2, (-5.35, 0.0, 3.72), (1.0, 0.0, 3.20), 18),
    "saloon_up": (6, (-5.35, 0.0, 3.72), (1.0, 0.0, 3.20), 18),
    "saloon_low": (6, (-5.35, -0.24, 1.86), (1.0, -0.24, 1.35), 18),
    "saloon_flat": (5, (-11.70, 0.0, 2.55), (-8.0, 0.0, 2.05), 18),
}
VIEWS.update({f"car{n}{s}": (n, (0.0, 34.0 * g * (-1 if n == 1 else 1), 2.4), (0.0, 0.0, 2.35), 45) for n in S.CARS for s, g in (("b", 1), ("a", -1))})
render, camera = _b.render, _b.camera


def setup():
    _b.world()
    _b.track(-190.0, 190.0)
    cams = {}
    cars = {o.name.split("_")[0]: o for o in bpy.data.objects if o.type == "EMPTY" and o.name.startswith("Car") and o.name.count("_") <= 2}
    for k, (no, loc, tgt, lens) in VIEWS.items():
        m = cars[f"Car{no}"].matrix_world
        cams[k] = camera("Cam_" + k, m @ Vector(loc), m @ Vector(tgt), lens)
    sc = bpy.context.scene
    sc.camera = cams["front34"]
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    return cams
