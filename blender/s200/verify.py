"""200 系の 2 種類の編成の検証（numpy / scipy だけ。bpy は使わない）。GLB の読み方は E4 系 (../e4/verify.py) と同じ。

  python3 blender/s200/verify.py            全部（組ごとに同時に実行する）
  python3 blender/s200/verify.py glb | size | side | marks | skin | inside | lights | light | photo      1 組だけ

glb     書き出した GLB: 数値の異常、法線の長さ、裏返った面の割合
size    寸法: 公表値との差、車両どうしの重なり、座席の数と定員（2 編成とも）
side    窓と扉のガラスが、左右とも決めた位置にあるか
marks   標記: 車番・号車札などの色の付いた所が、窓・扉の窓・吸い込み口に重なっていないか
skin    外板: GLB の塗装面が、写真計測で決めた曲面 (hull.py) からどれだけ離れているか
inside  室内: 内装と座席が、外板の外や台車の空間へはみ出していないか
lights  灯: 点け方の切り替えごとに、どの端が前照灯・尾灯・消灯になるか。灯が外板の内側に収まり、目印が灯の中心にあるか
light   軽量版: 先頭の塗装面が、詳細版と同じ曲面に乗っているか
photo   写真: 曲面・カメラと、写真で読み取った点との差（photo.py）
問題があれば終了コード 1 を返す。
"""
import importlib.util
import json
import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import common       # noqa: E402
import hull         # noqa: E402
import photo        # noqa: E402
import spec as S    # noqa: E402

_s = importlib.util.spec_from_file_location("e4_verify", os.path.join(os.path.dirname(HERE), "e4", "verify.py"))
V = importlib.util.module_from_spec(_s)
_s.loader.exec_module(V)
V.CAR = r"Car(\d+)_2\d\d_.*"
move, row = V.move, V.row
ROOT = common.ROOT
PAINT = {"f3": ("cream", "green14"), "k43": ("white", "blue", "line")}
path = lambda v, lod="": os.path.join(common.OUT, "game", f"s200_{v}{lod}.glb")
END_D = hull.END + 1.0                          # 断面が一定になった所


class Glb(V.Glb):
    def mesh(self, k):
        """[(材質名, 頂点, 三角形)]。材質名は頭の S200_ を除いたもの"""
        if k not in self.cache:
            super().mesh(k)
            self.cache[k] = [(a[2:], P, I) for a, P, I in self.cache[k]]
        return self.cache[k]


def check_size(v):
    g = Glb(path(v))
    cars, fail, n = g.cars(), 0, len(S.CARS[v])
    x = {no: g.at[no][0, 3] for no in cars}
    half = {no: (S.HEAD_LEN if no in (1, n) else S.CAR_LEN) / 2 for no in cars}
    print(f" {S.VARIANTS[v]['name']}")
    fail += row("車両の数", n, len(cars), 0, "両")
    fail += row("編成の長さ（連結面間）", 1000 * (2 * S.HEAD_LEN + (n - 2) * S.CAR_LEN), 1000 * (x[n] + half[n] - x[1] + half[1]), 2)
    fail += row("車両の間のすき間", 0, 1000 * max(abs((x[i + 1] - half[i + 1]) - (x[i] + half[i])) for i in range(1, n)), 1)
    top, wide, over, bogie, axle, rail, tip, low = 0, 0, 0, [], [], 9, [], 9
    total, wrong = 0, 0
    for no, ps in sorted(cars.items()):
        seats = 0
        for name, m, k in ps:
            P = np.concatenate([move(m, p) for _a, p, _i in g.mesh(k)])
            if name.endswith("_Body"):
                Q = np.concatenate([move(m, p) for a, p, _i in g.mesh(k) if a in (*PAINT[v], "roof", "roof_pale")])
                main = Q[S.X_TIP - Q[:, 0] > 0]
                wide = max(wide, 2 * np.abs(main[:, 1]).max())
                top = max(top, Q[np.abs(Q[:, 0]) < 1, 2].max())
                if no in (1, n):
                    tip.append(P[:, 0].max())
                    low = min(low, P[:, 2].min())
            if "EndGear" not in name:
                over = max(over, np.abs(P[:, 0]).max() - half[no])
            if "_Wheelset" in name:
                axle.append((g.at[no] @ m)[0, 3])
                rail = min(rail, P[:, 2].min())
            if "_Bogie" in name:
                bogie.append(m[0, 3])
            if "_Seats_" in name:
                seats += sum(int(q[0]) for q in g.j["meshes"][k]["name"].split("_")[2:4])
        want = S.CARS[v][no]["seats"]
        total, wrong = total + seats, wrong + (seats != want)
        print(f"  {no:2d} 号車 {S.CARS[v][no]['form']:9s} 座席 {seats:3d}" + ("" if seats == want else f"  定員 {want} と違う"))
    fail += row("先頭車の先端", 1000 * S.HEAD_LEN / 2, 1000 * min(tip), 3)
    fail += row("全幅", 3380, 1000 * wide, 12) + row("屋根の高さ", 1000 * S.HEIGHT, 1000 * top, 12)
    fail += row("車輪の下端（つばの先）", -30, 1000 * rail, 3)
    fail += row("排雪器の鋼の板の下端", 120, 1000 * low, 3)
    fail += row("連結面から出る部品", 0, 1000 * max(over, 0), .1)
    b = np.array(bogie).reshape(n, 2)
    fail += row("台車中心間", 17500, 1000 * np.abs(b[:, 0] - b[:, 1]).max(), 1)
    a = np.sort(axle)
    fail += row("車軸の数", 4 * n, len(a), 0, "本") + row("軸距", 2500, 1000 * (a[1::2] - a[::2]).max(), 1)
    return fail + wrong + row("編成の座席の数", sum(c["seats"] for c in S.CARS[v].values()), total, 0, "席")


