"""沿線設備のキットを組み立てる。

GLB は表示用に組んだ見本で、部品の名前（数字の前まで）がキットの名前になる。
シミュレーターは名前の先頭が一致する最初のメッシュを取り出して使う。
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import bl          # noqa: E402
import spec as S            # noqa: E402
import materials as M       # noqa: E402
import viaduct as V         # noqa: E402
import catenary as K        # noqa: E402
import station as ST        # noqa: E402
import tunnel as T          # noqa: E402
import misc as X            # noqa: E402

PI = 3.141592653589793


def build(variant, lod=0):
    bl.reset_scene()
    m = M.build()
    c, tmp = bl.collection("Wayside"), bl.collection("_src")
    sfx = "_LOD1" if lod else ""
    root = bpy.data.objects.new(f"Wayside_{variant}{sfx}", None)
    c.objects.link(root)
    root["module"], root["pair"] = S.MODULE, S.PAIR
    count = {}

    def put(ob, loc=(0, 0, 0), rot=0.0, scale=(1, 1, 1)):
        base = ob.data.name = ob.name.split(".")[0]
        count[base] = count.get(base, 0) + 1
        o = bpy.data.objects.new(f"{base}_{count[base]:02d}{sfx}", ob.data)
        c.objects.link(o)
        o.location, o.rotation_euler, o.scale, o.parent = loc, (0, 0, rot), scale, root
        return o

    if variant == "viaduct":
        viaduct(root, V.parts(tmp, m, lod), put)
    elif variant == "catenary":
        a, b = K.mast("MastPull", tmp, m, 1, lod), K.mast("MastPush", tmp, m, -1, lod)
        q = S.MAST
        for k in ("contact", "messenger", "stagger", "y", "top"):
            root[k] = q[k]
        root["feeder"] = [q["y"] + .95, q["y"] + .45, q["top"] - .35 + .36]
        put(a, (-3, 0, 0))
        put(b, (3, 0, 0))
        gc, gb, gd = K.gantry_column("GantryColumn", tmp, m, lod), K.gantry_beam("GantryBeam", tmp, m, lod), K.gantry_drop("GantryDrop", tmp, m, lod)
        for y in (-6, 6):
            put(gc, (12, y, 0))
        for i in range(12):
            put(gb, (12, i - 5.5, 0))
        for y in (-2.15, 2.15):
            put(gd, (12, y, 0))
    elif variant == "station":
        b, e, cn = ST.body("Platform", tmp, m, lod), ST.end("PlatformEnd", tmp, m, lod), ST.canopy("Canopy", tmp, m, lod)
        bn, nb, nf = ST.bench("Bench", tmp, m, lod), ST.board("NameBoard", tmp, m, lod), ST.board_face("NameFace", tmp, m, lod)
        root["width"], root["canopy"] = S.PLATFORM["w"], S.CANOPY["L"]
        for i in range(8):
            put(b, (-10 + i * S.MODULE, 0, 0))
        put(e, (-10, 0, 0), 0)
        put(e, (10, 0, 0), 0)
        put(cn, (-5, 0, 0))
        put(bn, (-2.4, 3.45, 0))
        put(bn, (3.0, 3.45, 0))
        put(nb, (6.6, 3.3, 0))
        put(nf, (6.6, 3.3, 0))
    elif variant == "tunnel":
        l1, l2 = T.lining("Lining", tmp, m, False, lod), T.lining("LiningPair", tmp, m, True, lod)
        p1, p2 = T.portal("Portal", tmp, m, False, lod), T.portal("PortalPair", tmp, m, True, lod)
        q = S.TUNNEL
        root["single_w"], root["pair_w"], root["side"] = q["single_w"], q["pair_w"], q["portal_side"]
        root["single_top"], root["pair_top"], root["up"] = q["single_top"], q["pair_top"], q["portal_up"]
        for yc, lin, por, off in ((9.5, l1, p1, 0), (-9.5, l2, p2, S.PAIR / 2)):
            for s in (1, -1):
                y = yc + s * off
                o = put(por, (0, y, 0), 0, (1, s, 1))
                o.data.materials[0].use_backface_culling = False
                for i in range(4):
                    put(lin, (i * S.MODULE, y, 0), 0, (1, s, 1))
    else:
        put(X.buffer_stop("BufferStopNarrow", tmp, m, 1.067, lod), (0, 2.2, 0))
        put(X.buffer_stop("BufferStopStandard", tmp, m, 1.435, lod), (0, -2.2, 0))
        put(X.sign_post("SignPost", tmp, m, lod), (-1.4, 0, -.6))
        put(X.sign_face("SignFace", tmp, m, lod), (-1.4, 0, -.6))
    for o in list(tmp.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(tmp)
    bpy.context.view_layer.update()
    return root


def viaduct(root, k, put):
    """見本: 手前から標準ラーメン・桁・箱桁（アーチの骨つき）の複線を 20 m ずつ。防音壁は種類を替えて並べる。"""
    D, B, P, G, W, F = S.DECK, S.BEAM, S.PIER, S.GIRDER, S.WALL, S.FENCE
    root["edge"], root["slab"], root["unit"] = D["edge"], D["slab"], S.UNIT
    root["beam_y"], root["beam_h"], root["pier_pitch"], root["cap_mid"], root["lap"] = B["y"], B["h"], P["pitch"], P["cap_mid"], B["lap"]
    root["tie"], root["ibeam_y"], root["wall_y"], root["head_h"], root["tee_h"] = P["tie"][1], S.IBEAM["y"], W["y"], W["head_h"], W["tee_h"]
    root["fence_in"], root["fence_top"], root["fence_low"], root["curb"], root["fence_raised"] = F["inner"], F["high"], F["low"], D["curb"], F["top"]
    root["pylon_y"], root["truss_h"], root["truss_y"] = S.PYLON["y"], S.MEMBER["h"], S.MEMBER["y"]
    M, H, PY = S.MODULE, 9.0, S.PAIR / 2
    walls = {0: (("Fence_h",), ("Fence_w", "Fence_c")), 1: (("Fence_l",), ("Fence_w", "Fence_a")), 2: (("Fence_w",), ("Fence_h", "Fence_k"))}

    def half(x0, s, outer, inner=(), dz=0.0, sz=1.0, n=8):
        """曲げる部品を片側 n 個。s: +1 左の線路、-1 右の線路"""
        for i in range(n):
            x = x0 + i * M
            for q, turn in ((outer, s < 0), (inner, s > 0)):
                for name in q:
                    put(k[name], (x + M if turn else x, s * PY, dz), PI if turn else 0, (1, 1, sz))

    def at(name, x, s, z, inner=False, y=0.0, sc=(1, 1, 1)):
        t = (s < 0) != inner
        put(k[name], (x, s * PY + (-y if t else y), z), PI if t else 0, sc)

    def stack(x, s, names, z0, z1, y=0.0):
        n = max(1, round((z0 - z1) / S.UNIT))
        h = (z0 - z1) / n
        for name, inner in names:
            for i in range(n):
                at(name, x, s, z0 - i * h, inner, y, (1, 1, h / S.UNIT))

    for s in (1, -1):
        for j, x0 in enumerate((0.0, 26.0, 52.0)):
            half(x0, s, ("DeckOuter",), ("DeckInner",))
            half(x0, s, walls[j][s < 0])
            for x in (x0, x0 + 20):
                at("FencePost", x, s, D["curb"], sc=(1, 1, F["high"] - D["curb"]))
        # 標準ラーメン（柱の片方は鋼板巻き。まん中に調整桁の切れ目）
        half(0, s, ("Beam",))
        half(0, s, ("SnowPipe",))
        for x in (2.5, 7.5, 12.5, 17.5):
            at("SnowHead", x, s, 0)
        for x, col in ((3.7, "Column"), (16.3, "ColumnJacket")):
            at("CapOuter", x, s, 0)
            at("CapInner", x, s, 0, True)
            at("Haunch", x, s, 0)
            stack(x, s, ((col, False),), -B["h"], -H, B["y"])
            at("Footing", x, s, -H, y=B["y"])
        for x, g in ((3.7 + B["lap"], "GerberA"), (16.3 - B["lap"], "GerberB")):
            at(g if s > 0 else {"GerberA": "GerberB", "GerberB": "GerberA"}[g], x, s, 0)
        at("DrainHead", 3.7, s, 0)
        stack(3.7, s, (("Drain", False),), -D["slab"] - P["cap_h"], -H)
        # 桁
        h = 1.9
        for y in (S.IBEAM["y"], -S.IBEAM["y"]):
            for i in range(8):
                put(k["IBeam"], (26 + i * M + (M if s < 0 else 0), s * (PY + y), -D["slab"]), 0 if s > 0 else PI, (1, 1, h))
        for x in (27, 36, 45):
            for inner, w in ((False, S.IBEAM["y"]), (True, PY)):
                at("Diaphragm", x, s, -D["slab"], inner, sc=(1, w, h))
        z = -D["slab"] - h - .16
        for y in (S.IBEAM["y"], -S.IBEAM["y"]):
            put(k["Bearing"], (36, s * (PY + y), z))
        at("TeeOuter", 36, s, z)
        at("TeeInner", 36, s, z, True)
        stack(36, s, (("WallOuter", False), ("WallInner", True)), z - W["tee_h"], -H)
        # 箱桁と、その下にアーチの骨
        h = 2.6
        half(52, s, ("BoxOuter",), ("BoxInner",), -D["slab"], h)
        z = -D["slab"] - h - .16
        put(k["Bearing"], (62, s * (PY + .5), z))
        at("HeadOuter", 62, s, z)
        at("HeadInner", 62, s, z, True)
        stack(62, s, (("WallOuter", False), ("WallInner", True)), z - W["head_h"], -H)
        half(78, s, ("RibOuter",), ("RibInner",), -H + 2, 1.3, 2)
    at("TieBeam", 90, 1, -H + 3, y=0)
    at("TieCross", 95, 1, -H + 3)
    at("Seat", 97, 1, -H + 2)
    for i in range(4):
        put(k["Pylon"], (102, 0, -i * S.UNIT))
    put(k["PylonTop"], (102, 0, 0))
    put(k["Cable"], (104, 1, 0), 0, (6, 1, 1))
    put(k["Member"], (104, -1, 0), 0, (6, 1, 1))


def stats(root):
    one = {}
    for o in root.children:
        one[o.data.name] = sum(len(p.vertices) - 2 for p in o.data.polygons)
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in root.children), one
