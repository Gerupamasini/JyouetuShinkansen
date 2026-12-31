"""E129 系のレンダー（Cycles）。

  python3 blender/e129/render.py [編成] [視点 ...] [--draft] [--shell]

編成は a（2 両）/ b（4 両）、視点は scene.VIEWS にある。視点を省くと GALLERY を描く。--shell は室内を省く。
出力先は models/e129/renders/（環境変数 E129_RENDER_OUT で変えられる）。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
ROOT = os.path.dirname(os.path.dirname(HERE))

import bpy          # noqa: E402

import build as B   # noqa: E402
import scene        # noqa: E402
import spec as S    # noqa: E402

INSIDE = ("saloon", "seats", "long", "bulkhead", "wc", "priority")
EXPOSURE = {**{v: 0.9 for v in INSIDE}, "cab": 1.4, "cab_eye": 0.6, "bogie": 0.6, "bogie_m": 0.6, "under": 0.2, "under_r": 0.9, "under_t": 0.9, "under_tr": 0.2, "under_mp": 0.9,
            "side_r": 0.6, "side_m": 0.6, "side_tl": 0.6, "face_low": 0.4, "tail34": 0.2, "tail_face": 0.2}      # 段数。ほかは -0.2
SIZE = {"front": (900, 900), "tail_front": (900, 900), **{v: (1600, 400) for v in ("side", "side_r", "side_mp", "side_m", "side_t", "side_tl")},
        **{v: (1600, 520) for v in ("under", "under_r", "under_t", "under_tr", "under_mp")}}
GALLERY = {"b": ("front34", "front34l", "train", "side", "side_r", "face", "face_low", "front", "top34", "panta", "roof", "roof_mp", "door", "crew", "bogie", "bogie_m", "under", "under_r", "under_t", "joint",
                 "saloon", "seats", "long", "bulkhead", "wc", "priority", "cab", "tail34", "tail_face"),
           "a": ("front34", "train", "side", "tail34", "tail_front")}


def main(argv):
    draft = "--draft" in argv
    out = os.environ.get("E129_RENDER_OUT", os.path.join(ROOT, "models", "e129", "renders"))
    v = next((a for a in argv if a in S.VARIANTS), "b")
    views = [a for a in argv if a in scene.VIEWS] or list(GALLERY[v])
    os.makedirs(out, exist_ok=True)
    B.build(v, True, "--shell" not in argv)
    scene.setup()
    bpy.context.scene.render.use_persistent_data = True          # 視点ごとの準備を使い回す
    for name in views:
        w, h = SIZE.get(name, (1280, 720))
        k = .6 if draft else 1.0
        path = os.path.join(out, f"e129_{v}_{name}.png")
        scene.render(name, path, 8 if draft else 24, int(w * k), int(h * k), EXPOSURE.get(name, -.2))
        print("[e129] rendered", path, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
