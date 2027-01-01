"""高架橋の部品。左半分（線路の中心から外側）と、複線の内側（中心から軌道間の中央まで）に分けて作る。

構造の種類（シミュレーターが組み合わせる）:
  標準ラーメン    Beam・Cap・Haunch・Column（鋼板巻きの補強は ColumnJacket）。切れ目の調整桁は GerberA / GerberB、高い所の中層梁は TieBeam
  桁（PC・RC）    IBeam・Diaphragm と、張り出しのある橋脚 Tee
  箱桁            Box・Wall・Head。桁の高さを径間に合わせて伸ばす（橋脚の上で高い変断面もこの部品で作る）
  逆ランガーアーチ  箱桁の下に、アーチの骨 Rib と鉛直材（Wall を細くしたもの）
  斜張橋など      箱桁の両脇に、塔 Pylon（頭は PylonTop）と斜材 Cable
  下路トラス      箱桁（床）の両脇と上に、部材 Member を組む
防音壁: Fence_l 低い直壁、Fence_w 直壁、Fence_h 逆 L 型。重ねるもの: _a 吸音板、_c 透明板の嵩上げ、_k 不透明の板の嵩上げ
"""
import math

import bmesh

import spec as S
from lib import bl, sweep

D, B, P, G, W, F = S.DECK, S.BEAM, S.PIER, S.GIRDER, S.WALL, S.FENCE
E, M, SLAB, IN = D["edge"], S.MODULE, D["slab"], S.PAIR / 2


# ---- 下請け ----

def quads(name, coll, faces, mat):
    """四角形をそのまま並べる（目地・継ぎ目など、薄い線の飾り）。点は表から見て左回り。"""
    bm = bmesh.new()
    for f in faces:
        bm.faces.new([bm.verts.new(p) for p in f])
    ob = bl.from_bm(name, bm, coll, mat)
    ob.data.uv_layers.new(name="UVMap")
    return ob


def skin(name, coll, prof, m, u=5.0):
    """雨だれの画像を、面の上端から下端までいっぱいに貼る帯。prof は上から下へ。"""
    n = sum(math.dist(a, b) for a, b in zip(prof, prof[1:]))
    ob = sweep.strip(name, coll, prof, M, m["weathered"], tile=1.0, smooth=25)
    for d in ob.data.uv_layers[0].data:
        d.uv = (d.uv[0] / u, 1 - d.uv[1] / n)
    return ob


def shaft(name, coll, poly, mat, closed=True, length=S.UNIT, tile=2.0, smooth=30):
    """断面 poly [(x, y)...]（上から見て右回り）を下へ伸ばした筒。上端 z = 0、ふたはない。"""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    n, d = len(poly), 0.0
    rows = [[bm.verts.new((x, y, z)) for x, y in poly] for z in (0, -length)]
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        L = math.dist(poly[i], poly[j])
        f = bm.faces.new((rows[0][i], rows[0][j], rows[1][j], rows[1][i]))
        for lp, c in zip(f.loops, ((d, 0), (d + L, 0), (d + L, -length), (d, -length))):
            lp[uv].uv = (c[0] / tile, c[1] / tile)
        d += L
    ob = bl.from_bm(name, bm, coll, mat)
    bl.shade(ob, smooth)
    return ob


def box(name, coll, mn, mx, mat, tile=2.0):
    return sweep.box_uv(bl.box_minmax(name, coll, mn, mx, mat), tile)


def slab_x(name, coll, prof, x0, x1, mat, tile=2.0):
    """yz の断面を x0〜x1 に押し出した、ふたのある塊。"""
    return sweep.box_uv(bl.prism(name, coll, prof, "YZ", x0, x1, mat, smooth=20), tile)


def seams(name, coll, y, z0, z1, mat, side=1, xs=(0.0, M / 2), w=.007):
    """縦の目地。side: +1 外側の面、-1 内側の面"""
    y += side * .003
    q = [((x - w, y, z0), (x + w, y, z0), (x + w, y, z1), (x - w, y, z1)) for x in xs]
    return quads(name, coll, [f[::-1] if side > 0 else f for f in q], mat)


# ---- 床版 ----

