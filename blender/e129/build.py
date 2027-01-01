"""E129 系（A 編成 2 両、B 編成 4 両）を、開いている Blender ファイルに組み立てる。

  python3 blender/e129/build.py [a|b] [lod1]      書き出さずに確かめる

編成の中心が原点、+X がクモハE129 の側。1 両ごとに空オブジェクト Car<号車>_<形式> があり、その下に部品が付く。
モハE128 とクモハE128 は後ろ向き。台車・座席・つり手は、同じ形のものがメッシュを共有する。
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
ROOT = os.path.dirname(os.path.dirname(HERE))

import bpy                          # noqa: E402
import numpy as np                  # noqa: E402
from mathutils import Matrix        # noqa: E402

import body                         # noqa: E402
import bogies                       # noqa: E402
import details                      # noqa: E402
import front                        # noqa: E402
import interior                     # noqa: E402
import materials                    # noqa: E402
import roofgear                     # noqa: E402
import spec as S                    # noqa: E402
import textures                     # noqa: E402
import under                        # noqa: E402
from lib import bl                  # noqa: E402
from lib.soup import Soup           # noqa: E402

TEX = os.path.join(ROOT, "models", "e129", "textures")
TURN = Matrix.Rotation(math.pi, 4, "Z")
SHIFT = lambda x, y=0.0, z=0.0: Matrix.Translation((x, y, z))
DARK = {"glass_side": "glass_dark", "glass_cab": "glass_dark"}


class Train:
    """組み立て中の編成"""

    def __init__(self, variant, name, reuse=False):
        bl.reset_scene()
        self.variant = variant
        self.M = materials.build(textures.build(variant, TEX, reuse=reuse))
        self.coll = bl.collection("E129")
        self.root = bpy.data.objects.new(name, None)
        self.coll.objects.link(self.root)
        self.cars, self.meshes = {}, {}
        cars = S.VARIANTS[variant]["cars"]
        for i, (car, no) in enumerate(cars):
            e = bpy.data.objects.new(f"Car{i + 1}_{S.ROMAN[car]}{no.replace('-', '_')}", None)
            self.coll.objects.link(e)
            e.parent = self.root
            e.matrix_local = SHIFT(S.LENGTH * ((len(cars) - 1) / 2 - i)) @ (TURN if car in S.TURNED else Matrix.Identity(4))
            self.cars[car] = e

    def mesh(self, key, soup):
        """メッシュを作って覚えておく。soup は Soup か、それを返す関数"""
        if key not in self.meshes:
            s = soup() if callable(soup) else soup
            o = materials.box_uv(s).to_object(key, self.coll, self.M)
            o.data.name = key
            o.data.validate()                              # 左右の境目で重なった、同じ三角形を除く
            self.meshes[key] = o.data
            bpy.data.objects.remove(o)
        return self.meshes[key]

    def put(self, car, name, mesh, matrix=None):
        o = bpy.data.objects.new(f"{car}_{name}", mesh)
        self.coll.objects.link(o)
        o.parent = self.cars[car]
        o.matrix_local = matrix or Matrix.Identity(4)
        return o


def shell_soups(car, lite):
    """1 両の外装 {Body, Glass, Fittings, Front, Roof, Under} と、左右の Skin"""
    L, R = (body.Skin(car, s, lite).build() for s in "LR")
    skin, glass, fit = Soup(), Soup(), Soup()
    for b in (L, R):
        t = Soup()
        details.gutter(t, b, lite)
        if not lite:
            details.side_fittings(t, b)
        for o, s in ((skin, b.skin), (glass, b.glass), (fit, t)):
            o.merge(s if b is L else s.mirrored())
    out = dict(Body=skin, Glass=glass, Fittings=fit)
    if car in S.HEADS:
        a, g = front.build(car, lite)
        out["Front"] = a
        glass.merge(g)
    for sg in (-1,) + (() if car in S.HEADS else (1,)):
        details.gable(fit, sg, car, lite)
        details.rear_coupler(fit, sg, lite)
    u = Soup()
    details.underframe(u, car, lite)
    out["Under"] = u.merge(under.build(car, lite))
    out["Roof"] = roofgear.build(car, lite)
    return out, (L, R)


def build(variant="b", reuse=False, inside=True):
    """詳細版 (LOD0)。編成 (Train) を返す"""
    t = Train(variant, "E129_" + S.VARIANTS[variant]["unit"], reuse)
    bogie = bogies.templates(t.coll, t.M)
    for car in t.cars:
        q, sk = shell_soups(car, False)
        for name, s in q.items():
            t.put(car, name, t.mesh(f"{name}_{car}", s))
        t.put(car, "Decals", t.mesh("Decals_" + car, details.decals(*sk, car, textures.rect_uv)))
        if inside:
            interior.furnish(t, car, sk)
        if car in S.PANTO:
            t.put(car, "Pantograph", t.mesh("Pantograph", roofgear.pantograph), SHIFT(10 - roofgear.PANTA_D))
        bogies.place(t, car, bogie)
    bpy.context.view_layer.update()
    return t


def build_light(variant="b", reuse=False):
    """外装だけの軽量版 (LOD1)。車体は粗い格子で作り直し、部品は省くか三角形を減らす。窓は黒いガラス"""
    t = Train(variant, "E129_" + S.VARIANTS[variant]["unit"] + "_LOD1", reuse)

    def thin(soup, key, ratio):
        o = materials.box_uv(soup).to_object(key, t.coll, t.M)
        m = o.modifiers.new("dec", "DECIMATE")
        m.ratio, m.use_collapse_triangulate, m.delimit = ratio, True, {"MATERIAL"}
        bl.apply_modifiers(o)
        o.data.name = key
        t.meshes[key] = o.data
        bpy.data.objects.remove(o)
        return t.meshes[key]
    bogie = bogies.templates(t.coll, t.M, True)
    for car in t.cars:
        q, sk = shell_soups(car, True)
        skin = q.pop("Body").merge(q.pop("Glass")).merge(q.pop("Front", Soup())).merge(q.pop("Fittings"))
        skin.M = [np.array([DARK.get(m, m) for m in a], object) for a in skin.M]
        t.put(car, "Body", t.mesh("Body_" + car, skin))
        for name, r in (("Roof", .85), ("Under", .9)):
            t.put(car, name, thin(q[name], f"{name}_{car}", r))
        t.put(car, "Decals", t.mesh("Decals_" + car, details.decals(*sk, car, textures.rect_uv)))
        if car in S.PANTO:
            t.put(car, "Pantograph", t.mesh("Pantograph", lambda: roofgear.pantograph(lite=True)), SHIFT(10 - roofgear.PANTA_D))
        bogies.place(t, car, bogie)
    bpy.context.view_layer.update()
    return t


def stats(objs):
    """(三角形の合計, 描画の回数)。共有メッシュは置いた数だけ数える"""
    tri, draw, seen = 0, 0, {}
    for o in objs:
        if o.type == "MESH":
            me = o.data
            if me.name not in seen:
                me.calc_loop_triangles()
                seen[me.name] = (len(me.loop_triangles), len({p.material_index for p in me.polygons}))
            tri += seen[me.name][0]
            draw += seen[me.name][1]
    return tri, draw


def bounds(objs):
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for o in objs:
        if o.type == "MESH":
            q = np.empty(len(o.data.vertices) * 3)
            o.data.vertices.foreach_get("co", q)
            m = np.array(o.matrix_world)
            q = q.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
            lo, hi = np.minimum(lo, q.min(0)), np.maximum(hi, q.max(0))
    return lo, hi


if __name__ == "__main__":
    import time
    t0 = time.time()
    v = next((a for a in sys.argv[1:] if a in S.VARIANTS), "b")
    tr = (build_light if "lod1" in sys.argv else build)(v, True)
    objs_ = list(tr.root.children_recursive)
    lo_, hi_ = bounds(objs_)
    print("[e129]", v, len(objs_), "objects, triangles / draws", stats(objs_), "bounds", np.round(lo_, 3), np.round(hi_, 3), f"{time.time() - t0:.0f} s")
    for k_, me_ in sorted(tr.meshes.items(), key=lambda q: -len(q[1].polygons)):
        print("   ", k_, len(me_.polygons), len(me_.materials), "x", me_.users)
