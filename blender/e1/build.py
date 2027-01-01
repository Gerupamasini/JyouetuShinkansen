"""E1 系「Max」12 両編成を、開いている Blender ファイルに組み立てる。

  python3 blender/e1/build.py [toki|green]      書き出さずに確かめる

+X が新潟方で、原点は編成の中心。1 両ごとに空オブジェクト Car<号車>_<形式> があり、その下に部品が付く。
妻面・台車・座席・室内・先頭部は、同じ形のものがメッシュを共有する。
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
import lamps                        # noqa: E402
import materials                    # noqa: E402
import roofgear                     # noqa: E402
import rooms                        # noqa: E402
import seats                        # noqa: E402
import skin                         # noqa: E402
import spec as S                    # noqa: E402
import textures                     # noqa: E402
import undercarriage                # noqa: E402
from lib import bl, parts           # noqa: E402
from mesh import Soup               # noqa: E402
from surf import Shell              # noqa: E402

TEX = common.TEX
ORDER = tuple(range(12, 0, -1))                             # 新潟方（+X）から
MAKE = (12, 1, 11, 2, 3, 4, 5, 6, 7, 8, 9, 10)              # 作る順（共有するメッシュは、先に出てきた車両で作る）
TURN = Matrix.Rotation(math.pi, 4, "Z")
EYE = Matrix.Identity(4)


def shells():
    """{号車: Shell}。先頭車 2 両と中間車 10 両は、それぞれ同じ曲面を使う"""
    out, first = {}, {}
    for no in S.CARS:
        S.use(no)
        src = first.setdefault(S.HEAD, None) or first.update({S.HEAD: Shell()}) or first[S.HEAD]
        out[no] = copy.copy(src)
        out[no].row = no - 1
    return out


def centres():
    """{号車: 車体の中心の x}"""
    x, out = sum(26.05 if c.get("head") else 25.00 for c in S.CARS.values()) / 2, {}
    for no in ORDER:
        S.use(no)
        out[no] = x - S.LENGTH / 2
        x -= S.LENGTH
    return out


def car_soups(no, shell, k=1.0):
    """1 両の外装 {skin, glass, fit}（車両自身の座標）と、左右の Builder"""
    S.use(no)
    bs = [skin.Builder(side, k, shell).build() for side in "LR"]
    body, glass = Soup(), Soup()
    for b in bs:
        for o, s in ((body, b.skin), (glass, b.glass)):
            o.merge(s if b.side == "L" else s.mirrored())
    return dict(skin=body, glass=glass, fit=fittings.build(*bs).merge(roofgear.heads(shell))), bs


class Train:
    """組み立て中の編成。cars は {号車: 空オブジェクト}"""

    def __init__(self, variant, coll, name):
        self.coll, self.variant = coll, variant
        self.root = self.empty(name, None)
        self.meshes = {}
        self.cars = {no: self.empty(f"Car{no}_{S.KEY[no]}", self.root, Matrix.Translation((x, 0, 0)) @ (TURN if no == 1 else EYE)) for no, x in centres().items()}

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

    def marks(self, no, sh, glass, M):
        """標記と、行先・号車の表示"""
        self.put(no, "Decals", self.mesh(f"Decals_{S.KEY[no]}", lambda: fittings.decals(sh, self.variant), M))
        self.put(no, "Led", self.mesh(f"Led_{no}", lambda: glass.pick(lambda m: m == "led"), M))

    def lamps(self, no, soups, M, lite=False):
        """前照灯と尾灯。形は 2 両で共通で、点け方だけが端ごとに違う。soups（外板とガラス）から灯の部分を移す"""
        s = lamps.build(soups, lite)
        if "Lights" not in self.meshes:
            lamps.register(1)
            self.mesh("Lights", lambda: s, M)
        end = lamps.end_of(no)
        self.meshes[f"Lights_{end}"] = lamps.mesh_for(self.meshes["Lights"], end, 1, M)
        self.put(no, "Lights", self.meshes[f"Lights_{end}"])
        for name, p, r in lamps.sockets():
            self.empty(f"Car{no}_{name}", self.cars[no], Matrix.Translation(p) @ Matrix.Diagonal((r, r, r, 1)))


def end_cut(e):
    """車端の屋根のくぼみの種類（妻板の上の切り方）"""
    return "Pantograph" if e.get("pit") else "Cable" if e.get("cable") or e.get("well") else ""


def end_matrix(f, sg):
    """車端に付ける部品（-X を向く）の置き方。f, sg は spec.ENDS の値"""
    return Matrix.Translation((S.X_TIP - f(S.B_END), 0, 0)) @ (TURN if sg < 0 else EYE)


def finish(t, M):
    """3 号車から 11 号車までの東京方に、車間の特高圧ケーブルを渡す"""
    for no in range(3, 12):
        S.use(no)
        t.put(no, "Jumper", t.mesh("Jumper", roofgear.jumper, M), Matrix.Translation((-S.LENGTH / 2, 0, 0)))
    bpy.context.view_layer.update()


def start(variant, name, reuse):
    """空の場面に、曲面・材質・車両の親を用意する"""
    bl.reset_scene()
    S.livery(variant)
    sh = shells()
    M = materials.build(variant, textures.build(variant, sh, TEX, reuse))
    coll = bl.collection("E1")
    return Train(variant, coll, name), M, sh, coll


def build(variant="toki", reuse=False, only=None):
    """(編成, 材質, 曲面 {号車: Shell})。only = 作る号車（確認用。省くと全部）"""
    t, M, sh, coll = start(variant, "E1_Max_12cars", reuse)
    gear = {}
    S.use(12)
    for hollow in ("", "Pantograph", "Cable"):
        def make(hollow=hollow):
            o = fittings.end_gear(sh[12], hollow).to_object("g", coll, M)
            return bl.join([o] + fittings.coupler(coll, M, -(S.LENGTH - S.D_END)), "EndGear")
        gear[hollow] = t.mesh("EndGear" + ("_" + hollow if hollow else ""), make, M)
    bogie = undercarriage.templates(coll, M)
    later = []
    for no in [n for n in MAKE if not only or n in only]:
        q, bs = car_soups(no, sh[no])
        q["skin"].merge(q.pop("fit"))
        t.marks(no, sh[no], q["glass"], M)
        q["glass"] = q["glass"].pick(lambda m: m != "led")
        if S.HEAD:
            t.lamps(no, (q["skin"], q["glass"]), M)
        for key, name in (("skin", "Body"), ("glass", "Glass")):
            rest = q[key]
            if S.HEAD:                                      # 先頭部は 2 両で共通
                front, rest = rest.cut_x(S.X_TIP - S.CUT)
                t.put(no, "Nose" + name, t.mesh("Nose" + name, lambda: front, M))
            t.put(no, name, t.mesh(f"{name}_{S.KEY[no]}", lambda: rest, M))
        for f, e, sg in S.ENDS:
            m = end_matrix(f, sg)
            end = "N" if e["type"] == "N" else "T"
            t.put(no, "EndGear" + end, gear[end_cut(e)], m)
            kind = "flat3" if e.get("flat") else "window" if e.get("window") else "eq"
            key = "EndRoom_" + (kind if kind != "window" else f"window{no}")
            if key not in t.meshes and sg > 0:
                t.mesh(key, lambda: rooms.end_room(bs, kind), M)
            later.append((no, "EndRoom" + end, key, m))
            if e.get("panta"):
                t.put(no, "Pantograph", t.mesh("Pantograph", roofgear.pantograph, M), Matrix.Translation((S.X_TIP - f(S.E_PANTA), 0, 0)))
        key = "Interior_" + ("Head" if S.HEAD else "Green" if S.GREEN else "Middle")
        t.put(no, "Interior", t.mesh(key, lambda: (rooms.head if S.HEAD else rooms.middle)(bs[0]), M))
        # 座席。どの車両でも新潟方を向く
        for i, (kind, nl, nr, d, z) in enumerate(rooms.seat_rows()):
            m = t.mesh(f"Seats_{kind}_{nl}{nr}_{int(z * 100)}", lambda: seats.row(kind, nl, nr, rooms.seat_yw(sh[no], z, kind))[0], M)
            fl = {S.Z_FLOOR_UP: "Up", S.Z_FLOOR_LOW: "Low"}.get(z, "Flat")
            t.put(no, f"Seats{fl}_{i + 1:02d}", m, Matrix.Translation((S.X_TIP - d, 0, z)) @ (TURN if no == 1 else EYE))
        for o in undercarriage.place(bogie, coll, f"Car{no}"):
            if o.parent is None:
                m = o.matrix_world.copy()
                o.parent = t.cars[no]
                o.matrix_local = m
    for no, name, key, m in later:
        if key in t.meshes:
            t.put(no, name, t.meshes[key], m)
    finish(t, M)
    return t, M, sh


DARK = {"glass_side": "glass_dark", "glass_cab": "glass_dark"}
SLATS = ("white", "slat", "slat_dark")


def build_light(variant="toki", reuse=False):
    """外装だけの軽量版 (LOD1)。車体は粗い格子で作り直し、部品は三角形を減らして共有する。窓は黒いガラス"""
    t, M, sh, coll = start(variant, "E1_Max_12cars_LOD1", reuse)

    def thin(o, ratio, keep=True):
        m = o.modifiers.new("dec", "DECIMATE")
        m.ratio, m.use_collapse_triangulate = ratio, True
        if keep:
            m.delimit = {"MATERIAL"}
        bl.apply_modifiers(o)
        return o
    S.use(12)
    gear = {}

    def light_gear(hollow):
        """外幌の板は間引くと形が崩れるのでそのまま、ボルトは省き、ほかだけ間引く"""
        s = fittings.end_gear(sh[12], hollow)
        o = thin(s.pick(lambda m: m != "bolt" and not m.startswith("strip")).to_object("g", coll, M), .30)
        return bl.join([o, s.pick(lambda m: m.startswith("strip")).to_object("s", coll, M)], "g")
    for hollow in ("", "Pantograph", "Cable"):
        gear[hollow] = t.mesh("EndGear" + ("_" + hollow if hollow else ""), lambda: light_gear(hollow), M)
    bogie = undercarriage.templates(coll, M)
    for no in MAKE:
        q, bs = car_soups(no, sh[no], 2.0)
        q["glass"].M = [np.array([DARK.get(m, m) for m in a], object) for a in q["glass"].M]
        small = q["fit"].pick(lambda m: m not in ("bolt", "mark_line"))

        def light_fit():
            """格子の羽根は間引くとつぶれて、奥の暗い箱が見えてしまう。薄い板のまま残す"""
            o = thin(small.pick(lambda m: m not in SLATS).to_object("f", coll, M), .22)
            return bl.join([o, small.pick(lambda m: m in SLATS).to_object("s", coll, M)], "f")
        t.put(no, "Fittings", t.mesh(f"Fittings_{S.KEY[no]}", light_fit, M))
        t.marks(no, sh[no], q["glass"], M)
        rest = q["skin"].merge(q["glass"].pick(lambda m: m != "led"))
        if S.HEAD:
            t.lamps(no, (rest,), M, True)
            front, rest = rest.cut_x(S.X_TIP - S.CUT)
            t.put(no, "NoseBody", t.mesh("NoseBody", lambda: front, M))
        t.put(no, "Body", t.mesh(f"Body_{S.KEY[no]}", lambda: rest, M))
        for f, e, sg in S.ENDS:
            t.put(no, "EndGear" + e["type"], gear[end_cut(e)], end_matrix(f, sg))
            if e.get("panta"):
                t.put(no, "Pantograph", t.mesh("Pantograph", lambda: thin(roofgear.pantograph().to_object("p", coll, M), .35), M), Matrix.Translation((S.X_TIP - f(S.E_PANTA), 0, 0)))
        kind = undercarriage.KIND[S.CAR["power"]]

        def one_bogie():
            fm, wm = bogie[S.CAR["power"], False]
            obs = [bpy.data.objects.new("b", fm.copy())]
            for x in (S.WHEELBASE / 2, -S.WHEELBASE / 2):
                obs.append(bpy.data.objects.new("w", wm.copy()))
                obs[-1].matrix_world = parts.at((x, 0, S.WHEEL_R), 0)
            for o in obs:
                coll.objects.link(o)
            o = thin(bl.join(obs, "b"), .15, False)
            bl.shade(o, 32)
            return o
        for i, d in enumerate(S.BOGIE_D):
            t.put(no, f"Bogie{i + 1}", t.mesh("Bogie_" + kind, one_bogie, M), parts.at((S.X_TIP - d, 0, 0), 180 * i))
    finish(t, M)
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


def bounds(objs):
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for o in objs:
        if o.type == "MESH":
            P = np.empty(len(o.data.vertices) * 3)
            o.data.vertices.foreach_get("co", P)
            m = np.array(o.matrix_world)
            P = P.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
            lo, hi = np.minimum(lo, P.min(0)), np.maximum(hi, P.max(0))
    return lo, hi


if __name__ == "__main__":
    import time
    t0 = time.time()
    v = next((a for a in sys.argv[1:] if a in S.VARIANTS), "toki")
    t_, _m, _s = build(v, only=[int(a) for a in sys.argv[1:] if a.isdigit()] or None)
    objs_ = list(t_.root.children_recursive)
    lo_, hi_ = bounds(objs_)
    print("[e1]", v, len(objs_), "objects, triangles / draws", stats(objs_), "bounds", np.round(lo_, 3), np.round(hi_, 3), f"{time.time() - t0:.0f} s")
    for k_, me_ in sorted(t_.meshes.items(), key=lambda q: -len(q[1].polygons)):
        print("   ", k_, len(me_.polygons), len(me_.materials), "x", me_.users)
