"""台車: DT201（全車が電動台車）。

鉄道博物館に展示されている DT201 の左右からの写真を見て、軸箱・支持板・前後の軸ばね（黒い蛇腹）・軸ダンパ・端の穴あきの腕・
弓形に上がった側ばり・枕ばりと丸い空気ばね・ボルスタアンカを作る。車輪径 910 mm、軸距 2,500 mm、ゲージは公表値で、
ほかの寸法はこの 3 つを物差しにした写真からの推定。輪軸・主電動機・歯車箱・ブレーキは、共通の新幹線台車部品を使う。
"""
import bpy
import numpy as np

import spec as S
from common import e2
from lib import bl, parts
from lib.parts import hsr_bogie as HB
from lib.shapes import EYE, UP, box, disc, lathe, tube
from lib.soup import Soup, rrect, unit

_b = e2("bogies")
KIND = "DT201"
A, R = S.WHEELBASE / 2, S.WHEEL_R
Y_BOX, W = 1.00, .125                                         # 側ばりの中心と半幅
Y_FACE = 1.165                                               # 軸箱の外の面
TOP = [(0, .735), (.30, .735), (.42, .765), (.53, .86), (.64, .955), (.76, 1.000), (.95, 1.000), (1.25, .985), (1.60, .965), (1.90, .945)]          # 側ばりの上と下の線 [写真]
LOW = [(1.93, .90), (1.85, .815), (1.55, .815), (1.25, .825), (.98, .835), (.86, .800), (.77, .720), (.71, .600), (.67, .470), (.62, .400), (.40, .400), (0, .440)]


def prism(s, pts, y0, y1, mat, smooth=False):
    """x-z の多角形を y 方向に伸ばした板"""
    p = np.asarray(pts, float)
    a = np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])
    F = np.stack([p[:, 0], p[:, 0] * 0 + y0, p[:, 1]], 1)
    B = F + [0, y1 - y0, 0]
    s.polygon(F, [0, -1, 0], None, mat)
    s.polygon(B, [0, 1, 0], None, mat)
    d = np.roll(p, -1, 0) - p
    n = unit(np.stack([d[:, 1], d[:, 0] * 0, -d[:, 0]], 1)) * np.sign(a)
    for i in range(len(p)):
        j = (i + 1) % len(p)
        nn = n[i] if not smooth else np.array([unit(n[i] + n[i - 1]), unit(n[i] + n[j])])
        s.quads(F[[i, j]], B[[i, j]], nn, None, mat)


def turned(s):
    """前後を入れ替えた写し (x → -x)"""
    o = Soup()
    for P, N, T, M in zip(s.P, s.N, s.T, s.M):
        o.P.append((np.asarray(P) * [-1, 1, 1])[:, ::-1])
        o.N.append((np.asarray(N) * [-1, 1, 1])[:, ::-1])
        o.T.append(np.asarray(T)[:, ::-1])
        o.M.append(M)
    return o


def bellows(s, c, r0, r1, h, n, mat="bellows"):
    p = [(r0, 0)]
    for i in range(n):
        p += [(r1, h * (i + .5) / n), (r0, h * (i + 1) / n)]
    lathe(s, c, UP, p, mat, 24)