def deck_outer(name, coll, m, lod=0):
    """床版と地覆、線路わきのケーブルの溝。防音壁は別の部品。"""
    wy, wz, cy, cz, tip = D["walk_y"], D["walk"], D["curb_y"], D["curb"], D["tip"]
    prof = [(0, 0), (wy, 0), (wy, wz), (cy, wz), (cy, cz), (E, cz), (E, -tip + .03), (E - .03, -tip), (2.35, -SLAB), (0, -SLAB)]
    if lod:
        prof = [(0, 0), (wy, 0), (wy, wz), (cy, cz), (E, cz), (E, -tip), (2.35, -SLAB), (0, -SLAB)]
    p = [sweep.strip(name, coll, prof, M, m["concrete"], tile=2.0, smooth=30)]
    if not lod:                                               # 溝のふたの継ぎ目
        n = round(M / D["lid"])
        p.append(quads(name + "_lid", coll, [((x - .006, wy + .03, wz + .003), (x + .006, wy + .03, wz + .003), (x + .006, cy - .06, wz + .003), (x - .006, cy - .06, wz + .003)) for x in (i * D["lid"] + .01 for i in range(n))], m["dark_concrete"]))
    return bl.join(p, name)


def deck_inner(name, coll, m, lod=0):
    return sweep.strip(name, coll, [(0, 0), (IN, 0), (IN, -.02), (IN, -SLAB), (0, -SLAB)], M, m["concrete"], tile=2.0, smooth=30)


# ---- 標準ラーメン ----

def beam(name, coll, m, lod=0):
    """縦梁。床版との付け根にハンチがある。"""
    y0, y1, z, h = B["y"] - B["w"] / 2, B["y"] + B["w"] / 2, -B["h"], .12
    out = [(y1 + h, -SLAB + .004), (y1, -SLAB - h), (y1, z)]
    rest = [(y1, z), (y0, z), (y0, -SLAB - h), (y0 - h, -SLAB + .004)]
    if lod:
        return sweep.strip(name, coll, [(y1, -SLAB), (y1, z), (y0, z), (y0, -SLAB)], M, m["concrete"], tile=2.0, smooth=30)
    return bl.join([skin(name, coll, out, m), sweep.strip(name + "_in", coll, rest, M, m["concrete"], tile=2.0, smooth=30)], name)


def cap_outer(name, coll, m, lod=0):
    """横梁の外側（柱の上から線路の中心まで）。柱のきわはハンチで深い。"""
    x, y, h, mid = P["cap_w"] / 2, B["y"] + P["col"] / 2, SLAB + P["cap_h"], SLAB + P["cap_mid"]
    return slab_x(name, coll, [(0, -SLAB), (y, -SLAB), (y, -h), (B["y"] - .75, -h), (B["y"] - 1.25, -mid), (0, -mid)], -x, x, m["concrete"])


def cap_inner(name, coll, m, lod=0):
    x = P["cap_w"] / 2
    return box(name, coll, (-x, 0, -SLAB - P["cap_mid"]), (x, IN, -SLAB), m["concrete"])


def haunch(name, coll, m, lod=0):
    """柱の前後の、縦梁の下のハンチ。"""
    L, h = B["haunch"]
    c, z, y0, y1 = P["col"] / 2, -B["h"], B["y"] - B["w"] / 2 + .03, B["y"] + B["w"] / 2 - .03
    pts = [(c + L, z + .01), (c, z - h), (-c, z - h), (-c - L, z + .01)]
    return sweep.box_uv(bl.prism(name, coll, pts, "XZ", y0, y1, m["concrete"], smooth=20), 2.0)


def _square(a, r):
    q = a / 2
    return [(q - r, q), (q, q - r), (q, -q + r), (q - r, -q), (-q + r, -q), (-q, -q + r), (-q, q - r), (-q + r, q)] if r else [(q, q), (q, -q), (-q, -q), (-q, q)]


def column(name, coll, m, lod=0):
    """柱 1 段（上端 z = 0、長さ UNIT）。"""
    return shaft(name, coll, _square(P["col"], 0 if lod else .04), m["concrete"])


def column_jacket(name, coll, m, lod=0):
    """鋼板を巻いて補強した柱 1 段。段ごとに溶接の継ぎ目がある。"""
    a = P["jacket"]
    p = [shaft(name, coll, _square(a, 0 if lod else .07), m["jacket"])]
    if not lod:
        p.append(shaft(name + "_weld", coll, _square(a + .012, .07), m["steel"], length=.03))
    return bl.join(p, name)


def footing(name, coll, m, lod=0):
    a, b, h = P["footing"]
    return box(name, coll, (-a / 2, -b / 2, -h), (a / 2, b / 2, .12), m["dark_concrete"])