def check_side(v):
    """窓と扉の窓: 左右とも、決めた四角いっぱいのガラスがあること。ほかの所に側面のガラスがないこと"""
    g, bad, n = Glb(path(v)), [], 0
    for no, ps in sorted(g.cars().items()):
        S.use(no, v)
        G = np.concatenate([move(m, P)[I].mean(1) for name, m, k in ps if name.endswith("_Glass") for a, P, I in g.mesh(k) if a == "glass_side"])
        for sg, side in ((1, "L"), (-1, "R")):
            q = G[G[:, 1] * sg > .5] * [-1, 1, 1] + [S.X_TIP, 0, 0]
            box = [(*w[:4], "窓") for w in S.SIDES[side]["windows"]] + [(*w["win"][:4], "扉の窓") for w in S.STYLE["doors"]] + [(*w["box"][:4], "小窓") for w in S.SIDES[side]["small"]]
            box += [(*S.CREW_WIN[:4], "乗務員扉の窓")] if S.HEAD else []
            used = np.zeros(len(q), bool)
            for x0, x1, z0, z1, what in box:
                k = (q[:, 0] > x0 - .03) & (q[:, 0] < x1 + .03) & (q[:, 2] > z0 - .03) & (q[:, 2] < z1 + .03)
                used |= k
                n += 1
                if not k.any() or q[k, 0].min() > x0 + .30 or q[k, 0].max() < x1 - .30:
                    bad.append(f"{no} 号車 {side} 側 {what} {x0:.2f}〜{x1:.2f} がない")
            if (~used).any():
                bad.append(f"{no} 号車 {side} 側 d = {q[~used, 0].min():.2f}〜{q[~used, 0].max():.2f} に余分なガラス")
    print(f"  {v}: {n} か所を調べた。違い {len(bad)} 件", *bad, sep="\n    " if bad else "  ")
    return bool(bad)


