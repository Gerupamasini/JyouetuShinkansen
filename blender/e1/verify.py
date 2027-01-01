"""E1 系 12 両編成の検証（numpy / scipy だけ。bpy は使わない）。調べ方は E4 系 (../e4/verify.py) と同じ。

  python3 blender/e1/verify.py            全部（組ごとに同時に実行する）
  python3 blender/e1/verify.py glb | size | side | marks | skin | inside | lights | photo      1 組だけ

glb     書き出した GLB: 数値の異常、法線の長さ、裏返った面の割合
size    寸法: 目標値（公表値。台車中心間と軸距は標準値）との差、車両どうしの重なり、座席の数と定員
side    側ごとの部品: 窓・表示器・大扉・平屋の窓が、決めた側の決めた位置にあるか
marks   標記: ロゴやマークの色の付いた所が、窓・表示器・通風口に重なっていないか
skin    外板: GLB の塗装面が、写真計測で決めた曲面 (hull.py) からどれだけ離れているか
inside  室内: 内装と座席が、外板の外や台車の空間へはみ出していないか
lights  灯: 点け方の切り替えごとに、どの端が前照灯・尾灯・消灯になるか。灯が外板の内側に収まり、目印が灯の中心にあるか
photo   写真: 曲面・カメラと、写真で読み取った点との差（photo.py）
問題があれば終了コード 1 を返す。
"""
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

V = common.e4("verify")
V.CAR, V.SET, V.MARK = r"Car(\d+)_E1.*", 12, os.path.join(common.TEX, "e1_{}_mark.png")
Glb, move, row = V.Glb, V.move, V.row
ROOT = os.path.dirname(os.path.dirname(HERE))
PAINT = ("white", "blue", "band", "line_w", "line_b")
path = lambda v, lod="": os.path.join(common.OUT, "game", f"e1_{v}{lod}.glb")


def check_size(g):
    cars, fail = g.cars(), 0
    x = {no: g.at[no][0, 3] for no in cars}
    half = {no: (26.05 if no in (1, 12) else 25.00) / 2 for no in cars}
    fail += row("車両の数", 12, len(cars), 0, "両")
    fail += row("編成の長さ（連結面間）", 302100, 1000 * (x[12] + half[12] - x[1] + half[1]), 2)
    gap = max(abs((x[n + 1] - half[n + 1]) - (x[n] + half[n])) for n in range(1, 12))
    fail += row("車両の間のすき間", 0, 1000 * gap, 1)
    top, wide, over, bogie, axle, rail, tip = {}, {}, 0, [], [], 9, []
    for no, parts in cars.items():
        for name, m, k in parts:
            P = np.concatenate([move(m, p) for _a, p, _i in g.mesh(k)])
            kind = name.split("_")[-1]
            if kind in ("Body", "NoseBody"):
                Q = np.concatenate([move(m, p) for a, p, _i in g.mesh(k) if a in PAINT])
                top[kind], wide[kind] = max(top.get(kind, 0), Q[:, 2].max()), max(wide.get(kind, 0), 2 * np.abs(Q[:, 1]).max())
                if kind == "NoseBody":
                    tip.append(Q[:, 0].max())
            if "Jumper" not in name and "EndGear" not in name:
                over = max(over, np.abs(P[:, 0]).max() - half[no])
            if "_Wheelset" in name:
                axle.append((g.at[no] @ m)[0, 3])
                rail = min(rail, P[:, 2].min())
            if "_Bogie" in name:
                bogie.append(m[0, 3])
    fail += row("先頭車の先端", 13025, 1000 * min(tip), 3)
    fail += row("全幅", 3380, 1000 * wide["Body"], 6) + row("屋根の高さ", 4485, 1000 * top["NoseBody"], 12)
    fail += row("車輪の下端（つばの先）", -30, 1000 * rail, 3)
    fail += row("連結面から出る部品", 0, 1000 * max(over, 0), .1)
    b = np.array(bogie).reshape(12, 2)
    fail += row("台車中心間", 17500, 1000 * np.abs(b[:, 0] - b[:, 1]).max(), 1)
    a = np.sort(axle)
    fail += row("車軸の数", 48, len(a), 0, "本") + row("軸距", 2500, 1000 * (a[1::2] - a[::2]).max(), 1)
    total, wrong = V.seat_count(g, cars, True)
    return fail + wrong + row("編成の座席の数", 1235, total, 0, "席")