def gerber(name, coll, m, mirror, lod=0):
    """調整桁の受け口: 縦梁の側面にかぎ形の切れ目、下に落橋防止の金具。x = 0 は受け口の上側の縦の切れ目。"""
    y0, y1, t, L, z0, zm, z1 = B["y"] - B["w"] / 2, B["y"] + B["w"] / 2, .018, .50, -SLAB - .12, -.66, -B["h"]
    p, dark = [], m["dark"]
    side = lambda y, s: [f[::-1] if s > 0 else f for f in (
        ((-t, y, zm), (t, y, zm), (t, y, z0), (-t, y, z0)), ((-t, y, zm - t), (L + t, y, zm - t), (L + t, y, zm + t), (-t, y, zm + t)), ((L - t, y, z1), (L + t, y, z1), (L + t, y, zm), (L - t, y, zm)))]
    under = [((L - t, y0, z1 - .004), (L - t, y1, z1 - .004), (L + t, y1, z1 - .004), (L + t, y0, z1 - .004))]
    p.append(quads(name, coll, side(y1 + .005, 1) + side(y0 - .005, -1) + under, dark))
    # 地覆の切れ目
    p.append(quads(name + "_curb", coll, [((-t, E + .004, -D["tip"]), (-t, E + .004, D["curb"]), (t, E + .004, D["curb"]), (t, E + .004, -D["tip"]))], dark))
    if not lod:
        for y in (y0 - .05, y1 + .05):
            p.append(bl.box(name + "_plate", coll, (1.05, .035, .26), (L / 2, y, -.84), m["jacket"]))
            p += [bl.box(name + "_bolt", coll, (.05, .10, .05), (L / 2 + dx, y, -.84), m["steel"]) for dx in (-.42, -.28, .28, .42)]
    ob = bl.join(p, name)
    return bl.mirror_x(ob, name + "_m") if mirror else ob


def tie_beam(name, coll, m, lod=0):
    """高い高架橋の、柱の途中をつなぐ梁（中層梁）。z = 0 が上面。"""
    w, h = P["tie"]
    y0, y1 = B["y"] - w / 2, B["y"] + w / 2
    return sweep.strip(name, coll, [(y0, 0), (y1, 0), (y1, -h), (y0, -h)], M, m["concrete"], tile=2.0, closed=True, smooth=20)


def tie_cross(name, coll, m, lod=0):
    w, h = P["tie"]
    return box(name, coll, (-w / 2, 0, -h), (w / 2, 1.0, 0), m["concrete"])


def drain(name, coll, m, lod=0):
    """柱に沿って下りる排水管 1 段。"""
    y, r, n = B["y"] + P["col"] / 2 + .10, .055, 4 if lod else 8
    p = [shaft(name, coll, [(.12 + r * math.sin(a), y + r * math.cos(a)) for a in (2 * math.pi * i / n for i in range(n))], m["pipe"], smooth=60)]
    if not lod:
        p.append(bl.box(name + "_band", coll, (.17, .16, .035), (.12, y - .02, -.9), m["steel"]))
    return bl.join(p, name)


def drain_head(name, coll, m, lod=0):
    y = B["y"] + P["col"] / 2 + .10
    return bl.curve_mesh(name, coll, [(.12, 2.62, -.24), (.12, 2.62, -.52), (.12, y, -.95), (.12, y, -SLAB - P["cap_h"])], .055, m["pipe"], 4)


# ---- 桁と橋脚 ----

def ibeam(name, coll, m, lod=0):
    """PC・RC の桁 1 本（中心 y = 0、上端 z = 0、高さ 1）。"""
    q = S.IBEAM
    f, w, b = q["flange"], q["web"], q["bulge"]
    half = [(f, 0), (f, -.07), (w, -.13), (w, -.78), (b, -.87), (b, -1)]
    if lod:
        half = [(f, 0), (w, -.12), (w, -.80), (b, -1)]
    return bl.join([skin(name, coll, half, m), sweep.strip(name + "_in", coll, [(b, -1)] + [(-y, z) for y, z in half[::-1]], M, m["concrete"], tile=2.0, smooth=20)], name)


def diaphragm(name, coll, m, lod=0):
    """桁どうしをつなぐ横桁（線路の中心から 1 m、高さ 1）。"""
    return box(name, coll, (-.13, 0, -.86), (.13, 1.0, 0), m["concrete"])