def check_marks(v):
    from PIL import Image
    A = np.asarray(Image.open(os.path.join(common.TEX, f"s200_{v}_mark.png")).getchannel("A"))
    w = np.array([(i, j, 24 - i - j) for i in range(25) for j in range(25 - i)]) / 24
    g, bad, n = Glb(path(v)), [], 0
    for no, ps in sorted(g.cars().items()):
        S.use(no, v)
        for name, m, k in ps:
            if not name.endswith("_Decals"):
                continue
            q = g.j["meshes"][k]["primitives"][0]
            I = g.acc(q["indices"]).astype(int).reshape(-1, 3)
            P = (w @ move(m, g.mesh(k)[0][1])[I]).reshape(-1, 3)
            uv = (w @ g.acc(q["attributes"]["TEXCOORD_0"]).astype(float)[I]).reshape(-1, 2)            # glTF の v は下向き
            on = A[np.clip((uv[:, 1] * A.shape[0]).astype(int), 0, A.shape[0] - 1), np.clip((uv[:, 0] * A.shape[1]).astype(int), 0, A.shape[1] - 1)] > 100
            n += int(on.sum())
            d, y, z = S.X_TIP - P[on, 0], P[on, 1], P[on, 2]
            for sg, side in ((1, "L"), (-1, "R")):
                box = [(*b[:4], "窓") for b in S.SIDES[side]["windows"]] + [(*b["win"][:4], "扉の窓") for b in S.STYLE["doors"]] + [(*b, *S.LOUVRE_Z, "吸い込み口") for b in S.SIDES[side]["lou"]]
                for x0, x1, z0, z1, what in box:
                    c = (y * sg > .5) & (d > x0) & (d < x1) & (z > z0) & (z < z1)
                    if c.any():
                        bad.append(f"{no} 号車 {side} 側 {what} {x0:.2f}〜{x1:.2f} に標記が {int(c.sum())} 点重なる")
    print(f"  {v}: 標記の点 {n} を調べた。重なり {len(bad)} 件", *bad, sep="\n    " if bad else "  ")
    return bool(bad)


def fitted(side):
    """外板に部品が重なっている所 [(d0, d1, z0, z1)]: 扉、吸い込み口、ふた、羽根、雨どい、スカートと排雪器、警笛"""
    r = [(b["box"][0] - .12, b["box"][1] + .12, b["box"][2] - .12, b["box"][3] + .12) for b in S.STYLE["doors"]]
    r += [(a - .06, b + .06, S.LOUVRE_Z[0] - .06, S.LOUVRE_Z[1] + .06) for a, b in S.SIDES[side]["lou"]] + [(a - .05, b + .05, .30, 1.0) for a, b in S.SIDES[side]["louvers"]]
    r += [(0, 30, S.ROOF_LINE - .01, S.ROOF_Z + .02)]
    if S.HEAD:
        a, b, z0, z1, _ = S.HORN["plate"]
        r += [(S.CREW_SLOT[0] - .08, S.CREW_SLOT[1] + .08, 1.0, 3.25), (0, 1.75, 0, .99), (a, b, z0, z1), (0, .36, 1.38, 1.84)]
    return r


def skin_error(g, v, no, ps, lo, hi):
    """塗装面の三角形の重心と曲面との距離 [mm] と面積"""
    h, out = hull.load(), []
    for name, m, k in ps:
        for a, P, I in g.mesh(k) if name.endswith("_Body") else ():
            if a not in PAINT[v]:
                continue
            T = move(m, P)[I]
            c, w = T.mean(1), np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
            d = S.X_TIP - c[:, 0]
            for sg, side in ((1, "L"), (-1, "R")):
                q = (d > max(lo, .02)) & (d < hi) & (c[:, 2] > .32) & (c[:, 1] * sg >= 0)
                for d0, d1, z0, z1 in fitted(side):
                    q &= ~((d > d0) & (d < d1) & (c[:, 2] > z0) & (c[:, 2] < z1))
                out.append(np.stack([np.abs(h.inside(d[q] if S.HEAD else np.full(q.sum(), END_D), np.abs(c[q, 1]), c[q, 2])) * 1000, w[q]], 1))
    return np.concatenate(out).T


def report(name, e, w, lim, part):
    on = e < 8
    o = np.argsort(e[on])
    p99 = e[on][o][np.searchsorted(np.cumsum(w[on][o]) / w[on].sum(), .99)]
    share = w[on].sum() / w.sum()
    bad = p99 > lim or share < part
    print(f"  {name}: 塗装面の {share * 100:5.1f} % が外板の面、その 99 % が曲面から {p99:.2f} mm 以内" + ("  ← 大きい" if bad else ""))
    return bad


