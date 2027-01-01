"""E7 モデルの検証。

  python3 blender/e7/verify.py

1. 書き出した GLB: 数値の異常、法線の長さ、裏返った面の割合
2. 編成: 両数・全長・車両の並びと間隔・席数。各車両の幅・高さ・台車の位置と車輪径を、spec.py の基準値（公表値か推定値）と比べる
3. 外板: 塗装面が、写真計測で決めた曲面 (hull.py、surf.py) からどれだけ離れているか（車体の種類ごと）
4. 塗り分け: 側面の銅色と青の帯が、計測した高さに収まっているか（軽量版も）
5. 屋根上の機器: パンタグラフとケーブルの覆いの場所と高さ
6. 室内: 内装・座席・灯具が、外板の外や台車の空間へはみ出していないか（全車両）
7. 写真: 曲面・カメラと、写真で読み取った点との差（photo.py）。計測に使わなかった写真 3 枚との差も
問題があれば終了コード 1 を返す。
"""
import json
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)
ROOT = os.path.dirname(os.path.dirname(HERE))

import photo        # noqa: E402
import spec as S    # noqa: E402
from surf import Shell  # noqa: E402

DT = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}
DIM = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
PAINT = ("E7_white", "E7_blue", "E7_copper", "E7_roof", "E7_roof_band")


class Glb:
    def __init__(self, path):
        b = open(path, "rb").read()
        n = struct.unpack("<I", b[12:16])[0]
        self.j, self.data, self.path, self.size = json.loads(b[20:20 + n]), b[28 + n:], path, len(b)

    def acc(self, i):
        a = self.j["accessors"][i]
        v = self.j["bufferViews"][a["bufferView"]]
        k = DIM[a["type"]]
        r = np.frombuffer(self.data, DT[a["componentType"]], a["count"] * k, v.get("byteOffset", 0) + a.get("byteOffset", 0))
        return r.reshape(-1, k) if k > 1 else r

    def prims(self):
        """(メッシュ番号, メッシュ名, 材質名, 頂点, 法線, 三角形)。座標は Blender と同じ向き (x 前, y 左, z 上) に戻す"""
        back = lambda p: np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1).astype(float)
        for i, m in enumerate(self.j["meshes"]):
            for q in m["primitives"]:
                yield (i, m["name"], self.j["materials"][q["material"]]["name"], back(self.acc(q["attributes"]["POSITION"])),
                       back(self.acc(q["attributes"]["NORMAL"])), self.acc(q["indices"]).astype(int).reshape(-1, 3))


def check_mesh(g):
    bad, tris, flipped, total = [], 0, 0, 0
    for _, name, _mat, P, N, I in g.prims():
        if not (np.isfinite(P).all() and np.isfinite(N).all()):
            bad.append(name + ": 有限でない値")
        if np.abs(np.linalg.norm(N, axis=1) - 1).max() > .02:
            bad.append(name + ": 法線の長さ")
        e = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]])
        a = np.linalg.norm(e, axis=1)
        ok = a > 1e-7
        flipped += int((np.einsum("ij,ij->i", e[ok] / a[ok, None], N[I[ok]].mean(1)) < -.2).sum())
        total += int(ok.sum())
        tris += len(I)
    share = flipped / total
    print(f"  {os.path.basename(g.path):22s} {g.size / 1e6:5.2f} MB  {tris:7d} 三角形  {len(g.j['materials'])} 材質  {len(g.j.get('images', []))} 画像  裏返り {share * 100:.2f} %", *bad)
    return bool(bad) or share > .01


TO_BL = np.array([[1.0, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]])             # glTF の軸 → Blender の軸