def axle_side():
    """+x の車軸の、左側（+y）。原点は台車の中心"""
    s = Soup()
    at = lambda x, y, z: np.array([A + x, y, z])
    c = at(0, 0, R)
    # 軸箱: 張り出した丸い胴と、ボルトの並ぶ縁、黒いふた
    lathe(s, c + [0, .84, 0], [0, 1, 0], [(0, 0), (.165, 0), (.172, .02), (.172, .165), (.160, .180), (.138, .190), (.132, .290), (.116, .325), (.080, .325)], "bogie", 36)
    for t in np.radians(20 + 40 * np.arange(9)):
        disc(s, c + [.152 * np.cos(t), .84 + .180, .152 * np.sin(t)], [0, 1, 0], .0135, "bolt", 6, .014)
    disc(s, c + [0, Y_FACE, 0], [0, 1, 0], .082, "axle_cap", 28, .016, .006)
    tube(s, [c + [-.045, Y_FACE + .024, -.045], c + [0, Y_FACE + .030, .0], c + [.05, Y_FACE + .024, .060]], .005, "steel_dark", 6)
    disc(s, c + [-.065, Y_FACE - .03, -.125], [0, 1, 0], .020, "brass", 10, .012)
    # 軸箱から前後へ出た、ばねの受け
    for g in (-1, 1):
        box(s, at(.27 * g, .99, .405), EYE, (.150, .125, .020), "bogie", .008)
        prism(s, [(A + g * .10, .30), (A + g * .15, .30), (A + g * .40, .385), (A + g * .10, .385)], Y_BOX - .010, Y_BOX + .010, "bogie")
        lathe(s, at(.30 * g, .99, .425), UP, [(0, 0), (.128, 0), (.128, .030), (.112, .032)], "brass", 26)
        bellows(s, at(.30 * g, .99, .455), .104, .124, .290, 12)
        lathe(s, at(.30 * g, .99, .745), UP, [(.110, 0), (.130, .002), (.130, .030), (.114, .034), (.114, .080), (0, .080)], "bogie_frame", 26)
        lathe(s, at(.30 * g, .99, .742), UP, [(.131, .002), (.131, .018)], "brass", 26)
        # 支持板: 長い穴のある薄い板が、軸箱から端の腕と内側の足へ渡る
        x0, x1 = (.16, .74) if g > 0 else (.16, .62)
        box(s, at(g * .5 * (x0 + x1), .99, .372), EYE, (.5 * (x1 - x0), .085, .006), "bogie", .001)
        box(s, at(g * (.5 * (x0 + x1) + .06), .99, .3783), EYE, (.085, .012, .0006), "gap")
        x = x1 - .035
        for y in (.93, 1.05):
            lathe(s, at(g * x, y, .290), UP, [(0, 0), (.024, 0), (.024, .032), (.036, .034), (.036, .078), (.028, .080), (.028, .130), (.036, .132), (.036, .165), (0, .168)], "bogie", 12)
    # 端の腕: 側ばりの端から下がる、丸穴の 2 つある板
    o = [(.50, .820), (.66, .820), (.735, .760), (.770, .640), (.775, .300), (.640, .300), (.640, .420), (.600, .520), (.520, .600), (.480, .700)]
    for y in (.905, 1.075):
        prism(s, [(A + x, z) for x, z in o], y - .012, y + .012, "bogie_frame", True)
        for x, z, r in ((.645, .720, .038), (.695, .560, .026)):
            for v in (-1, 1):
                disc(s, at(x, y + v * .0122, z), [0, v, 0], r, "gap", 18, .0004)
    e = np.array([(A + x, z) for x, z in o[1:5]])
    s.quads(np.c_[e[:, 0], e[:, 0] * 0 + .905, e[:, 1]], np.c_[e[:, 0], e[:, 0] * 0 + 1.075, e[:, 1]], unit(np.array([(.5, 0, .9), (.8, 0, .6), (1, 0, .1), (1, 0, 0)])), None, "bogie_frame")
    box(s, at(.707, .99, .330), EYE, (.070, .100, .050), "bogie_frame", .010)
    for x in (.53, .62):
        disc(s, at(x, Y_BOX + W - .03, .815), -UP, .020, "bolt", 6, .020)
    # 軸ダンパ: 軸箱の上の耳から、側ばりの張り出しへ
    y = 1.160
    box(s, at(0, 1.075, .655), EYE, (.050, .050, .050), "bogie", .010)
    for g in (-1, 1):
        prism(s, [(A + g * .030, .580), (A + g * .056, .580), (A + g * .050, .730), (A + g * .030, .730)], 1.05, y + .045, "bogie")
    lathe(s, at(0, y, .655), UP, [(0, 0), (.042, 0), (.042, .120), (.052, .122), (.052, .135), (0, .135)], "bogie", 18)
    bellows(s, at(0, y, .790), .040, .056, .130, 8)
    lathe(s, at(0, y, .920), UP, [(.046, 0), (.046, .075), (0, .075)], "bogie", 18)
    prism(s, [(A - .085, .990), (A + .085, .990), (A + .085, 1.012), (A - .085, 1.012)], 1.02, y + .060, "bogie_frame")
    for g in (-1, 1):
        prism(s, [(A + g * .070, .860), (A + g * .085, .860), (A + g * .085, .990), (A + g * .070, .990)], 1.10, y + .050, "bogie_frame")
    lathe(s, at(0, y, 1.012), UP, [(.036, 0), (.036, .014), (.016, .016), (.016, .040), (0, .042)], "bolt", 10)
    # 排障の腕: 軸箱の下から外の端へ
    prism(s, [(A - .06, .300), (A + .10, .285), (A + .66, .205), (A + .74, .205), (A + .74, .275), (A + .55, .275), (A + .10, .335), (A - .06, .345)], .855, .880, "bogie")
    box(s, at(.700, .8675, .210), EYE, (.045, .060, .060), "under_dark", .006)
    # 配線
    tube(s, [at(.16, 1.13, .60), at(.185, 1.155, .68), at(.17, 1.15, .78), at(.20, 1.135, .86)], .012, "conduit", 8)
    tube(s, [at(.14, 1.12, .56), at(.10, 1.17, .66), at(.13, 1.16, .76), at(.24, 1.135, .84)], .010, "conduit", 8)
    box(s, at(.21, 1.130, .875), EYE, (.055, .010, .030), "bogie", .004)
    box(s, at(-.36, Y_BOX + W + .002, .915), EYE, (.060, .003, .045), "brass", .001)                      # 銘板
    return s