def check_skin(v, lod="", lim=2.0):
    g, fail = Glb(path(v, lod)), 0
    for no, ps in sorted(g.cars().items()):
        S.use(no, v)
        for what, lo, hi in (("先頭 8 m", 0, 8), ("8 m より後ろ", 8, S.D_END - .05)) if S.HEAD else (("全長", S.D0 + .05, S.D_END - .05),):
            # 先頭部は、窓枠の折り返し・点検ふたの盛り上がり・裾の折り返しも塗装面に入るので、少しゆるく見る
            fail += report(f"{v}{lod} {no:2d} 号車 {what}", *skin_error(g, v, no, ps, lo, hi), max(lim, 3.5) if hi == 8 else lim, .95)
    return fail


def check_inside(v):
    """内装と座席の三角形を細かく刻んだ点が、外板の内側で、台車の空間の外にあるか"""
    g, fail, fine, done = Glb(path(v)), 0, {}, {}
    w = np.array([(i, j, 12 - i - j) for i in range(13) for j in range(13 - i)]) / 12
    for no, ps in sorted(g.cars().items()):
        S.use(no, v)
        h = hull.load()
        same = (S.KIND, tuple(sorted(k for name, _m, k in ps if "Interior" in name or "Seats" in name)))
        if same in done:                                         # 同じ形・同じ座席の車両は、もう調べてある
            print(f"  {v} {no:2d} 号車: {done[same]} 号車と同じ")
            continue
        done[same] = no
        pts, names = [], []
        for name, m, k in ps:
            if "Interior" in name or "Seats" in name:
                if k not in fine:
                    q = []
                    for _a, P, I in g.mesh(k):
                        size = np.ptp(P[I], axis=1).max(1)
                        q += [P, (w @ P[I[size > .15]]).reshape(-1, 3)]
                    fine[k] = np.unique(np.round(np.concatenate(q), 3), axis=0)
                pts.append(move(m, fine[k]))
                names += [name] * len(fine[k])
        p, names = np.concatenate(pts), np.array(names)
        d = S.X_TIP - p[:, 0]
        sure = (np.abs(p[:, 1]) < 1.25) & (p[:, 2] > 1.15) & (p[:, 2] < 3.3) & (d > (7 if S.HEAD else .3)) & (d < S.D_END - .01)
        p, names, d, n = p[~sure], names[~sure], d[~sure], len(p)   # 外板からも台車の空間からも 30 cm 以上離れた点は省く
        e = h.inside(d if S.HEAD else np.full(len(d), END_D), np.abs(p[:, 1]), p[:, 2])
        well = np.zeros(len(p), bool)
        for a in S.SIDES["L"]["arches"]:
            well |= (d > a[0][0]) & (d < a[-1][0]) & (p[:, 2] < 1.10)
        if S.PAN_D:                                              # パンタグラフの床より上に出ない
            e = np.where((d > S.PAN_D[0]) & (d < S.PAN_D[1]) & (np.abs(p[:, 1]) < S.DECK_W) & (p[:, 2] > S.Z_DECK - .01), -1.0, e)
        bad = (e < 0) | well
        fail += bool(bad.any())
        print(f"  {v} {no:2d} 号車: 調べた点 {n:7d}  外板の外へ {max(-e.min() * 1000, 0):.1f} mm  台車の空間の中 {int(well.sum())} 点", *sorted(set(names[bad]))[:6])
    return fail