def box_outer(name, coll, m, lod=0):
    """箱桁の外側（床版の下面 z = 0 から、高さ 1）。"""
    t, w, b = G["top"], G["web"], G["bottom"]
    p = [skin(name, coll, [(t, 0), (w, -.07), (b, -.955), (b - .08, -1)] if not lod else [(t, 0), (w, -.07), (b, -1)], m),
         sweep.strip(name + "_soffit", coll, [(b - .08 if not lod else b, -1), (0, -1)], M, m["concrete"], tile=2.0)]
    if not lod:                                               # 張り出し架設のブロックの継ぎ目
        k = lambda z: w + (b - w) * (z + .07) / (-.955 + .07) + .006
        p.append(quads(name + "_joint", coll, [((.008, k(-.08), -.08), (.008, k(-.94), -.94), (-.008, k(-.94), -.94), (-.008, k(-.08), -.08))], m["dark_concrete"]))
    return bl.join(p, name)


def box_inner(name, coll, m, lod=0):
    return sweep.strip(name, coll, [(IN, -1), (0, -1)], M, m["concrete"], tile=2.0)


def wall_outer(name, coll, m, lod=0):
    """小判形の橋脚 1 段の外側。"""
    x, y, r, n = W["x"], W["y"], W["r"], 2 if lod else 6
    arc = [(x - r + r * math.cos(a), y - r + r * math.sin(a)) for a in (math.pi / 2 * i / n for i in range(n + 1))]
    return shaft(name, coll, ([(-x, 0)] + [(-a, b) for a, b in arc] + arc[::-1] + [(x, 0)]), m["concrete"], closed=False, smooth=35)


def wall_inner(name, coll, m, lod=0):
    x = W["x"]
    return bl.join([shaft(name + k, coll, q, m["concrete"], closed=False) for k, q in (("", [(-x, 0), (-x, IN)]), ("_b", [(x, IN), (x, 0)]))], name)


def head_outer(name, coll, m, lod=0):
    """箱桁を受ける橋脚の頭（上面 z = 0）。"""
    x, y, h = W["head_x"], W["head_y"], W["head_h"]
    return slab_x(name, coll, [(0, 0), (y, 0), (y, -h * .55), (W["y"], -h), (0, -h)], -x, x, m["concrete"])


def head_inner(name, coll, m, lod=0):
    return box(name, coll, (-W["head_x"], 0, -W["head_h"]), (W["head_x"], IN, 0), m["concrete"])


def tee_outer(name, coll, m, lod=0):
    """桁を受ける、張り出しのある橋脚の頭（T 形）。"""
    x, y, h = W["head_x"], W["tee_y"], W["tee_h"]
    return slab_x(name, coll, [(0, 0), (y, 0), (y, -h * .45), (W["y"], -h), (0, -h)], -x, x, m["concrete"])


def tee_inner(name, coll, m, lod=0):
    return box(name, coll, (-W["head_x"], 0, -W["tee_h"]), (W["head_x"], IN, 0), m["concrete"])


def seat(name, coll, m, lod=0):
    """橋の端の橋脚で、低いラーメンの梁を受ける段（線路の中心から 1 m、高さ 1）。"""
    return box(name, coll, (-.42, 0, 0), (.42, 1.0, 1.0), m["concrete"])


def bearing(name, coll, m, lod=0):
    """桁の下の支承。下面 z = 0。"""
    p = [bl.box(name, coll, (.50, .60, .16), (0, 0, .08), m["dark"])]
    if not lod:
        p.append(bl.box(name + "_plate", coll, (.62, .72, .05), (0, 0, .025), m["steel"]))
    return bl.join(p, name)


def rib_outer(name, coll, m, lod=0):
    """アーチの骨の外側（中心 z = 0、高さ 1）。"""
    y = S.RIB["y"]
    return bl.join([skin(name, coll, [(y, .5), (y, -.5)], m), sweep.strip(name + "_top", coll, [(0, .5), (y, .5)], M, m["concrete"], tile=2.0), sweep.strip(name + "_low", coll, [(y, -.5), (0, -.5)], M, m["concrete"], tile=2.0)], name)


def rib_inner(name, coll, m, lod=0):
    return bl.join([sweep.strip(name, coll, [(0, .5), (IN, .5)], M, m["concrete"], tile=2.0), sweep.strip(name + "_low", coll, [(IN, -.5), (0, -.5)], M, m["concrete"], tile=2.0)], name)


