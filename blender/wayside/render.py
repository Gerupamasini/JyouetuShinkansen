"""沿線設備の確認用レンダー（models/wayside/renders/）。  python3 blender/wayside/render.py [種類...]"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import preview     # noqa: E402
import build as B           # noqa: E402
import spec as S            # noqa: E402

OUT = os.path.join(preview.ROOT, "models", "wayside", "renders")
VIEWS = {  # 地面の高さ、カメラ、注視点、レンズ
    "viaduct": (-9.0, (-7, 24, -3.0), (26, 0, -2.8), 26),
    "viaduct_rahmen": (-9.0, (-6, 15, -5.5), (9, 1, -2.4), 28),
    "viaduct_girder": (-9.0, (24, 20, -6.5), (38, 1, -3.0), 28),
    "viaduct_box": (-9.0, (50, 20, -6.5), (64, 1, -3.2), 28),
    "viaduct_wall": (-9.0, (-7, -1.0, 4.6), (12, -.3, .6), 26),
    "catenary": (-.62, (-9, -9, 2.2), (0, 1.2, 4.0), 30),
    "station": (-1.2, (-11.5, -4.6, 2.4), (0, 2.0, 1.1), 28),
    "tunnel": (-1.3, (-24, 6, 4.5), (0, 0, 3.0), 28),
    "misc": (-.6, (-4.6, -3.2, 2.2), (.2, 0, .5), 34),
}

if __name__ == "__main__":
    for k in [a for a in sys.argv[1:] if a in VIEWS] or list(VIEWS):
        B.build(k.split("_")[0])
        gz, loc, tgt, lens = VIEWS[k]
        preview.setup(gz)
        preview.shot(os.path.join(OUT, f"wayside_{k}.png"), loc, tgt, lens, 960, 540, 24)
