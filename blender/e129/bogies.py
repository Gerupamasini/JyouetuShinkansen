"""台車 DT71（動力）と TR255（付随）: 軸はり式軸箱支持の、ボルスタレス空気ばね台車。写真から読んだ形を numpy で組む。

1 台車の座標: 中心が原点、+X が車端の側、Z = 0 がレール上面。
"""
import math

import numpy as np

import spec as S
from lib import bl, parts
from lib.parts.wheelset import wheelset
from lib.shapes import EYE, box, disc, lathe, tube
from lib.soup import Soup, round_corners, unit

YF = .985                                                  # 側ばりの中心
A = S.WHEELBASE / 2


def plate(s, prof, y0, y1, mat):
    """(x, z) の輪郭を y0〜y1 の厚みにした板"""
    p = np.asarray(prof, float)
    P = lambda y: np.stack([p[:, 0], np.full(len(p), y), p[:, 1]], 1)
    t = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0))
    ar = np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])
    n = np.stack([t[:, 1], 0 * t[:, 0], -t[:, 0]], 1) * (1 if ar > 0 else -1)
    s.quads(P(y0), P(y1), n, None, mat, True)
    s.polygon(P(y0), [0, -1, 0], None, mat)
    s.polygon(P(y1), [0, 1, 0], None, mat)


def coil(s, c, r, z0, z1, wire, turns, mat="spring", seg=14, tube_seg=6):
    """コイルばね"""
    n = int(turns * seg)
    a = np.linspace(0, 2 * math.pi * turns, n + 1)
    z = np.linspace(z0 + wire, z1 - wire, n + 1)
    tube(s, np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a), z], 1), wire, mat, tube_seg)