def pylon(name, coll, m, lod=0):
    """斜張橋・エクストラドーズド橋の塔 1 段（上端 z = 0、長さ UNIT）。"""
    q = S.PYLON
    a, b, r = q["a"] / 2, q["b"] / 2, 0 if lod else q["r"]
    p = [(a - r, b), (a, b - r), (a, -b + r), (a - r, -b), (-a + r, -b), (-a, -b + r), (-a, b - r), (-a + r, b)] if r else [(a, b), (a, -b), (-a, -b), (-a, b)]
    return shaft(name, coll, p, m["concrete"])


def pylon_top(name, coll, m, lod=0):
    q = S.PYLON
    return box(name, coll, (-q["a"] / 2 - .08, -q["b"] / 2 - .08, -.25), (q["a"] / 2 + .08, q["b"] / 2 + .08, .10), m["concrete"])


def cable(name, coll, m, lod=0):
    """斜材（x = 0〜1）。"""
    return bl.cyl(name, coll, S.CABLE, 1.0, (.5, 0, 0), "X", 4 if lod else 8, m["jacket"])


def member(name, coll, m, lod=0):
    """トラスの部材（x = 0〜1）。軽量版でないものは、上下のフランジと腹板に分ける。"""
    a = S.MEMBER["a"] / 2
    if lod:
        return box(name, coll, (0, -a, -a), (1, a, a), m["jacket"])
    return bl.join([box(name + k, coll, (0, -y1, z0), (1, y1, z1), m["jacket"]) for k, y1, z0, z1 in (("", a, a - .05, a), ("_w", a - .09, -a + .05, a - .05), ("_b", a, -a, -a + .05))], name)


# ---- 防音壁 ----

def fence(name, coll, m, h, hook=False, lod=0):
    o, i, z, c = F["out"], F["inner"], D["curb"], .015
    top = [(i, h - c), (i + c, h), (o - c, h), (o, h - c)]
    if hook:
        a, t = i - F["lip"] + (o - i), F["lip_t"]
        top = [(i, h - t - .14), (i - .12, h - t), (a, h - t), (a, h), (o - c, h), (o, h - c)]
    if lod:
        top = [(i, h), (o, h)] if not hook else [(i, h - F["lip_t"]), (i - F["lip"] + (o - i), h - F["lip_t"]), (i - F["lip"] + (o - i), h), (o, h)]
    p = [skin(name, coll, [top[-1], (o, z)], m), sweep.strip(name + "_in", coll, [(i, z)] + top, M, m["concrete"], tile=2.0, smooth=20)]
    if not lod:
        p.append(seams(name + "_seam", coll, o, z, h - c, m["dark_concrete"]))
        p.append(seams(name + "_seam_in", coll, i, z, h - (.26 if hook else c), m["dark_concrete"], -1))
        p.append(quads(name + "_base", coll, [((0, o + .003, z), (0, o + .003, z + .025), (M, o + .003, z + .025), (M, o + .003, z))], m["dark_concrete"]))
    return bl.join(p, name)


def absorb(name, coll, m, lod=0):
    """壁の内側に貼る吸音板。"""
    (z0, z1), y1, w = F["absorb"], F["inner"], F["panel"]
    if lod:
        return sweep.strip(name, coll, [(y1, z0), (y1 - .07, z0), (y1 - .07, z1), (y1, z1)], M, m["absorb"], tile=2.0, smooth=20)
    p = []
    for k in range(2):
        x = k * w
        p.append(box(f"{name}_{k}", coll, (x + .02, y1 - .07, z0), (x + w - .02, y1, z1), m["absorb"]))
        p += [bl.box_minmax(f"{name}_r{k}{j}", coll, (x + .02, y1 - .082, z - .02), (x + w - .02, y1 - .07, z + .02), m["steel"]) for j, z in enumerate((z0 + .03, (z0 + z1) / 2, z1 - .03))]
    return bl.join(p, name)


