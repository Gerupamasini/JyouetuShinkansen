"""台車: 電動車の DT205 と付随車の TR7003。

E1 系は裾の切り欠きが高く、台車の側面がよく見える。軸箱・支持板・軸ばね・ヨーダンパと車体側の受けは、
保存車 E153-104 の先頭台車の写真（真横、395 画素/m に縮小）から位置と形を読んで作る。奥行きは推定。
輪軸・枠の内側・主電動機・歯車箱・ブレーキは、共通の新幹線台車部品 (lib.parts.hsr_bogie) を E1 系の寸法で使う。
"""
import bpy
import numpy as np

import spec as S
from common import e4
from details import UP, box, disc, lathe, tube
from lib import bl, parts
from lib.parts import hsr_bogie as HB
from mesh import Soup

_b = e4("bogies")
KIND = {True: "DT205", False: "TR7003"}
EYE = np.eye(3)
Y_BOX, Y_FACE, Y_YAW = 1.00, 1.130, 1.330                    # 軸箱の中心、軸箱の外の面、ヨーダンパの中心 [推]


def turned(s):
    """前後を入れ替えた写し (x → -x)"""
    o = Soup()
    for P, N, T, M in zip(s.P, s.N, s.T, s.M):
        o.P.append((np.asarray(P) * [-1, 1, 1])[:, ::-1])
        o.N.append((np.asarray(N) * [-1, 1, 1])[:, ::-1])
        o.T.append(np.asarray(T)[:, ::-1])
        o.M.append(M)
    return o


def bellows(s, c, axis, r0, r1, L, n, mat):
    """蛇腹。c = 始まりの点"""
    p = [(0, 0), (r0, 0)]
    for i in range(n):
        p += [(r1, L * (i + .5) / n), (r0, L * (i + 1) / n)]
    lathe(s, c, axis, p + [(0, L)], mat, 20)


def prism(s, pts, y0, y1, mat):
    """x-z の多角形を y 方向に伸ばした板"""
    p = np.asarray(pts, float)
    A = np.stack([p[:, 0], p[:, 0] * 0 + y0, p[:, 1]], 1)
    B = A + [0, y1 - y0, 0]
    s.polygon(A, [0, -1, 0], None, mat)
    s.polygon(B, [0, 1, 0], None, mat)
    c = A.mean(0)
    for i in range(len(p)):
        j = (i + 1) % len(p)
        n = np.array([p[j, 1] - p[i, 1], 0, -(p[j, 0] - p[i, 0])])
        n = n / max(np.linalg.norm(n), 1e-9)
        n = n * (np.sign(n @ (.5 * (A[i] + A[j]) - c)) or 1)
        s.quads(A[[i, j]], B[[i, j]], n, None, mat)