def matrix(n):
    if "matrix" in n:
        return np.array(n["matrix"], float).reshape(4, 4).T
    x, y, z, w = n.get("rotation", (0, 0, 0, 1))
    M = np.eye(4)
    M[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(n.get("scale", (1, 1, 1)))
    M[:3, 3] = n.get("translation", (0, 0, 0))
    return M


class Train:
    """GLB の中の車両: cars[号車] = (置き方, [(部品名, メッシュ番号, 車両の座標への行列)])。座標は Blender の向き"""

    def __init__(self, g):
        self.g, self.prims, self.cars = g, {}, {}
        for i, _n, mat, P, _N, I in g.prims():
            self.prims.setdefault(i, []).append((mat, P, I))
        nodes = g.j["nodes"]
        conv = lambda n: TO_BL @ matrix(n) @ TO_BL.T
        root = next(n for n in nodes if n["name"].startswith("E7_"))
        for c in root["children"]:
            parts = []

            def walk(i, M):
                n = nodes[i]
                M = M @ conv(n)
                if "mesh" in n:
                    parts.append((n["name"], n["mesh"], M))
                for k in n.get("children", []):
                    walk(k, M)
            for k in nodes[c].get("children", []):
                walk(k, np.eye(4))
            self.cars[int(nodes[c]["name"][3:].split("_")[0])] = (conv(nodes[c]), parts, nodes[c]["name"])

    def mesh_name(self, i):
        return self.g.j["meshes"][i]["name"]

    def points(self, i, M):
        return [(mat, P @ M[:3, :3].T + M[:3, 3], I) for mat, P, I in self.prims[i]]


_SHELL = {}


def shell():
    """選ばれている車両の曲面"""
    if S.HEAD not in _SHELL:
        _SHELL[S.HEAD] = Shell()
    return _SHELL[S.HEAD]


def outside(p, near=.12):
    """車両の座標の点が、外板の曲面から外へ出ている距離 [m]（中なら負）。near より離れた点は、表の点との距離でおおまかに求める"""
    sh = shell()
    X = np.stack([S.X_TIP - p[:, 0], abs(p[:, 1]), p[:, 2]], 1)
    if not S.HEAD:                                                                  # 断面が一定なので、(y, z) が同じ点は 1 度だけ調べる
        X[:, 0] = 12.0
    K = np.round(X * 1000).astype(np.int64) @ [10 ** 10, 10 ** 5, 1]                 # 1 mm の升にまとめる
    _k, first, back = np.unique(K, return_index=True, return_inverse=True)
    X = X[first]
    V = np.stack([S.X_TIP - X[:, 0], X[:, 1], X[:, 2]], 1)
    tree = sh._grid()
    far = X[:, 0] > sh.d[-2] - .02 if S.HEAD else np.ones(len(X), bool)              # 客室部分は断面が一定で、表の行がない
    Q = V.copy()
    Q[far, 0] = S.X_TIP - sh.d[-2] + .02 if S.HEAD else 0.0
    if not hasattr(sh, "coarse"):                                                   # 粗い木: 曲面から離れた点の、中か外かを決める
        i, j = sh._ix
        k = np.where((i % 8 == 0) & (j % 6 == 0))[0] if S.HEAD else np.arange(len(i))
        sh.coarse = type(tree)(tree.data[k]), k
    out, k = sh.coarse[0].query(Q)
    k = sh.coarse[1][k]
    c = out < near + .08                                                            # 近い点だけ、細かい木で調べ直す
    out[c], k[c] = tree.query(Q[c])
    i, j = sh._ix[0][k], sh._ix[1][k]
    g = sh.G[i, j].copy()
    g[far, 0] = Q[far, 0]
    out *= np.sign(np.einsum("ij,ij->i", Q - g, sh.N[i, j]))
    m = np.abs(out) < near
    pt = sh.near(X[m])
    v = V[m] - sh.pos(pt)
    out[m] = np.sign(np.einsum("ij,ij->i", v, sh.nor(pt))) * np.linalg.norm(v, axis=1)
    return out[back.ravel()]


def tread(prims):
    """車輪径 [mm]。踏面と、測る基準の円（中心から 750 mm。踏面は外へ向かって細くなる）の交わりから求める"""
    r = 0.0
    for _m, P, I in prims:
        for a, b in ((0, 1), (1, 2), (2, 0)):
            p, q = P[I[:, a]], P[I[:, b]]
            for y in (-.75, .75):
                k = (p[:, 1] - y) * (q[:, 1] - y) < 0
                f = ((y - p[k, 1]) / (q[k, 1] - p[k, 1]))[:, None]
                x = p[k] + (q[k] - p[k]) * f
                r = max(r, np.hypot(x[:, 0], x[:, 2]).max(initial=0))
    return 2000 * r


SEATS = dict(Seats=5, Seats_ABC=3, Seats_AB=2, Green=4, Green_1=3, Gran=3)


def check_train(t, v):
    """編成の両数、並び、全長、席数、各車両の寸法"""
    fail, cars, edge = len(t.cars) != len(S.CARS[v]), S.CARS[v], []
    print(f"  {len(t.cars)} 両: " + " ".join(t.cars[n][2].split("_", 1)[1].replace("_", "-") for n in sorted(t.cars)))
    worst = {}
    for no in sorted(t.cars):
        S.use(no, v)
        A, parts, name = t.cars[no]
        fail |= name != f"Car{no}_{S.CAR['form'].replace('-', '_')}"
        seats = sum(SEATS.get(t.mesh_name(i), 0) for _n, i, _M in parts)
        if any(n.startswith(f"Car{no}_Interior") for n, _i, _M in parts) and seats != S.CAR["seats"]:
            fail = True
            print(f"  {no} 号車: 席数 {seats}（公表 {S.CAR['seats']}）")
        P = np.concatenate([p for n, i, M in parts if n == f"Car{no}_Body" for mat, p, _I in t.points(i, M) if mat in PAINT])
        ax = np.sort([S.X_TIP - M[0, 3] for n, _i, M in parts if "Wheelset" in n])
        d = S.X_TIP - P[:, 0]
        front = 0.0 if S.HEAD else S.END_GAP                                        # 車体の端。連結面はその .17 m 先
        rows = [("車体の長さ", 1000 * (S.LENGTH - S.END_GAP - front), 1000 * (d.max() - d.min()), 6), ("全幅", 3380, 2000 * P[:, 1].max(), 8), ("全幅（右）", 3380, -2000 * P[:, 1].min(), 8),
                ("全高", 3650, 1000 * P[(d > 5) & (d < 24), 2].max(), 8)]
        if len(ax):
            rows += [("台車中心間", 17500, 500 * (ax[2] + ax[3] - ax[0] - ax[1]), 55), ("固定軸距", 2500, 1000 * (ax[1] - ax[0]), 2), ("固定軸距（後）", 2500, 1000 * (ax[3] - ax[2]), 2),
                     ("車輪径", 860, tread([q for i in {i for n, i, _M in parts if "Wheelset" in n} for q in t.prims[i]]), 3)]
        for n, a, b, tol in rows:
            if abs(b - a) > tol:
                fail = True
                print(f"  {no} 号車 {n}: 基準 {a:.0f}  モデル {b:.1f}")
            if abs(b - a) >= abs(worst.get(n, (0, 0))[0]):
                worst[n] = (b - a, no)
        edge.append((A[0, 3] + S.LENGTH / 2, A[0, 3] - S.LENGTH / 2))
        fail |= bool((A[0, 0] < 0) != (S.HEAD and not S.FIRST))
    joint = max(abs(a[1] - b[0]) for a, b in zip(edge[:-1], edge[1:])) * 1000
    want = 2 * S.HEAD_LEN + (len(cars) - 2) * S.CAR_LEN
    pts = np.concatenate([p @ t.cars[no][0][:3, :3].T + t.cars[no][0][:3, 3] for no in (min(cars), max(cars)) for n, i, M in t.cars[no][1] if n.endswith("_Body") for _m, p, _I in t.points(i, M)])
    total = np.ptp(pts[:, 0])
    print(f"  全長 {total:.3f} m（公表 {want:.1f} m）  車両の間のすき間・重なり {joint:.1f} mm  席数 {sum(c['seats'] for c in cars.values())}")
    print("  基準値との差が最も大きい車両: " + "、".join(f"{n} {a:+.1f} mm（{no} 号車）" for n, (a, no) in worst.items()))
    return fail or joint > 1 or abs(total - want) > .01


def check_skin(t, v):
    """塗装面の三角形の重心と、計測した曲面との距離。同じ形の車体は 1 度だけ調べる"""
    fail, seen = False, set()
    for no in sorted(t.cars):
        S.use(no, v)
        for name, i, M in t.cars[no][1]:
            if name != f"Car{no}_Body" or i in seen:
                continue
            seen.add(i)
            c, a = [], []
            for mat, P, I in t.points(i, M):
                if mat in PAINT:
                    c.append(P[I].mean(1))
                    a.append(np.linalg.norm(np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]), axis=1))
            q, a = outside(np.concatenate(c)) * 1000, np.concatenate(a)
            on = np.abs(q) < 8                                                      # 奥まった扉の板を除く
            o = np.argsort(np.abs(q[on]))
            p99 = np.abs(q[on])[o][np.searchsorted(np.cumsum(a[on][o]) / a[on].sum(), .99)]
            print(f"  {t.mesh_name(i):14s} 面積の {a[on].sum() / a.sum() * 100:.1f} % が外板の面、その 99 % が曲面から {p99:.2f} mm 以内、最も外へ出た点 {max(q.max(), 0):.2f} mm")
            fail |= p99 > 2
    return fail


