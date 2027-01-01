"""E1 系のスクリプトの下ごしらえ: 共通の部品 (blender/e4/, blender/lib/) を E1 系の寸法で使えるようにする。

import の順は blender/e1 → blender/e4 → blender。e4 のモジュールの中の `import spec` や `import hull` には、
この場所の E1 系の寸法が入る。両方にある名前のモジュールは、e4("名前") で e4 の側を読む。
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
E4 = os.path.join(os.path.dirname(HERE), "e4")
ROOT = os.path.dirname(os.path.dirname(HERE))
_path = [HERE, E4, os.path.dirname(HERE)]
sys.path[:] = _path + [p for p in sys.path if os.path.abspath(p or ".") not in _path]

TEX = os.path.join(ROOT, "models", "e1", "textures")
OUT = os.path.join(ROOT, "models", "e1")

import surf                         # noqa: E402

surf.ROWS, surf.TEX_L = 12, 26.4    # 汚れの画像: 12 両ぶんの行、横 = いちばん長い車両


def e4(name):
    """blender/e4/<name>.py を、名前 e4_<name> で読む"""
    key = "e4_" + name
    if key not in sys.modules:
        s = importlib.util.spec_from_file_location(key, os.path.join(E4, name + ".py"))
        m = importlib.util.module_from_spec(s)
        sys.modules[key] = m
        s.loader.exec_module(m)
    return sys.modules[key]