def frame_side():
    """側ばり（全長）と、枕ばりの端・空気ばね・ボルスタアンカ。左側"""
    s = Soup()
    spl = e2("body").spline
    t, l = spl(TOP, .05), spl(LOW, .05)
    o = np.vstack([t, l])
    o = o[np.r_[True, np.linalg.norm(np.diff(o, axis=0), axis=1) > 2e-3]]
    o = np.vstack([o, (o * [-1, 1])[::-1][1:-1]])
    prism(s, o, Y_BOX - W, Y_BOX + W, "bogie_frame", True)
    # 枕ばりの端と空気ばね
    box(s, (0, 1.02, .800), EYE, (.34, .30, .055), "bogie_frame", .016)
    for x in (-.17, .17):
        box(s, (x, 1.3205, .800), EYE, (.105, .0008, .034), "gap")
    box(s, (0, 1.325, .800), EYE, (.030, .012, .044), "bogie", .006)
    lathe(s, (0, 1.03, .855), UP, [(0, 0), (.350, 0), (.366, .014), (.366, .165), (.352, .185), (.330, .190), (0, .194)], "airspring", 44)
    lathe(s, (0, 1.03, .858), UP, [(.372, 0), (.372, .012)], "bogie_frame", 44)
    # ボルスタアンカ: 枕ばりの端の下から、車体の中央側（-x）へ
    y = 1.275
    a, b = np.array([.16, y, .625]), np.array([-.74, y, .585])
    u = unit(b - a)
    box(s, (.16, y - .02, .700), EYE, (.085, .060, .060), "bogie_frame", .012)
    for p in (a, b):
        lathe(s, p - [0, .048, 0], [0, 1, 0], [(0, 0), (.070, 0), (.070, .096), (0, .096)], "bogie", 26)
        disc(s, p + [0, .048, 0], [0, 1, 0], .050, "rubber", 20, .002)
        disc(s, p + [0, .050, 0], [0, 1, 0], .026, "brass", 6, .016)
    tube(s, [a + u * .06, b - u * .06], .034, "bogie", 14)
    prism(s, [(-.84, 1.06), (-.60, 1.06), (-.67, .62), (-.70, .53), (-.78, .53), (-.81, .62)], y - .085, y - .056, "bogie_frame")      # 車体の側の受け [推]
    return s