def check_interior(t, v):
    """内装・座席・前照灯の灯具の三角形を細かく刻んだ点が、外板の内側で、台車の空間の外にあるか"""
    bad, total = False, 0
    w = np.array([(i, j, 12 - i - j) for i in range(13) for j in range(13 - i)]) / 12
    cache, dist, worst, inner = {}, {}, -1e9, ("E7_reflector", "E7_lamp_dish", "E7_lamp_ring", "E7_lens", "E7_lens_ball", "E7_lamp_house", "E7_lamp_floor", "E7_tail")
    for no in sorted(t.cars):
        S.use(no, v)
        for name, i, M in t.cars[no][1]:
            room = "_Interior" in name or "_Seats" in name
            if not room and not (S.HEAD and name.endswith("_Body")):
                continue
            if (i, S.HEAD) not in cache or not room:
                q = []
                for m, P, I in t.prims[i]:
                    if room or m in inner:
                        size = np.ptp(P[I], axis=1).max(1)
                        q += [P, (w @ P[I[size > .15]]).reshape(-1, 3)]
                q = np.round(np.concatenate(q), 3)
                cache[i, S.HEAD] = q[np.unique((np.round(q * 1000).astype(np.int64) + 50000) @ [10 ** 10, 10 ** 5, 1], return_index=True)[1]]
            p = cache[i, S.HEAD] @ M[:3, :3].T + M[:3, 3]
            if "_Seats" in name:                                                    # 座席は 1 列ごとに同じ形なので、いちばん外の点だけ見る
                p = p[(abs(p[:, 1]) > 1.35) | (p[:, 2] > 2.3)]
            d = S.X_TIP - p[:, 0]
            if S.HEAD or i not in dist:                                             # 中間車は断面が一定なので、前後の位置によらない
                dist[i] = outside(p)
            e = dist[i]
            out, over = e.max() * 1000, max(S.D0 - d.min(), d.max() - S.D_END) * 1000
            well = np.zeros(len(p), bool)
            for c in S.BOGIE_D:                                                     # 車輪と台車枠が入る箱（軸距 + 車輪径、レールから 0.95 m）
                well |= (abs(d - c) < S.WHEELBASE / 2 + S.WHEEL_R) & (p[:, 2] < .95)
            total += len(p)
            worst = max(worst, out)
            if out > 0 or over > 0 or well.any():
                bad = True
                k = e.argmax()
                print(f"  {name}: 外板の外へ {out:.1f} mm (d {d[k]:.2f}, y {p[k, 1]:.2f}, z {p[k, 2]:.2f})、車端の外へ {over:.1f} mm、台車の空間の中 {int(well.sum())} 点")
    print(f"  調べた点 {total}  外板からの余裕の最小 {-worst:.1f} mm")
    return bad


