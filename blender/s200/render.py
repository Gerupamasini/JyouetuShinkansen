"""200 系のレンダー（Cycles）。

  python3 blender/s200/render.py [f3|k43] [視点 ...] [--draft] [--lamp 点け方] [--threads 数]

視点は scene.VIEWS にある。省くと GALLERY の視点を描く。点け方は lamps.STATES の名前（省くと Forward = 新潟方へ走る）。
出力先は models/s200/renders/（環境変数 S200_RENDER_OUT で変えられる。git には入れない）。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import common       # noqa: E402
import bpy          # noqa: E402

import build as B   # noqa: E402
import lamps        # noqa: E402
import materials    # noqa: E402
import scene        # noqa: E402
import spec as S    # noqa: E402

EXPOSURE = {"saloon": .6, "saloon_back": .6, "green": .6, "cab": 1.4, "bogie": .6, "bogie_head": .6, "tail34": .4, "nose_low": .3}      # 段数。ほかは -0.4
SIZE = {"side": (1600, 460), "side11": (1600, 460), "front": (900, 900)}
GALLERY = tuple(scene.VIEWS)


def main(argv):
    draft = "--draft" in argv
    opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
    out = os.environ.get("S200_RENDER_OUT", os.path.join(common.OUT, "renders"))
    v = next((a for a in argv if a in S.VARIANTS), "f3")
    todo = [a for a in argv if a in scene.VIEWS] or GALLERY
    os.makedirs(out, exist_ok=True)
    n = max(S.CARS[v])
    need = None if set(todo) & {"train"} else sorted({q for a in todo for q in (scene.number(scene.VIEWS[a][0], v), *((n - 1,) if a in ("joint", "panta", "front34", "side") else ()))})
    B.build(v, True, need)
    scene.setup(v)
    state = opt("--lamp", "Forward")
    lamps.show(state, {o.data.name[7:8]: o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_Lights")}, materials.PREFIX)
    sc = bpy.context.scene
    sc.render.use_persistent_data = True                          # 視点ごとの準備を使い回す
    if "--threads" in argv:
        sc.render.threads_mode, sc.render.threads = "FIXED", int(opt("--threads", "2"))
    for name in todo:
        w, h = SIZE.get(name, (1280, 720))
        k = .6 if draft else 1.0
        path = os.path.join(out, f"s200_{v}_{name}.png")
        scene.render(name, path, 12 if draft else 32, int(w * k), int(h * k), EXPOSURE.get(name, -.4))
        print("[s200] rendered", path, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