def frame(kind, lite=False):
    s = Soup()
    m, r = "bogie", S.WHEEL_R[kind]
    b = lambda v: 0 if lite else v
    q = 1 if lite else 4
    # 側ばり: 中央が低くたれ、両端が軸ばねの上へ上がる溶接の箱
    top = [(-1.36, .820), (-.92, .845), (-.62, .790), (-.36, .690), (.36, .690), (.62, .790), (.92, .845), (1.36, .820)]
    bot = [(1.36, .735), (1.18, .715), (.88, .690), (.62, .575), (.40, .470), (-.40, .470), (-.62, .575), (-.88, .690), (-1.18, .715), (-1.36, .735)]
    o = round_corners(top + bot, .05, q)
    plate(s, o, YF - .080, YF + .080, m)
    if not lite:                                           # 上下の縁の溶接の耳
        for ln in (top, bot[::-1]):
            p = np.array(ln)
            for (x0, z0), (x1, z1) in zip(p[:-1], p[1:]):
                L = math.hypot(x1 - x0, z1 - z0)
                ax = np.array([[(x1 - x0) / L, 0, (z1 - z0) / L], [0, 1, 0], [-(z1 - z0) / L, 0, (x1 - x0) / L]])
                box(s, ((x0 + x1) / 2, YF, (z0 + z1) / 2), ax, (L / 2 + .004, .096, .007), m, .002)
        for x in (-1.02, 1.02):                            # 吊り上げの耳と、縁の補強
            box(s, (x, YF + .086, .775), EYE, (.045, .010, .040), m, .004)
            disc(s, (x, YF + .096, .775), [0, 1, 0], .020, "gap", 10, .001)
    for x in (-.27, .27):                                  # 横ばり（丸管 2 本）
        lathe(s, (x, 0, .600), [0, 1, 0], [(.082, 0), (.082, YF)], m, 10 if lite else 22)
    box(s, (0, .52, .660), EYE, (.36, .12, .035), m, b(.010))
    # 空気ばね: 側ばりのくぼみに載る。黒いゴムと上下の皿
    lathe(s, (0, YF - .02, .700), [0, 0, 1], [(.235, 0), (.250, .012), (.250, .045), (.205, .055), (.215, .075), (.262, .100), (.276, .140), (.266, .185), (.232, .212), (.250, .222), (.290, .230), (.290, .262), (.20, .275), (.20, .30)], "airspring", 14 if lite else 32)
    lathe(s, (0, YF - .02, .930), [0, 0, 1], [(.294, 0), (.294, .030)], m, 14 if lite else 32)
    # 軸箱と軸はり: 丸いふた、上に軸ばね、腕は台車の中央へ伸びてゴムの軸で側ばりにつながる
    for sg in (-1, 1):
        x = sg * A
        px, pz = sg * .52, .455                             # 腕の付け根
        c = np.array([x, YF, r])
        arm = [(x + sg * .150, r - .085), (x + sg * .150, r + .070), (x + sg * .100, r + .135), (x - sg * .125, r + .135), (x - sg * .20, r + .075), (px + sg * .07, pz + .060), (px - sg * .02, pz + .066), (px - sg * .075, pz), (px - sg * .02, pz - .066), (px + sg * .07, pz - .060), (x - sg * .18, r - .115), (x - sg * .10, r - .150), (x + sg * .095, r - .150)]
        plate(s, round_corners(arm, .035, q), YF - .095, YF + .070, m)
        lathe(s, (px, YF - .11, pz), [0, 1, 0], [(0, 0), (.052, 0), (.052, .205), (.030, .215), (0, .215)], "steel_dark", 8 if lite else 18)
        box(s, (px, YF, pz + .085), EYE, (.045, .085, .070), m, b(.008))
        f = lambda y: c + [0, y, 0]
        lathe(s, f(.066), [0, 1, 0], [(.128, 0), (.128, .022), (.116, .032), (.088, .036), (.084, .052), (.040, .056), (0, .056)], m, 10 if lite else 28)
        if not lite:
            for k in range(6):
                a = math.radians(60 * k + 30)
                disc(s, f(.096) + [.104 * math.cos(a), 0, .104 * math.sin(a)], [0, 1, 0], .012, "bolt", 6, .010)
            disc(s, f(.120), [0, 1, 0], .026, "steel_dark", 12, .006)
            box(s, f(.075) + [0, 0, -.165], EYE, (.050, .020, .020), m, .004)
            tube(s, [f(.10) + [.03, 0, -.03], f(.13) + [sg * -.06, 0, -.06], f(.10) + [sg * -.16, 0, .02], (x - sg * .30, YF + .10, .70), (x - sg * .32, YF + .02, .86)], .010, "hose", 6)       # 速度検知などの線
        z0, z1 = r + .135, .735                             # 軸ばね
        if lite:
            lathe(s, (x, YF, z0), [0, 0, 1], [(.098, 0), (.098, z1 - z0)], "spring", 10)
        else:
            coil(s, (x, YF), .086, z0 + .008, z1, .018, 3.4, seg=16)
            lathe(s, (x, YF, z0), [0, 0, 1], [(.120, -.012), (.120, .012), (.040, .014), (.040, z1 - z0)], m, 20)
            lathe(s, (x, YF, z1), [0, 0, -1], [(.124, 0), (.124, .040), (.106, .046)], m, 20)
            d0 = np.array([x + sg * .205, YF + .03, r - .02])      # 軸ダンパ
            lathe(s, d0, [0, 0, 1], [(0, 0), (.026, 0), (.026, .20), (.032, .205), (.032, .33), (.014, .335), (.014, .39)], "damper", 12)
            box(s, d0 + [-sg * .045, 0, .02], EYE, (.060, .030, .014), m, .004)
            box(s, d0 + [-sg * .020, 0, .385], EYE, (.050, .032, .014), m, .004)
    # 側ばりの外の横長の円筒（補助の空気だめ）
    lathe(s, (-.62, YF + .180, .700), [1, 0, 0], [(0, 0), (.070, 0), (.092, .022), (.092, .390), (.070, .412), (0, .412)], "damper", 10 if lite else 24)
    if not lite:
        for x in (-.52, -.32):
            box(s, (x, YF + .100, .690), EYE, (.020, .060, .050), m, .004)
            disc(s, (x, YF + .272, .700), [0, 1, 0], .012, "steel_dark", 8, .008)
        tube(s, [(.20, YF + .10, .60), (.20, YF + .13, .70), (.21, YF + .13, .88), (.20, YF + .08, 1.0)], .010, "steel_dark", 6)       # 高さ調整棒
        lathe(s, (.36, .62, .74), unit([.16, -.98, .10]), [(0, 0), (.040, 0), (.040, .26), (.030, .27), (.030, .44), (0, .44)], "damper", 14)      # 左右動ダンパ
        tube(s, [(-1.30, YF - .10, .87), (-.70, YF - .10, .84), (-.45, YF - .10, .72), (.45, YF - .10, .72), (.70, YF - .10, .84), (1.30, YF - .10, .87)], .013, "conduit", 6)
        for x in (-.62, .55):
            tube(s, [(x, .84, .80), (x + .03, .93, .92), (x - .02, .97, 1.0)], .016, "hose", 6)
    # ブレーキ: 踏面を押すユニット（両形式）。付随台車は車軸のディスクも
    for sg in (-1, 1):
        x = sg * A
        xx = x - sg * (r + .030)
        th = np.radians(np.linspace(-22, 22, 7))
        r0, r1 = r + .006, r + .048
        arc = [(x - sg * r0 * math.cos(t), r - .02 + r0 * math.sin(t)) for t in th] + [(x - sg * r1 * math.cos(t), r - .02 + r1 * math.sin(t)) for t in th[::-1]]
        plate(s, arc, .545, .630, "brake_shoe")
        box(s, (xx - sg * .075, .588, r + .035), EYE, (.060, .060, .090), m, b(.014))
        if not lite:
            lathe(s, (xx - sg * .075, .588, r + .10), [0, 0, 1], [(.055, 0), (.055, .06), (.03, .075), (0, .075)], m, 14)
            box(s, (xx - sg * .020, .588, r + .03), EYE, (.020, .030, .110), "steel_dark", .005)
        if kind == "TR255" and not lite:
            for dy in (-.075, .075):
                box(s, (x - sg * .27, .29 + dy, .50), EYE, (.13, .014, .035), m, .006)
                box(s, (x - sg * .20, .29 + dy * .92, r + .02), EYE, (.05, .012, .10), "brake_shoe", .004)
            box(s, (x - sg * .41, .29, .56), EYE, (.09, .10, .075), m, .012)
        # 排障器と、軸箱のわきを下がる板（砂まき管・速度検知の台）
        xe = x + sg * .33
        if not lite:
            box(s, (xe, YF - .03, .56), EYE, (.012, .035, .25), m, .004)
            box(s, (xe - sg * .09, YF - .03, .56), EYE, (.012, .030, .22), m, .004)
            box(s, (xe - sg * .045, YF - .03, .36), EYE, (.055, .030, .012), m, .003)
            tube(s, [(x + sg * .52, .56, .62), (x + sg * .50, .56, .30), (x + sg * .47, .56, .10)], .017, "steel_dark", 8)
            box(s, (x + sg * .47, .56, .09), EYE, (.012, .050, .055), "steel_dark", .003)
        box(s, (sg * 1.42, YF / 2, .755), EYE, (.045, YF / 2, .050), m, b(.010))              # 端ばり
        if lite:
            box(s, (xe, YF - .03, .56), EYE, (.03, .035, .25), m)
    out = Soup().merge(s).merge(s.mirrored())
    # 中心ピンとけん引リンク
    lathe(out, (0, 0, .62), [0, 0, 1], [(.13, 0), (.13, .16), (.17, .17), (.17, .38)], m, 10 if lite else 20)
    tube(out, [(-.42, -.24, .56), (.42, -.24, .56)], .030, "steel_dark", 10)
    if kind == "DT71":                                      # MT75B 主電動機 2 台と歯車箱
        for sg in (-1, 1):
            x = sg * A
            c = np.array([x - sg * .415, -.03, .47])
            lathe(out, c - [0, .30, 0], [0, 1, 0], [(0, 0), (.17, 0), (.225, .04), (.225, .46), (.19, .50), (.19, .56), (.10, .60), (0, .60)], "motor", 12 if lite else 28)
            if not lite:
                box(out, c + [0, -.02, .20], EYE, (.10, .16, .05), "motor", .014)
                for k in range(16):                         # 胴のひれ
                    a = math.radians(22.5 * k)
                    box(out, c + [.228 * math.cos(a), -.04, .228 * math.sin(a)], np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]]), (.010, .19, .006), "motor")
                lathe(out, (x - sg * .415, .26, .47), [0, 1, 0], [(.10, 0), (.10, .06), (.05, .065), (.05, .13)], "steel_dark", 16)
            lathe(out, (x, .360, r), [0, 1, 0], [(0, 0), (.265, 0), (.295, .02), (.295, .10), (.265, .12), (0, .12)], "motor", 12 if lite else 26)
            lathe(out, (x - sg * .415, .360, .47), [0, 1, 0], [(0, 0), (.10, 0), (.12, .02), (.12, .10), (.10, .12), (0, .12)], "motor", 10 if lite else 20)
    return out


