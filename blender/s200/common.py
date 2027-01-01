"""200 系のスクリプトの下ごしらえ: 共通の部品 (blender/e2/, blender/lib/) を 200 系の寸法で使えるようにする。

import の順は blender/s200 → blender/e2 → blender。e2 のモジュールの中の `import spec` や `import hull` には、
この場所の 200 系の寸法と曲面が入る。両方にある名前のモジュールは、e2("名前") で e2 の側を読む。
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
E2 = os.path.join(os.path.dirname(HERE), "e2")
ROOT = os.path.dirname(os.path.dirname(HERE))
_path = [HERE, E2, os.path.dirname(HERE)]
sys.path[:] = _path + [p for p in sys.path if os.path.abspath(p or ".") not in _path]

TEX = os.environ.get("S200_TEX", os.path.join(ROOT, "models", "s200", "textures"))
OUT = os.environ.get("S200_OUT", os.path.join(ROOT, "models", "s200"))

import surf                         # noqa: E402

surf.ROWS, surf.TEX_S, surf.SMEAN = 8, 7.4, 6.6      # 汚れの画像: 車体の種類ごとに 1 段。半断面の弧長 6.6 m と上下の余白


def e2(name):
    """blender/e2/<name>.py を、名前 e2_<name> で読む"""
    key = "e2_" + name
    if key not in sys.modules:
        s = importlib.util.spec_from_file_location(key, os.path.join(E2, name + ".py"))
        m = importlib.util.module_from_spec(s)
        sys.modules[key] = m
        s.loader.exec_module(m)
    return sys.modules[key]