def raised(name, coll, m, kind, lod=0):
    """壁の上に継ぎ足した板。kind: "clear" 透明板、"panel" 不透明の板"""
    y, z0, z1 = (F["out"] + F["inner"]) / 2 + .02, F["high"], F["top"]
    t = .012 if kind == "clear" else .06
    rail = lambda n, z, a, b: sweep.strip(n, coll, [(y - a, z - b), (y - a, z + b), (y + a, z + b), (y + a, z - b)], M, m["steel"], closed=True, smooth=20)
    face = sweep.strip(name, coll, [(y - t / 2, z0 + .03), (y - t / 2, z1 - .02), (y + t / 2, z1 - .02), (y + t / 2, z0 + .03)], M, m[kind], tile=2.0, smooth=20)
    p = [face, rail(name + "_t", z1 - .02, .035, .025)]
    if not lod:
        p.append(rail(name + "_b", z0 + .03, .045, .03))
        for x in (.05, M / 2 + .05):
            p.append(bl.box_minmax(name + "_post", coll, (x - .05, y - .10, z0 - .02), (x + .05, y - t / 2, z1), m["steel"]))
        if kind == "panel":
            p.append(quads(name + "_j", coll, [((0, y + .034, z), (0, y + .034, z + .014), (M, y + .034, z + .014), (M, y + .034, z)) for z in (z0 + .40, z0 + .75)], m["dark"]))
    return bl.join(p, name)


def fence_post(name, coll, m, lod=0):
    """壁の種類が替わる所と端の柱（下端 z = 0、高さ 1）。"""
    return box(name, coll, (-.13, F["inner"] - .035, 0), (.13, F["out"] + .035, 1.0), m["concrete"])


# ---- 消雪の散水設備 ----

def snow_pipe(name, coll, m, lod=0):
    y, z, r = S.SNOW["y"], S.SNOW["z"], S.SNOW["r"]
    n = 4 if lod else 8
    p = [sweep.strip(name, coll, [(y + r * math.sin(a), z + r * math.cos(a)) for a in (2 * math.pi * i / n for i in range(n))], M, m["pipe"], closed=True, smooth=60)]
    if not lod:
        p.append(bl.box_minmax(name + "_leg", coll, (.6, y - .05, 0), (.68, y + .05, z), m["steel"]))
    return bl.join(p, name)


def snow_head(name, coll, m, lod=0):
    """散水の立ち上がりとノズル。"""
    y, z, h = S.SNOW["y"], S.SNOW["z"], S.SNOW["riser"]
    return bl.join([bl.cyl(name, coll, .020, h - z, (0, y, (h + z) / 2), seg=6, mat=m["pipe"]), bl.cyl(name + "_n", coll, .042, .09, (0, y, h), seg=8, mat=m["copper"])], name)


def parts(coll, m, lod=0):
    """名前 → 部品。軽量版は、描画回数を減らすため材質の種類をしぼる"""
    if lod:
        m = {**m, **dict.fromkeys(("steel", "pipe", "copper"), m["jacket"]), "dark": m["concrete"], "dark_concrete": m["concrete"]}
    mk = lambda f, *a: (lambda n: f(n, coll, m, *a, lod))
    L = dict(
        DeckOuter=mk(deck_outer), DeckInner=mk(deck_inner),
        Beam=mk(beam), CapOuter=mk(cap_outer), CapInner=mk(cap_inner), Haunch=mk(haunch), Column=mk(column), ColumnJacket=mk(column_jacket), Footing=mk(footing),
        GerberA=mk(gerber, False), GerberB=mk(gerber, True), TieBeam=mk(tie_beam), TieCross=mk(tie_cross), Drain=mk(drain), DrainHead=mk(drain_head),
        IBeam=mk(ibeam), Diaphragm=mk(diaphragm), BoxOuter=mk(box_outer), BoxInner=mk(box_inner),
        WallOuter=mk(wall_outer), WallInner=mk(wall_inner), HeadOuter=mk(head_outer), HeadInner=mk(head_inner), TeeOuter=mk(tee_outer), TeeInner=mk(tee_inner),
        Seat=mk(seat), Bearing=mk(bearing), RibOuter=mk(rib_outer), RibInner=mk(rib_inner),
        Pylon=mk(pylon), PylonTop=mk(pylon_top), Cable=mk(cable), Member=mk(member),
        Fence_l=mk(fence, F["low"], False), Fence_w=mk(fence, F["high"], False), Fence_h=mk(fence, F["high"], True),
        Fence_a=mk(absorb), Fence_c=mk(raised, "clear"), Fence_k=mk(raised, "panel"), FencePost=mk(fence_post),
        SnowPipe=mk(snow_pipe), SnowHead=mk(snow_head),
    )
    return {n: _named(f(n), n) for n, f in L.items()}


def _named(ob, n):
    ob.name = ob.data.name = n
    return ob
