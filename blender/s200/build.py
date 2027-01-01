"""200 系の編成を、開いている Blender ファイルに組み立てる。

  python3 blender/s200/build.py [f3|k43] [号車 …]      書き出さずに確かめる

+X が新潟方で、原点は編成の中心。1 両ごとに空オブジェクト Car<号車>_<形式> があり、その下に部品が付く。
外板・室内・座席・台車・車端は、同じ形のものがメッシュを共有する。
"""
import copy
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import common                       # noqa: E402

import bpy                          # noqa: E402
import numpy as np                  # noqa: E402
from mathutils import Matrix        # noqa: E402

import fittings                     # noqa: E402
import interior                     # noqa: E402
import lamps                        # noqa: E402
import materials                    # noqa: E402
import roofgear                     # noqa: E402
import skin                         # noqa: E402
import spec as S                    # noqa: E402
import textures                     # noqa: E402
import undercarriage                # noqa: E402
from lib import bl, parts           # noqa: E402
from lib.soup import Soup           # noqa: E402

TEX = common.TEX
TURN = Matrix.Rotation(math.pi, 4, "Z")
EYE = Matrix.Identity(4)
KINDS = list(S.KINDS)
DARK = {"glass_side": "glass_dark", "glass_cab": "glass_dark"}


def turned():
    """222 形のほかは、車両の前が東京（-X）を向く"""
    return S.KIND != "k222"


def shells(variant):
    """{号車: Shell}。先頭車どうし・中間車どうしは同じ曲面。汚れの画像の段は車両の種類ごと"""
    out, first = {}, {}
    for no in S.CARS[variant]:
        S.use(no, variant)
        if S.HEAD not in first:
            first[S.HEAD] = skin.Shell()
        out[no] = copy.copy(first[S.HEAD])
        out[no].row = KINDS.index(S.KIND)
    return out


def centres(variant):
    """{号車: 車体の中心の x}"""
    out, n = {}, len(S.CARS[variant])
    x = -(2 * S.HEAD_LEN + (n - 2) * S.CAR_LEN) / 2
    for no in S.CARS[variant]:
        S.use(no, variant)
        out[no] = x + S.LENGTH / 2
        x += S.LENGTH
    return out


def car_soups(no, variant, shell, k=1.0):
    """1 両の外装 {skin, glass, fit}（車両自身の座標）と、左右の Builder"""
    S.use(no, variant)
    bs = [skin.Builder(side, k, shell).build() for side in "LR"]
    body, glass = Soup(), Soup()
    for b in bs:
        for o, s in ((body, b.skin), (glass, b.glass)):
            o.merge(s if b.side == "L" else s.mirrored())
    return dict(skin=body, glass=glass, fit=fittings.build(*bs).merge(roofgear.top(shell))), bs


class Train:
    """組み立て中の編成。cars は {号車: 空オブジェクト}"""

    def __init__(self, variant, coll, name):
        self.coll, self.variant = coll, variant
        self.root = self.empty(name, None)
        self.meshes, self.cars = {}, {}
        for no, x in centres(variant).items():
            S.use(no, variant)
            self.cars[no] = self.empty(f"Car{no}_{S.CAR['form'].replace('-', '_')}", self.root, Matrix.Translation((x, 0, 0)) @ (TURN if turned() else EYE))

    def empty(self, name, parent, matrix=EYE):
        e = bpy.data.objects.new(name, None)
        self.coll.objects.link(e)
        e.parent = parent
        e.matrix_local = matrix
        return e

    def mesh(self, key, make, M):
        """メッシュを作って覚えておく。make は Soup か オブジェクトを返す"""
        if key not in self.meshes:
            o = make()
            if isinstance(o, Soup):
                o = o.to_object(key, self.coll, M)
            o.data.name = key
            self.meshes[key] = o.data
            bpy.data.objects.remove(o)
        return self.meshes[key]

    def put(self, no, name, mesh, matrix=EYE):
        o = bpy.data.objects.new(f"Car{no}_{name}", mesh)
        self.coll.objects.link(o)
        o.parent = self.cars[no]
        o.matrix_local = matrix

    def lamps(self, no, b, glass, M, lite=False):
        """前照灯と尾灯。形は 2 両で共通で、点け方だけが端ごとに違う。glass から灯のガラスを移す"""
        s = lamps.build(b, glass, lite)
        if "Lights" not in self.meshes:
            lamps.register()
            self.mesh("Lights", lambda: s, M)
        end = lamps.end_of(S.FIRST)
        self.meshes[f"Lights_{end}"] = lamps.mesh_for(self.meshes["Lights"], end, M, materials.PREFIX)
        self.put(no, "Lights", self.meshes[f"Lights_{end}"])
        for name, p, r in lamps.sockets():
            self.empty(f"Car{no}_{name}", self.cars[no], Matrix.Translation(p) @ Matrix.Diagonal((r, r, r, 1)))