def axle_side():
    """+x の車軸の、左側（+y）の軸箱まわり。原点は台車の中心"""
    s = Soup()
    a, r = S.WHEELBASE / 2, S.WHEEL_R
    c = np.array([a, 0, r])
    at = lambda x, y, z: np.array([a + x, y, z])
    # 軸箱: 丸い箱と、八角形のふた
    lathe(s, c + [0, .86, 0], [0, 1, 0], [(0, 0), (.150, 0), (.150, .235), (.138, .262), (0, .262)], "bogie", 32)
    th = np.radians(22.5 + 45 * np.arange(8))
    prism(s, np.stack([a + .163 * np.cos(th), r + .163 * np.sin(th)], 1), Y_FACE - .010, Y_FACE + .022, "axle_cap")
    for t in np.radians(45 * np.arange(8)):
        disc(s, c + [.132 * np.cos(t), Y_FACE + .022, .132 * np.sin(t)], [0, 1, 0], .0135, "steel_dark", 6, .012)
    disc(s, c + [0, Y_FACE + .022, 0], [0, 1, 0], .016, "steel_dark", 6, .014)
    for g in (-1, 1):                                          # 横の張り出し（検知器の座）
        box(s, at(.182 * g, 1.075, r + .055), EYE, (.030, .045, .040), "bogie", .006)
        disc(s, at(.182 * g, 1.120, r + .055), [0, 1, 0], .013, "steel_dark", 6, .010)
    # 上の吊り板（穴あき）と、その座
    prism(s, [(a - .078, .600), (a + .078, .600), (a + .070, .700), (a + .062, .830), (a + .040, .858), (a - .040, .858), (a - .062, .830), (a - .070, .700)], Y_FACE - .012, Y_FACE + .004, "bogie_frame")
    prism(s, [(a - .036, .742), (a + .036, .742), (a + .036, .806), (a - .036, .806)], Y_FACE + .0042, Y_FACE + .0050, "gap")
    for g in (-.045, .045):
        disc(s, at(g, Y_FACE + .004, .640), [0, 1, 0], .019, "steel_dark", 6, .016)
    box(s, at(0, 1.02, .625), EYE, (.115, .095, .030), "bogie", .008)
    # 軸ばね（軸の外側）: 受け、蛇腹、上の座
    box(s, at(.170, .98, .548), EYE, (.085, .075, .018), "bogie", .006)
    bellows(s, at(.195, 1.02, .566), UP, .050, .060, .164, 7, "bellows")
    lathe(s, at(.195, 1.02, .730), UP, [(0, 0), (.064, 0), (.064, .030), (.052, .040), (.052, .110), (0, .110)], "bogie_frame", 20)
    # 支持板 2 枚: 軸箱側のゴムの受けと、内側の受け
    box(s, at(-.268, 1.03, .522), EYE, (.085, .065, .044), "bogie", .008)
    box(s, at(-.268, 1.03, .522), EYE, (.060, .069, .026), "rubber", .006)
    for z in (.575, .470):
        box(s, at(-.545, 1.03, z), EYE, (.300, .055, .0055), "alu", .001)
        for x in (-.268, -.800):
            disc(s, at(x, 1.03, z + (.0055 if z > .5 else -.0055)), UP if z > .5 else -UP, .017, "steel_dark", 6, .016)
    box(s, at(-.810, 1.03, .522), EYE, (.085, .070, .064), "bogie_frame", .010)
    box(s, at(-.810, .96, .610), EYE, (.060, .060, .060), "bogie_frame", .008)
    # 裾の側の足（排障用の腕の座）と、軸箱の下の線
    box(s, at(.225, 1.03, .285), EYE, (.050, .045, .050), "bogie", .006)
    box(s, at(.060, 1.05, .262), EYE, (.170, .030, .012), "bogie", .004)
    tube(s, [at(-.150, 1.13, .40), at(-.06, 1.175, .285), at(.10, 1.175, .270), at(.22, 1.17, .300), at(.31, 1.14, .52), at(.30, 1.10, .84)], .0125, "conduit", 7)
    tube(s, [at(-.115, 1.14, .52), at(-.23, 1.13, .60), at(-.245, 1.10, .80)], .010, "conduit", 7)
    return s


def yaw_side():
    """左側のヨーダンパ。台車の中心の受けから、車体の中央側（-x）の白い受けへ"""
    s = Soup()
    y = Y_YAW
    # 台車枠の受け
    prism(s, [(-.118, .555), (.122, .555), (.122, .735), (-.118, .735)], 1.105, 1.130, "bogie_frame")
    for x in (-.092, .096):
        for z in (.585, .705):
            disc(s, (x, 1.130, z), [0, 1, 0], .015, "steel_dark", 6, .012)
    box(s, (.005, 1.20, .645), EYE, (.048, .075, .070), "bracket_white", .008)
    for g in (-1, 1):
        prism(s, [(-.045, .700), (.055, .700), (.055, .600), (.045, .432), (-.050, .432), (-.050, .56)], y + g * .046 - .008, y + g * .046 + .008, "bracket_white")
    box(s, (.005, .5 * (1.27 + y + .05), .690), EYE, (.050, .5 * (y + .05 - 1.27), .014), "bracket_white", .003)
    a, b = np.array([-.050, y, .468]), np.array([-.722, y, .402])
    u = (b - a) / np.linalg.norm(b - a)
    L = np.linalg.norm(b - a)
    for c in (a, b):                                          # 目玉
        lathe(s, c - [0, .034, 0], [0, 1, 0], [(0, 0), (.047, 0), (.047, .068), (0, .068)], "damper", 24)
        lathe(s, c - [0, .062, 0], [0, 1, 0], [(0, 0), (.018, 0), (.018, .124), (0, .124)], "steel_dark", 12)
    lathe(s, a, u, [(0, .03), (.046, .03), (.050, .05), (.050, .165), (0, .165)], "damper", 24)
    bellows(s, a + u * .165, u, .068, .100, .268, 9, "bellows")
    lathe(s, a, u, [(0, .433), (.055, .433), (.055, L - .045), (.040, L - .025), (0, L - .025)], "damper", 24)
    k = a + u * .520                                           # 上に立つ油の筒
    lathe(s, k, UP, [(0, .02), (.042, .02), (.042, .150), (.052, .156), (.052, .180), (0, .180)], "damper", 20)
    # 車体の側の白い受け: 上は広い箱、下は二又
    prism(s, [(-1.010, 1.070), (-.360, 1.070), (-.400, .930), (-.482, .722), (-.950, .722), (-.955, .900)], y - .055, y + .055, "bracket_white")
    prism(s, [(-.705, .755), (-.560, .755), (-.560, .905), (-.705, .905)], y + .0552, y + .0558, "gap")
    for g in (-1, 1):
        prism(s, [(-.950, .722), (-.540, .722), (-.545, .700), (-.655, .620), (-.700, .500), (-.700, .345), (-.838, .345), (-.838, .520), (-.900, .640)], y + g * .046 - .008, y + g * .046 + .008, "bracket_white")
    prism(s, [(-.815, .626), (-.735, .626), (-.735, .660), (-.815, .660)], y + .0542, y + .0550, "gap")
    # 枠の上のコックと札
    tube(s, [(.80, 1.12, .815), (.80, 1.12, .845), (1.06, 1.12, .845), (1.06, 1.12, .815)], .012, "bogie", 8)
    box(s, (.93, 1.135, .838), EYE, (.055, .008, .014), "alu", .002)
    box(s, (.86, 1.128, .885), EYE, (.055, .003, .013), "alu", .001)
    # 高さ調整棒とホース
    tube(s, [(.578, 1.13, 1.07), (.578, 1.13, .52)], .009, "steel_dark", 6)
    tube(s, [(-.70, 1.36, .40), (-.74, 1.37, .27), (-.90, 1.30, .23), (-1.05, 1.20, .27)], .011, "conduit", 7)
    return s


