"""前照灯と尾灯: 形と、点け方の切り替え。

200 系は、同じ丸い窓の中の灯が、走る向きによって前照灯にも尾灯にもなる（尾灯のときは赤いフィルターが掛かる）[写真]。
点け方は glTF の標準の拡張 KHR_materials_variants で持たせる（E1 系・E4 系と同じ）。STATES の名前を選ぶと材質だけが入れ替わる。
光のにじみを置く目印として、空のノード <号車>_<a|b>_Lamp_<役割>_<L|R> も入れる。役割 = 点いているときの材質 <役割>_on の名前。
"""
import bpy
import numpy as np

import spec as S
from lib.shapes import disc, lathe
from lib.soup import Soup, unit

MATS = {   # 消灯のときの名前: {点け方: 名前}
    "lamp": {"head": "lamp_on", "tail": "red_on"},
    "lamp_tube": {"head": "lamp_tube_head", "tail": "lamp_tube_tail"},
    "lamp_back": {"head": "lamp_back_head", "tail": "lamp_back_tail"},
    "glass_lamp": {},
    "lamp_bezel": {},
}
STATES = {"Forward": dict(N="head", T="tail"), "Reverse": dict(N="tail", T="head"), "Off": {}}         # 新潟方へ / 東京方へ走る
X = lambda d: S.X_TIP - d


def shape(b, lite=False):
    """片側の灯: 前を向いた筒の奥の板に、丸い灯が上下に 2 つ。筒の内側は磨いた金属で、灯の色に染まる [写真 A・B・D]"""
    s, L = Soup(), b.loops["lamp"]
    seg = 14 if lite else 32
    R = L["ring"](L["r"], -.018)
    B = R * [0, 1, 1] + [X(S.LAMP_BACK), 0, 0]
    c = B.mean(0)
    ks = np.linspace(0, 1, 2 if lite else 6)
    for k0, k1 in zip(ks[:-1], ks[1:]):
        s.quads(R + (B - R) * k0, R + (B - R) * k1, unit((c - B) * [0, 1, 1]), None, "lamp_tube", True)
    s.polygon(B, [1, 0, 0], None, "lamp_back")
    for y, z in S.LAMP_IN:
        p = np.array([X(S.LAMP_BACK), y, z])
        if not lite:
            lathe(s, p, [1, 0, 0], [(.100, 0), (.100, .018), (.093, .027), (.086, .020)], "lamp_bezel", seg)
        lathe(s, p, [1, 0, 0], [(.087, .012), (.074, .027), (.046, .038), (0, .042)], "lamp", seg)
    if not lite:
        for t in np.linspace(0, 2 * np.pi, 13)[:-1] + .2:   # 金枠のねじ
            e = L["c"] + L["n"] * L["h"] + .5 * (L["r"] + L["R"]) * (np.cos(t) * L["a"] + np.sin(t) * L["b"])
            disc(s, e, L["n"], .0065, "lamp_bezel", 8, .0012)
    return s


def build(b, glass, lite=False):
    """左右の灯。灯のガラスも、車体のガラス glass から移す"""
    s = shape(b, lite)
    s.merge(s.mirrored()).merge(glass.pick(lambda m: m == "glass_lamp"))
    rest = glass.pick(lambda m: m != "glass_lamp")
    glass.P, glass.N, glass.T, glass.M = rest.P, rest.N, rest.T, rest.M
    return s


def sockets():
    """灯の目印 [(名前, 中心, 半径)]。前照灯と尾灯は同じ場所で、点いている方の材質が選ばれる"""
    return [(f"{i}_Lamp_{r}_{k}", (X(S.LAMP_BACK - .05), y * g, z), .09) for i, (y, z) in zip("ab", S.LAMP_IN) for r in ("lamp", "red") for k, g in (("L", 1), ("R", -1))]


def end_of(first):
    return "T" if first else "N"


def material(role, state):
    return MATS[role].get(state, role)


def register():
    """場面に、切り替えの名前を並べる（書き出しが使う）"""
    p = bpy.context.preferences.addons["io_scene_gltf2"].preferences
    if not p.KHR_materials_variants_ui:
        p.KHR_materials_variants_ui = True
    v = bpy.data.scenes[0].gltf2_KHR_materials_variants_variants
    v.clear()
    for i, n in enumerate(STATES):
        o = v.add()
        o.variant_idx = i                                   # 名前より先に入れないと、名前が書き換えられる
        o.name = n


def mesh_for(base, end, M, prefix):
    """灯のメッシュの写しに、その端の点け方を書き込む"""
    me = base.copy()
    me.name = f"Lights_{end}"
    state = [STATES[n].get(end, "off") for n in STATES]
    for i, role in enumerate([m.name[len(prefix):] for m in base.materials]):
        me.materials[i] = M[material(role, state[0])]
        by = {}
        for k, q in enumerate(state):
            by.setdefault(material(role, q), []).append(k)
        if not MATS[role]:
            continue
        for name, ks in by.items():
            d = me.gltf2_variant_mesh_data.add()
            d.material_slot_index, d.material = i, M[name]
            for k in ks:
                d.variants.add().variant.variant_idx = k
    return me


def show(name, objects, prefix):
    """Blender の中で点け方を変える（レンダー用）。objects = {端の名前: 灯のオブジェクト}"""
    for end, o in objects.items():
        for i, m in enumerate(o.data.materials):
            role = next(r for r in MATS if m.name[len(prefix):] in (r, *MATS[r].values()))
            o.data.materials[i] = bpy.data.materials[prefix + material(role, STATES[name].get(end, "off"))]