def check_lights():
    """灯の切り替え（KHR_materials_variants）と、灯の位置。前照灯と尾灯は同じ場所の灯が、色を変えて点く"""
    want = {"Forward": {12: "head", 1: "tail"}, "Reverse": {12: "tail", 1: "head"}, "Off": {}}
    fail, h, inner = 0, hull.load(), []
    S.use(12)
    catalog = next((m for m in json.load(open(os.path.join(ROOT, "site", "catalog.json"), encoding="utf-8"))["models"] if m["id"] == "e1"), None)
    for v in S.VARIANTS:
        for x in ("", "_lod1"):
            g, bad = Glb(path(v, x)), []
            names = [q["name"] for q in g.j["extensions"]["KHR_materials_variants"]["variants"]]
            if sorted(names) != sorted(want):
                bad.append(f"切り替えの名前が違う: {names}")
            bad += [f"カタログの {q['variant']} が GLB にない" for q in catalog["lights"] if q["variant"] not in names] if catalog else ["カタログに e1 がない"]
            for no in (1, 12):
                k = next(k for name, _m, k in g.cars()[no] if name.endswith("_Lights"))
                now = {None: set(), **{n: set() for n in names}}             # 切り替えごとの材質。None = 切り替えないとき
                for p in g.j["meshes"][k]["primitives"]:
                    mat = lambda i: g.j["materials"][i]["name"][3:]
                    maps = p.get("extensions", {}).get("KHR_materials_variants", {}).get("mappings", [])
                    for i, n in [(None, None), *enumerate(names)]:
                        now[n].add(mat(next((q["material"] for q in maps if i in q["variants"]), p["material"])))
                for n, m in now.items():
                    head, tail = {"lamp_a_on", "lamp_b_on", "beam_bowl_on", "lamp_house_head"}, {"red_a_on", "red_b_on", "beam_bowl_red", "lamp_house_tail"}
                    lit = "head" if head <= m and not tail & m else "tail" if tail <= m and not head & m else "off" if not (head | tail) & m else "混ざっている"
                    if lit != want[n or "Forward"].get(no, "off"):
                        bad.append(f"{no} 号車 {n}: {lit}")
                for a, P, _i in g.mesh(k):                                   # 灯の形は外板の内側に
                    if a not in ("lamp_house", "lamp_house_head", "lamp_house_tail", "glass_lamp", "glass_lamp_on"):
                        inner.append(h.inside(S.X_TIP - P[:, 0], P[:, 1], P[:, 2]).min() * 1000)
                marks = [q for q in g.j["nodes"] if q["name"].startswith(f"Car{no}_Lamp_")]
                if len(marks) != 8:
                    bad.append(f"{no} 号車の目印が {len(marks)} 個")
                for q in marks:                                              # 目印は、その灯の形の中心に
                    _role, ab, side = re.fullmatch(r"Car\d+_Lamp_(lamp|red)_([ab])_([LR])", q["name"]).groups()
                    P = np.concatenate([P for a, P, _i in g.mesh(k) if a in (f"lamp_{ab}", f"lamp_{ab}_on", f"red_{ab}_on")])
                    P = P[P[:, 1] * (1 if side == "L" else -1) > 0]
                    t = q["translation"]
                    off = np.abs((P.min(0) + P.max(0)) / 2 - [t[0], -t[2], t[1]])[1:].max()
                    if off > .025:
                        bad.append(f"目印 {q['name']} が灯の中心から {off * 1000:.0f} mm")
            fail += bool(bad)
            print(f"  {v} {'（軽量版）' if x else '（詳細版）'} {'・'.join(want)}: " + ("どの端の点き方も合っている" if not bad else "違いあり"), *bad, sep="\n    " if bad else "")
    print(f"  灯の部品と外板の面の間（最小） {min(inner):.1f} mm" + ("  ← 外へ出ている" if min(inner) < 0 else ""))
    return fail + (min(inner) < 0)


def check_photo():
    P = json.load(open(photo.FILE, encoding="utf-8"))
    photo.Problem(P).report(np.array(P["solution"]))
    return 0


GROUPS = {
    "glb": ("GLB", lambda: sum([V.check_mesh(Glb(path(v, x))) for v in S.VARIANTS for x in ("", "_lod1")])),
    "size": ("寸法と定員", lambda: check_size(Glb(path("toki")))),
    "side": ("側ごとの部品", lambda: V.check_side(Glb(path("toki")))),
    "marks": ("標記と窓", lambda: sum([V.check_marks(Glb(path(v)), v) for v in S.VARIANTS])),
    "skin": ("外板と計測した曲面", lambda: V.check_skin(Glb(path("toki")))),
    "inside": ("室内", lambda: V.check_interior(Glb(path("toki")))),
    "lights": ("灯", check_lights),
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