def check_roof(t, v):
    """屋根上の機器: 場所、すり板の高さ、向かい合う覆い"""
    pan, cover = {}, {}
    for no, (A, parts, _n) in t.cars.items():
        for name, i, M in parts:
            if "Pantograph" in name:
                pan[no] = np.concatenate([p for _m, p, _I in t.points(i, A @ M)])
            if "CableCover" in name:
                cover.setdefault(no if name.endswith("R") else no - 1, []).append(t.mesh_name(i))
    top = {n: p[:, 2].max() for n, p in pan.items()}
    print("  パンタグラフ " + "、".join(f"{n} 号車 (すり板の上面 {z:.3f} m)" for n, z in sorted(top.items())) + "  ケーブルの覆い " + " ".join(f"{n}/{n + 1}" for n in sorted(cover)))
    want = {**{n: 2 for n in S.JOINT_BLUE}, **{n: 2 for n in S.JOINT_BIG}}
    return set(pan) != set(S.PANTA) or {n: len(c) for n, c in cover.items()} != want or any(abs(z - 5.09) > .002 for z in top.values())


def check_paint(t, v):
    """塗り分けの境目: 側面の帯の色が、計測した高さに収まっているか（2 mm まで）。先頭車は帯が曲がり始める所より後ろだけ見る"""
    worst = {"銅色の帯": (-1e9, ""), "青い帯": (-1e9, "")}
    for no, (_A, parts, _n) in t.cars.items():
        S.use(no, v)
        for name, i, M in parts:
            if not name.endswith("_Body"):
                continue
            for m, P, I in t.points(i, M):
                key, (z0, z1) = ("銅色の帯", S.STRIPE_Z) if m == "E7_copper" else ("青い帯", S.LINE_Z)
                if m not in ("E7_copper", "E7_blue"):
                    continue
                p = P[np.unique(I)]
                p = p[(p[:, 2] < 2.6) & (S.X_TIP - p[:, 0] > (11.25 if S.HEAD else -1))]
                x = np.stack([S.X_TIP - p[:, 0], abs(p[:, 1]), p[:, 2]], 1)                # 奥まった扉の板の帯は、外板に直角に投影して高さを測る
                if not S.HEAD:
                    x[:, 0] = 12.0
                z = shell().pos(shell().near(x))[:, 2]
                e = float(np.maximum(z - z1, z0 - z).max()) * 1000
                worst[key] = max(worst[key], (e, name))
    print("  塗り分けのはみ出しの最大: " + "、".join(f"{k} {e:+.1f} mm（{n}）" for k, (e, n) in worst.items()))
    return any(not -100 < e < 2 for e, _ in worst.values())