def start(variant, name, reuse):
    """空の場面に、曲面・材質・車両の親を用意する"""
    bl.reset_scene()
    sh = shells(variant)
    M = materials.build(variant, textures.build(variant, sh, TEX, reuse))
    coll = bl.collection("S200")
    return Train(variant, coll, f"{name}_{len(S.CARS[variant])}cars"), M, sh, coll


def car_ends():
    """選ばれている車両の端 [(名前, 置き方, パンタグラフの床があるか)]。端の部品は連結面が原点で、車両は +X 側"""
    front, rear = Matrix.Translation((S.X_TIP, 0, 0)) @ TURN, Matrix.Translation((S.X_TIP - S.LENGTH, 0, 0))
    if S.HEAD:
        return [("B", rear, bool(S.PAN_D))]
    return [("A", front, bool(S.PAN_D)), ("B", rear, False)]


def gear(t, sh, M, coll, thin=None):
    """車端の部品のメッシュ {床があるか: メッシュ} と、パンタグラフの床・パンタグラフ"""
    out = {}
    for deck in (False, True):
        def make(deck=deck):
            s = fittings.end_gear(sh, deck)
            if thin:
                o = thin(s.pick(lambda m: m != "bolt").to_object("g", coll, M), .40)
            else:
                o = s.to_object("g", coll, M)
            return bl.join([o] + ([] if thin else fittings.coupler(coll, M)), "g")
        out[deck] = t.mesh("EndGear" + "_Deck" * deck, make, M)
    for key, fn in (("PantoDeck", lambda: roofgear.deck(sh)), ("Pantograph", roofgear.pantograph)):
        t.mesh(key, (lambda fn=fn: thin(fn().to_object("g", coll, M), .30)) if thin else fn, M)
    return out


def build(variant="f3", reuse=False, only=None, inside=True):
    """(編成, 材質, 曲面 {号車: Shell})。only = 作る号車（確認用。省くと全部）"""
    t, M, sh, coll = start(variant, f"S200_{variant.upper()}", reuse)
    S.use(2, variant)
    ends = gear(t, sh[2], M, coll)
    bogie = undercarriage.templates(coll, M)
    for no in [n for n in S.CARS[variant] if not only or n in only]:
        S.use(no, variant)
        key = S.KINDS[S.KIND]
        if f"Body_{key}" not in t.meshes:
            q, bs = car_soups(no, variant, sh[no])
            if S.HEAD:
                t.lamps(no, bs[0], q["glass"], M)
            t.mesh(f"Body_{key}", lambda: q["skin"].merge(q["fit"]), M)
            t.mesh(f"Glass_{key}", lambda: q["glass"], M)
            if inside:
                t.mesh(f"Interior_{key}", lambda: interior.build(*bs), M)
            glass_mark = S.STYLE.get("glass")
        t.put(no, "Body", t.meshes[f"Body_{key}"])
        t.put(no, "Glass", t.meshes[f"Glass_{key}"])
        S.STYLE["glass"] = glass_mark
        t.put(no, "Decals", t.mesh(f"Decals_{no}", lambda: fittings.decals(sh[no]), M))
        for name, m, deck in car_ends():
            t.put(no, "EndGear" + name, ends[deck], m)
            if deck:
                t.put(no, "PantoDeck", t.meshes["PantoDeck"], m)
                t.put(no, "Pantograph", t.meshes["Pantograph"], m)
        if inside:
            t.put(no, "Interior", t.meshes[f"Interior_{key}"])
            for i, (name, d) in enumerate(interior.seat_rows()):
                side = "P" if interior.sea() > 0 else "S"            # 3 人掛けの側（車両自身の座標の左・右）
                t.put(no, f"Seats_{i + 1:02d}", t.mesh(f"{name}_{side}", lambda: interior.seat_row(sh[no], name), M), Matrix.Translation((S.X_TIP - d, 0, S.Z_FLOOR)))
        for o in undercarriage.place(bogie, coll, f"Car{no}"):
            if o.parent is None:
                m = o.matrix_world.copy()
                o.parent = t.cars[no]
                o.matrix_local = m
    bpy.context.view_layer.update()
    return t, M, sh