def templates(coll, M, lite=False):
    """{形式: (台車枠のメッシュ, 輪軸のメッシュ)}"""
    import bpy
    out = {}
    for kind, r in S.WHEEL_R.items():
        o = frame(kind, lite).to_object("Bogie_" + kind, coll, M)
        fm = o.data
        fm.name = "Bogie_" + kind
        fm.validate()
        bpy.data.objects.remove(o)
        p = wheelset(coll, M, S.GAUGE, r, axle_r=.080, journal_y=.955, journal_r=.055, journal_w=.12, axle_discs=() if kind == "DT71" or lite else (.29, -.29), seg=28 if lite else 64)
        w = bl.join(p, "Wheelset_" + kind)
        bl.shade(w, 35)
        w.data.name = "Wheelset_" + kind
        out[kind] = (fm, w.data)
        bpy.data.objects.remove(w)
    return out


def place(train, car, tpl):
    """前が TR255、後ろが DT71。後ろの台車は 180° 回して置く"""
    for i, (d, kind) in enumerate(zip(S.BOGIES, S.KIND)):
        fm, wm = tpl[kind]
        m = parts.at((10 - d, 0, 0), 180 * i)
        train.put(car, f"Bogie{i + 1}", fm, m)
        for j, x in enumerate((A, -A)):
            train.put(car, f"Wheelset{2 * i + j + 1}", wm, m @ parts.at((x, 0, S.WHEEL_R[kind]), 0))