def check_lights():
    """灯の切り替え（KHR_materials_variants）と、灯の位置"""
    fail, inner = 0, []
    catalog = next(m for m in json.load(open(os.path.join(ROOT, "site", "catalog.json"), encoding="utf-8"))["models"] if m["id"] == "s200")
    for v in S.VARIANTS:
        last = len(S.CARS[v])
        want = {"Forward": {last: "head", 1: "tail"}, "Reverse": {last: "tail", 1: "head"}, "Off": {}}
        S.use(last, v)
        h = hull.load()
        for x in ("", "_lod1"):
            g, bad = Glb(path(v, x)), []
            names = [q["name"] for q in g.j["extensions"]["KHR_materials_variants"]["variants"]]
            if sorted(names) != sorted(want):
                bad.append(f"切り替えの名前が違う: {names}")
            bad += [f"カタログの {q['variant']} が GLB にない" for q in catalog["lights"] if q["variant"] not in names]
            for no in (1, last):
                k = next(k for name, _m, k in g.cars()[no] if name.endswith("_Lights"))
                now = {None: set(), **{n: set() for n in names}}                 # 切り替えごとの材質。None = 切り替えないとき
                for p in g.j["meshes"][k]["primitives"]:
                    mat = lambda i: g.j["materials"][i]["name"][5:]
                    maps = p.get("extensions", {}).get("KHR_materials_variants", {}).get("mappings", [])
                    for i, n in [(None, None), *enumerate(names)]:
                        now[n].add(mat(next((q["material"] for q in maps if i in q["variants"]), p["material"])))
                for n, m in now.items():
                    head, tail = {"lamp_on", "lamp_tube_head", "lamp_back_head"}, {"red_on", "lamp_tube_tail", "lamp_back_tail"}
                    lit = "head" if head <= m and not tail & m else "tail" if tail <= m and not head & m else "off" if not (head | tail) & m else "混ざっている"
                    if lit != want[n or "Forward"].get(no, "off"):
                        bad.append(f"{no} 号車 {n}: {lit}")
                for a, P, _i in g.mesh(k):                                       # 灯の中身は外板の内側に
                    if a.startswith(("lamp_back", "lamp_on", "red_on")) or a == "lamp":
                        inner.append(h.inside(S.X_TIP - P[:, 0], np.abs(P[:, 1]), P[:, 2]).min() * 1000)
                marks = [q for q in g.j["nodes"] if re.match(rf"Car{no}_[ab]_Lamp_", q["name"])]
                if len(marks) != 8:
                    bad.append(f"{no} 号車の目印が {len(marks)} 個")
                P = np.concatenate([P for a, P, _i in g.mesh(k) if a in ("lamp", "lamp_on", "red_on")])
                for q in marks:                                                  # 目印は、その灯の形の中心に
                    t = np.array([q["translation"][0], -q["translation"][2], q["translation"][1]])
                    near = P[np.linalg.norm(P[:, 1:] - t[1:], axis=1) < .095]
                    off = np.abs((near.min(0) + near.max(0)) / 2 - t)[1:].max() if len(near) else 9
                    if off > .015:
                        bad.append(f"目印 {q['name']} が灯の中心から {off * 1000:.0f} mm")
            fail += bool(bad)
            print(f"  {v} {'（軽量版）' if x else '（詳細版）'} {'・'.join(want)}: " + ("どの端の点き方も合っている" if not bad else "違いあり"), *bad, sep="\n    " if bad else "")
    print(f"  灯の中身と外板の面の間（最小） {min(inner):.1f} mm" + ("  ← 外へ出ている" if min(inner) < 0 else ""))
    return fail + (min(inner) < 0)


def check_photo():
    P = json.load(open(photo.FILE, encoding="utf-8"))
    photo.Problem(P).report(np.array(P["solution"]))
    return 0


both = lambda f: lambda: sum(f(v) for v in S.VARIANTS)
GROUPS = {
    "glb": ("GLB", lambda: sum(V.check_mesh(Glb(path(v, x))) for v in S.VARIANTS for x in ("", "_lod1"))),
    "size": ("寸法と定員", both(check_size)),
    "side": ("窓と扉", both(check_side)),
    "marks": ("標記と窓", both(check_marks)),
    "skin": ("外板と計測した曲面", both(check_skin)),
    "inside": ("室内", both(check_inside)),
    "lights": ("灯", check_lights),
    "light": ("軽量版の外板", lambda: sum(check_skin(v, "_lod1", 6.0) for v in S.VARIANTS)),
    "photo": ("計測した曲面と写真", check_photo),
}

if __name__ == "__main__":
    todo = [a for a in sys.argv[1:] if a in GROUPS]
    if len(todo) == 1:
        print(GROUPS[todo[0]][0], flush=True)
        sys.exit(1 if GROUPS[todo[0]][1]() else 0)
    jobs, bad = [subprocess.Popen([sys.executable, __file__, w], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"}) for w in todo or GROUPS], 0
    for j in jobs:
        print(j.communicate()[0], end="")
        bad += j.returncode != 0
    print("問題なし" if not bad else f"問題のある組 {bad}")
    sys.exit(1 if bad else 0)