def build_light(variant="f3", reuse=False):
    """外装だけの軽量版 (LOD1)。車体は粗い格子で作り直し、部品は三角形を減らして共有する。窓は黒いガラス"""
    t, M, sh, coll = start(variant, f"S200_{variant.upper()}_LOD1", reuse)

    def thin(o, ratio, keep=True):
        m = o.modifiers.new("dec", "DECIMATE")
        m.ratio, m.use_collapse_triangulate = ratio, True
        if keep:
            m.delimit = {"MATERIAL"}
        bl.apply_modifiers(o)
        return o
    fittings.bolts = lambda *a, **k: None                     # 軽量版は、ねじを省く
    S.use(2, variant)
    ends = gear(t, sh[2], M, coll, thin)
    bogie = undercarriage.templates(coll, M)

    def one_bogie():
        fm, wm = bogie[False]
        obs = [bpy.data.objects.new("b", fm.copy())]
        for x in (S.WHEELBASE / 2, -S.WHEELBASE / 2):
            obs.append(bpy.data.objects.new("w", wm.copy()))
            obs[-1].matrix_world = parts.at((x, 0, S.WHEEL_R), 0)
        for o in obs:
            coll.objects.link(o)
        o = thin(bl.join(obs, "b"), .11, False)
        bl.shade(o, 32)
        return o
    SLATS = ("slat", "ac_slat", "cream", "green14", "white", "blue", "line", "roof", "gap", "line_dark", "seam")       # 薄い板と車体色の部品は、間引くと崩れる
    for no in S.CARS[variant]:
        S.use(no, variant)
        key = S.KINDS[S.KIND]
        if f"Body_{key}" not in t.meshes:
            q, bs = car_soups(no, variant, sh[no], 2.0)
            q["glass"].M = [np.array([DARK.get(m, m) for m in a], object) for a in q["glass"].M]
            if S.HEAD:
                t.lamps(no, bs[0], q["glass"], M, True)
            small = q["fit"].pick(lambda m: m not in ("bolt", "screw"))
            t.mesh(f"Body_{key}", lambda: q["skin"].merge(q["glass"]), M)

            def light_fit():
                o = thin(small.pick(lambda m: m not in SLATS).to_object("f", coll, M), .25)
                return bl.join([o, small.pick(lambda m: m in SLATS).to_object("s", coll, M)], "f")
            t.mesh(f"Fittings_{key}", light_fit, M)
            glass_mark = S.STYLE.get("glass")
        t.put(no, "Body", t.meshes[f"Body_{key}"])
        t.put(no, "Fittings", t.meshes[f"Fittings_{key}"])
        S.STYLE["glass"] = glass_mark
        t.put(no, "Decals", t.mesh(f"Decals_{no}", lambda: fittings.decals(sh[no]), M))
        for name, m, deck in car_ends():
            t.put(no, "EndGear" + name, ends[deck], m)
            if deck:
                t.put(no, "PantoDeck", t.meshes["PantoDeck"], m)
                t.put(no, "Pantograph", t.meshes["Pantograph"], m)
        for i, d in enumerate(S.BOGIE_D):
            t.put(no, f"Bogie{i + 1}", t.mesh("Bogie_" + undercarriage.KIND, one_bogie, M), parts.at((S.X_TIP - d, 0, 0), 180 * i))
    bpy.context.view_layer.update()
    return t, M, sh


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


if __name__ == "__main__":
    import time
    t0 = time.time()
    v = next((a for a in sys.argv[1:] if a in S.VARIANTS), "f3")
    fn = build_light if "lod1" in sys.argv else build
    t_, _m, _s = fn(v) if fn is build_light else fn(v, only=[int(a) for a in sys.argv[1:] if a.isdigit()] or None)
    objs_ = list(t_.root.children_recursive)
    print("[s200]", v, len(objs_), "objects, triangles / draws", stats(objs_), f"{time.time() - t0:.0f} s")
    for k_, me_ in sorted(t_.meshes.items(), key=lambda q: -len(q[1].polygons)):
        print("   ", k_, len(me_.polygons), len(me_.materials), "x", me_.users)
