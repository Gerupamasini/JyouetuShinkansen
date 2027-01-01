"""表示用の場面: 空、太陽、線路、カメラ（Cycles）。作り方は E2 系 (../e2/scene.py) と同じで、視点だけが違う。"""
import bpy
from mathutils import Vector

import spec as S
from common import e2

_b = e2("scene")
# 名前: (号車, カメラの位置, 注視点, 焦点距離 mm)。N = 新潟方の先頭車 (222 形)。位置はその車両の座標（中心が原点、先頭車は自分の先端が +x）
VIEWS = {
    "front34": ("N", (24.6, 8.2, 2.3), (6.2, 0.3, 1.85), 46),
    "side": ("N", (0.0, 40.0, 2.3), (0.0, 0.0, 2.0), 52),
    "front": ("N", (44.0, 0.0, 2.6), (0.0, 0.0, 2.1), 130),
    "nose": ("N", (19.6, 5.4, 1.9), (11.0, 0.3, 1.75), 45),
    "nose_top": ("N", (16.4, 4.6, 7.0), (9.4, 0.2, 2.7), 42),
    "nose_low": ("N", (16.6, 3.2, 1.0), (11.8, 0.3, 0.85), 50),
    "lamp": ("N", (14.3, 3.0, 1.9), (11.75, 0.8, 1.65), 60),
    "tail": (1, (14.3, 3.0, 1.9), (11.75, 0.8, 1.65), 60),
    "window": ("N", (13.2, 4.4, 4.9), (8.9, 0.5, 3.5), 60),
    "doors": ("N", (5.6, 8.2, 2.4), (5.6, 1.5, 2.2), 45),
    "cab": ("N", (7.95, 0.42, 3.62), (10.2, 0.30, 3.20), 18),
    "train": ("N", (34.0, 13.0, 4.6), (0.0, 2.1, 1.2), 41),
    "tail34": (1, (24.6, -8.2, 2.3), (6.2, -0.3, 1.85), 46),
    "roof_head": ("N", (1.0, 5.0, 9.0), (2.6, 0.0, 3.9), 35),
    "panta": ("N", (-18.0, 6.2, 7.6), (-10.8, 0.0, 4.0), 46),
    "joint": ("N", (-12.5, 8.4, 2.6), (-12.5, 1.5, 2.2), 42),
    "bogie": ("N", (-7.6, 6.0, 0.80), (-8.825, 1.3, 0.62), 50),
    "bogie_head": ("N", (10.2, 6.0, 0.80), (8.675, 1.3, 0.62), 50),
    "side11": ("M", (0.0, 34.0, 2.4), (0.0, 0.0, 2.2), 45),
    "saloon": ("N", (1.95, 0.02, 2.95), (-6.0, 0.0, 2.45), 19),
    "saloon_back": ("N", (-8.6, 0.02, 2.95), (0.0, 0.0, 2.45), 19),
    "green": ("G", (6.2, 0.0, 2.95), (-2.0, 0.0, 2.40), 19),
}
render, camera = _b.render, _b.camera


def number(key, variant):
    """号車: N = 新潟方の先頭車、M = その隣、G = グリーン車"""
    cars = S.CARS[variant]
    return dict(N=max(cars), M=max(cars) - 1, G=next(n for n, c in cars.items() if c["kind"] == "k215")).get(key, key)


def setup(variant):
    _b.world()
    _b.track(-170.0, 170.0)
    cams = {}
    cars = {int(o.name[3:].split("_")[0]): o for o in bpy.data.objects if o.type == "EMPTY" and o.parent and not o.parent.parent and o.name.startswith("Car")}
    for k, (no, loc, tgt, lens) in VIEWS.items():
        m = cars[number(no, variant)].matrix_world
        cams[k] = camera("Cam_" + k, m @ Vector(loc), m @ Vector(tgt), lens)
    sc = bpy.context.scene
    sc.camera = cams["front34"]
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    return cams
