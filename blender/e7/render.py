"""E7 のレンダー（Cycles）。

  python3 blender/e7/render.py [視点 ...] [--draft] [--reuse]

--reuse は、書き出しで作った画像 (models/e7/textures/) を描き直さずに使う。

視点は scene.views にある。出力先は models/e7/renders/（環境変数 E7_RENDER_OUT で変えられる）。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
ROOT = os.path.dirname(os.path.dirname(HERE))

import build as B   # noqa: E402
import scene        # noqa: E402
import spec as S    # noqa: E402

EXPOSURE = {"saloon": 0.2, "seats": 0.2, "saloon_green": 0.4, "saloon_gran": 0.8, "cab": 1.0, "driver": 0.2, "bogie": -0.2, "plow": 0.2, "side_middle": 0.3, "side_green": 0.3, "side_right": 0.3,
            "nose_e714": 0.1, "rear34": 0.1, "train_rear": 0.0}      # 段数。ほかは -0.4。山側は日かげなので明るくする
SIZE = {**{k: (1600, 460) for k in ("side", "side_right", "side_middle", "side_green", "side_gran")}, "front": (900, 900), "whole": (1800, 760), "train": (1600, 800), "train_rear": (1600, 800)}


def main(argv):
    draft = "--draft" in argv
    out = os.environ.get("E7_RENDER_OUT", os.path.join(ROOT, "models", "e7", "renders"))
    v = next((a for a in argv if a in S.VARIANTS), B.DEFAULT)
    views = [a for a in argv if a in scene.views(v)] or list(scene.views(v))
    os.makedirs(out, exist_ok=True)
    B.build(v, reuse="--reuse" in argv)
    scene.setup(v)
    for name in views:
        w, h = SIZE.get(name, (1280, 720))
        k = .5 if draft else 1.0
        path = os.path.join(out, f"e7_{v}_{name}.png")
        scene.render(name, path, 14 if draft else 28, int(w * k), int(h * k), EXPOSURE.get(name, -.4))
        print("[e7] rendered", path, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