if __name__ == "__main__":
    fail, G = 0, {}
    vs = [v for v in S.VARIANTS if v in sys.argv[1:]] or list(S.VARIANTS)
    out = os.environ.get("E7_OUT", os.path.join(ROOT, "models", "e7"))
    print("GLB")
    for v in vs:
        for lod in ("", "_lod1"):
            G[v + lod] = Glb(os.path.join(out, "game", f"e7_{v}{lod}.glb"))
            fail += check_mesh(G[v + lod])
    for v in vs:
        t = Train(G[v])
        for title, f in (("編成", check_train), ("外板と計測した曲面", check_skin), ("塗り分け", check_paint), ("屋根上の機器", check_roof), ("室内", check_interior)):
            print(title, v)
            fail += bool(f(t, v))
        print("軽量版の編成", v)
        light = Train(G[v + "_lod1"])
        fail += bool(check_train(light, v)) + bool(check_paint(light, v))
    print("計測した曲面と写真")
    photo.report(np.array(photo.PH["solution"]))
    for n_ in photo.PH["holdout"]:
        e_, m_ = photo.holdout(n_)
        print(f"  計測に使わなかった写真 {n_}: 全体 {e_['全体']:.2f} 画素 = {e_['全体'] / m_ * 1000:.1f} mm（二乗平均）")
        fail += e_["全体"] / m_ > .010
    print("問題なし" if not fail else f"問題 {fail} 件")
    sys.exit(1 if fail else 0)