def middle():
    """横ばり、枕ばり、中心ピン、高さ調整棒 [推]"""
    s = Soup()
    for x in (-.36, .36):
        box(s, (x, 0, .60), EYE, (.085, .90, .105), "bogie_frame", .015)
    box(s, (0, 0, .800), EYE, (.30, .80, .055), "bogie_frame", .014)
    lathe(s, (0, 0, .42), UP, [(0, 0), (.11, 0), (.11, .30), (.16, .34), (.16, .68), (0, .68)], "bogie", 24)
    for g in (-1, 1):
        tube(s, [(.33 * g, .66 * g, .52), (.33 * g, -.10 * g, .50)], .032, "damper", 12)
        box(s, (1.94 * g, 0, .860), EYE, (.045, .90, .060), "bogie_frame", .012)                         # 端ばり
        for y in (-.42, .42):                                                                        # 側ばりから主電動機を吊る腕
            box(s, (.72 * g, y, .70), EYE, (.30, .035, .045), "bogie_frame", .008)
    return s


def side():
    q = axle_side()
    h = Soup().merge(q).merge(turned(q)).merge(frame_side())
    o = h.mirrored()
    return h.merge(o).merge(middle())


def templates(coll, M):
    """{先頭台車か: (枠のメッシュ, 輪軸のメッシュ)}。原点は台車の中心・レール上面"""
    car = _b._Car(coll, M)
    P = HB.params(gauge=S.GAUGE, wheel_r=R, wheelbase=S.WHEELBASE, journal_y=Y_BOX, frame_y=Y_BOX)
    drop = ("AxleBox", "YawDamper", "EarthDevice", "AirSpring", "LateralDamper", "CentrePin")
    out, wheel, mine = {}, None, None
    for atc in (True, False):
        fr = HB.build(car, "T_" + KIND, parts.at((0, 0, 0), 0), P, {}, powered=True, atc=atc, kind=KIND, body_z=1.05)
        obs = [fr] + list(fr.children_recursive)
        ws = [o for o in obs if "Wheelset" in o.name]
        rest = [o for o in obs if o not in ws]
        if wheel is None:
            _b.thin(ws[0], .45)
            wheel = ws[0].data
            wheel.name = "Wheelset_" + KIND
        for o in rest:
            o.data = o.data.copy()
            w = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = w
        gone = [o for o in rest if o is fr or any(k in o.name for k in drop)]                     # DT201 の形に置き換えるもの
        j = bl.join([o for o in rest if o not in gone], "Bogie_" + KIND)
        j.data.transform(j.matrix_world)
        j.matrix_world = parts.at((0, 0, 0), 0)
        _b.thin(j, .42)
        mine = mine or side()
        j = bl.join([j, mine.to_object("side", coll, M)], "Bogie_" + KIND)
        j.data.name = "Bogie_" + KIND + ("_ATC" if atc else "")
        out[atc] = (j.data, wheel)
        for o in [j] + ws + gone:
            bpy.data.objects.remove(o)
    return out


def place(T, coll, name):
    """選ばれている車両の台車を置く（車両自身の座標）"""
    out = []
    for i, (d, rot) in enumerate(zip(S.BOGIE_D, (0, 180))):
        fm, wm = T[bool(S.HEAD and i == 0)]
        fr = bpy.data.objects.new(f"{name}_Bogie{i + 1}", fm)
        coll.objects.link(fr)
        fr.matrix_world = parts.at((S.X_TIP - d, 0, 0), rot)
        fr["bogie_type"] = KIND
        out.append(fr)
        for k, x in enumerate((A, -A)):
            w = bpy.data.objects.new(f"{name}_Wheelset{2 * i + k + 1}", wm)
            coll.objects.link(w)
            w.parent = fr
            w.matrix_local = parts.at((x, 0, R), 0)
            out.append(w)
    return out


_ = rrect