def side():
    """左右・前後の側面部品をまとめた soup"""
    q = axle_side()
    h = Soup().merge(q).merge(turned(q)).merge(yaw_side())
    return h.merge(h.mirrored())


def templates(coll, M):
    """{(電動か, 先頭台車か): (枠のメッシュ, 輪軸のメッシュ)}。原点は台車の中心・レール上面"""
    car = _b._Car(coll, M)
    P = HB.params(gauge=S.GAUGE, wheel_r=S.WHEEL_R, wheelbase=S.WHEELBASE, axle_discs=(0.0,), journal_y=Y_BOX, frame_y=Y_BOX, frame_half=1.50, frame_w=.20,
                  end_bottom=.740, end_top=.930, mid_bottom=.540, mid_top=.800, spring_h=.13, yaw_y=1.115, yaw_z=.645, airspring_y=.90)
    drop = ("AxleBox", "YawDamper", "EarthDevice")             # E1 系の部品に置き換えるもの
    out, wheels = {}, {}
    for powered, atc in ((False, True), (False, False), (True, False)):
        kind = KIND[powered]
        fr = HB.build(car, "T_" + kind, parts.at((0, 0, 0), 0), P, {}, powered=powered, atc=atc, kind=kind, body_z=1.13)
        obs = [fr] + list(fr.children_recursive)
        ws = [o for o in obs if "Wheelset" in o.name]
        rest = [o for o in obs if o not in ws]
        if powered not in wheels:
            _b.thin(ws[0], .45)
            wheels[powered] = ws[0].data
            wheels[powered].name = "Wheelset_" + kind
        for o in rest:
            o.data = o.data.copy()
            w = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = w
        gone = [o for o in rest if any(k in o.name for k in drop)]
        rest = [o for o in rest if o not in gone]
        j = bl.join(rest, "Bogie_" + kind)
        j.data.transform(j.matrix_world)
        j.matrix_world = parts.at((0, 0, 0), 0)
        _b.thin(j, .40)
        j = bl.join([j, side().to_object("side", coll, M)], "Bogie_" + kind)
        j.data.name = "Bogie_" + kind + ("_ATC" if atc else "")
        out[powered, atc] = (j.data, wheels[powered])
        for o in [j] + ws + gone:
            bpy.data.objects.remove(o)
    return out


def place(T, coll, name):
    """選ばれている車両の台車を置く"""
    out = []
    pw = S.CAR["power"]
    for i, (d, rot) in enumerate(zip(S.BOGIE_D, (0, 180))):
        fm, wm = T[pw, S.HEAD and i == 0]
        fr = bpy.data.objects.new(f"{name}_Bogie{i + 1}", fm)
        coll.objects.link(fr)
        fr.matrix_world = parts.at((S.X_TIP - d, 0, 0), rot)
        fr["bogie_type"] = KIND[pw]
        out.append(fr)
        for k, x in enumerate((S.WHEELBASE / 2, -S.WHEELBASE / 2)):
            w = bpy.data.objects.new(f"{name}_Wheelset{2 * i + k + 1}", wm)
            coll.objects.link(w)
            w.parent = fr
            w.matrix_local = parts.at((x, 0, S.WHEEL_R), 0)
            out.append(w)
    return out
