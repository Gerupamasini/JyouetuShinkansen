"""E1 系新幹線「Max」12 両編成の寸法・位置・色。

長さはすべてメートル。1 両の中の前後の位置は d で書く。
  先頭車 (E153, E154): 先端からの距離
  中間車:              新潟方の連結面からの距離（東京方へ向かって正）
Blender の座標は x = X_TIP - d、y = 左が正、z = レール上面から。どの車両も自分の中心が x = 0。
編成では +X が新潟方。1 号車 E153 だけは 180 度回して置く。

  [公]   公表値（全長・全幅・全高・軸距・車輪径・定員など）
  [写真] 写真から求めた位置。先頭部は写真計測（photo.py、9 枚）で決めた曲面へ、画素の線を戻した値。
         車端は旧塗装の 12 両の真横に近い写真を射影変換で直した値（誤差は 2〜6 cm）
  [模型] N ゲージの完成品の写真から割り付けた値（屋根の塗り分けなど、実車の写真では読めないもの）
  [推]   資料がなく推定した値
出典は models/e1/REFERENCES.md。

使い方: use(号車) を呼ぶと、このモジュールの大文字の変数がその車両の値になる。塗装は livery(名前) で選ぶ。
左右で違う部品には sides を付ける。"*" 両側、"a" / "b" 編成の側（新潟を向いて右が a、左が b）、
"L" / "R" その車両自身の左右（+y / -y）。
変数の名前と形は ../e4/spec.py と同じ（e4 のモジュールがそのまま使う）。
"""
import sys

ID = "e1"
# ==== 全車共通 ===================================================================
WIDTH, HEIGHT = 3.380, 4.485      # [公] 全幅・全高
GAUGE = 1.435                     # [公]
WHEEL_R = 0.455                   # [公] 車輪径 910 mm
WHEELBASE = 2.50                  # [公]
BOGIE_PITCH = 17.50               # [写真] 保存車の車輪の間隔と合う標準値
B_END = 3.55                      # [写真] 台車中心から車体の端（妻面）まで。車間のすき間は約 0.4 m
CUT = 10.90                       # 先頭車の外板をここで分ける。前は E153 と E154 で同じ形
CARS_N = 12

# ---- 塗装 ----------------------------------------------------------------
VARIANTS = {
    "toki": dict(name="朱鷺色（2003〜2012）", band=(236, 116, 110), unit="M4", n=4, logo="toki"),
    "green": dict(name="登場時（1994〜2006）", band=(12, 130, 106), unit="M1", n=1, logo="max"),
}
WHITE, BLUE = (233, 235, 236), (29, 45, 106)               # 新塗装: 飛雲ホワイト、紫苑ブルー
SKY, SILVER = (148, 166, 178), (222, 225, 226)             # 旧塗装: 上部のスカイグレー、下部のシルバーグレー
LINE_W, LINE_B = (240, 242, 242), (120, 140, 158)          # 旧塗装: 帯の上の白線、下の灰青の線
LIVERY = "toki"
# 旧塗装の横線の高さ [写真]: 白線の上（先頭ではここから上がスカイグレー）、帯の上・下、灰青の線の下。帯は先頭車では乗務員扉の後ろから
OLD_Z, OLD_START = (2.662, 2.592, 2.299, 2.264), 7.915


def livery(name):
    sys.modules[__name__].__dict__["LIVERY"] = name


# ==== 先頭部（E153 と E154 で共通）[写真: 曲面へ戻した線] =====================================
# 前面窓: 前のガラスの左半分（中心線の上 → 柱 → 中心線の下）。(d, |y|, z)
GLASS_UP = [(4.317, 0.0, 3.782), (4.318, .118, 3.782), (4.332, .301, 3.785), (4.367, .491, 3.789), (4.437, .668, 3.795), (4.510, .764, 3.800), (4.561, .830, 3.804), (4.592, .878, 3.807)]
GLASS_LO = [(4.017, 1.021, 3.344), (3.940, .957, 3.342), (3.849, .863, 3.341), (3.748, .708, 3.328), (3.694, .538, 3.322), (3.654, .376, 3.316), (3.622, .18, 3.308), (3.613, 0.0, 3.305)]
# 横のガラス（柱の後ろの上から、後ろを回って柱の後ろの下へ）
GLASS_SIDE = [(4.634, .924, 3.801), (4.723, .991, 3.799), (4.821, 1.055, 3.794), (4.959, 1.118, 3.792), (5.169, 1.164, 3.796), (5.340, 1.202, 3.797), (5.381, 1.225, 3.772), (5.354, 1.271, 3.710), (5.317, 1.316, 3.633),
              (5.223, 1.342, 3.557), (4.980, 1.346, 3.491), (4.755, 1.333, 3.423), (4.615, 1.311, 3.385), (4.489, 1.276, 3.359), (4.344, 1.219, 3.344), (4.233, 1.165, 3.337), (4.145, 1.113, 3.335), (4.078, 1.071, 3.335)]
FRAME_UP = [(4.367, 0.0, 3.813), (4.372, .25, 3.816), (4.420, .49, 3.823), (4.480, .654, 3.832), (4.556, .750, 3.838), (4.667, .887, 3.838)]          # 枠の外周の継ぎ目の上辺
FRAME_LO = [(4.401, 1.271, 3.310), (4.227, 1.195, 3.299), (3.999, 1.063, 3.299), (3.891, .963, 3.302), (3.808, .877, 3.302), (3.709, .722, 3.300), (3.650, .54, 3.296), (3.606, .349, 3.290), (3.590, 0.0, 3.284)]
SCREEN_NO = [(4.295, -.700), (4.235, -.500), (4.315, -.490), (4.375, -.680)]   # 編成番号の札 (d, y): 向かって左の上。左下・右下・右上・左上
WIPER = (3.610, .745)                                      # ワイパーの軸 (d, |y|)。左右 2 本とも中央を向いて止まる

# ---- 前照灯 ------------------------------------------------------------------
LAMP_WIN = [(2.522, .322), (2.573, .747), (3.150, .750), (3.107, .323)]                  # 窓ガラスの 4 隅 (d, |y|)
LAMP_RIM = [(2.490, .290), (2.548, .797), (3.188, .797), (3.140, .277)]                  # 枠の外周
LAMPS = [((3.085, .646, 2.868), .078), ((3.070, .432, 2.868), .078)]                    # 灯の中心 (d, |y|, z) と半径 [推 大きさ]。1 つの窓に 2 灯 [写真]
LAMP_BACK = 3.330                                          # 灯室の奥の壁の d [推]

# ---- あごの下 ------------------------------------------------
# 排障器 [写真 4 枚の輪郭から。奥の形は推]: 上から見た線 (d, |y|)、下端の高さ、上の縁から下端までの後退量
PLOW = [(.640, 0.0, .175, .100), (.655, .150, .175, .100), (.860, .420, .180, .090), (1.180, .700, .190, .080), (1.560, .940, .210, .070), (2.000, 1.120, .235, .060), (2.500, 1.240, .260, .050), (3.040, 1.290, .285, .040)]

# ---- 先頭部の側面 -----------------------------------------------------------------
CREW_DOOR = (6.850, 7.368, 1.440, 3.140, .085)            # (d0, d1, z0, z1, 角の丸み)
CREW_WIN = (6.945, 7.280, 2.430, 2.980, .060)
DOOR_F = (8.450, 9.480, 1.391, 3.198, .100)
DOOR_F_WIN = (8.735, 9.188, 2.113, 2.850, .140)
RAILS = (6.786, 7.442, 1.555, 2.680)                       # 乗務員扉の手すり d（前, 後）, z
ARCH_F = [(3.010, .26), (3.054, .420), (3.110, .620), (3.170, .801), (3.247, .923), (3.362, 1.013), (3.536, 1.049), (3.918, 1.063), (4.953, 1.074), (5.932, 1.074), (6.486, 1.070), (6.626, 1.018), (6.751, .903), (6.854, .720), (7.022, .471), (7.160, .26)]
SKIRT_F = [(6.594, 1.084), (7.233, 1.084), (9.209, 1.084), (9.393, 1.070), (9.555, 1.014), (9.670, .909), (9.756, .765), (9.867, .528), (9.975, .30)]       # 前台車の後ろの裾の継ぎ目
STEPS = []
HOLES_F = [(7.200, 7.360, .490, .560), (6.905, 7.070, .887, .988)]                    # 裾の黒い四角 (d0, d1, z0, z1)
SLOTS_F = [(8.80, 9.01, .720, .744), (7.55, 7.77, .696, .720), (9.24, 9.44, .485, .509)]  # 裾の細い横穴
GRILLE_F = (7.677, 9.186, 3.660, 4.236, 8.440)             # 運転室の後ろの冷房の吸込口: 外枠と、2 枚の境
SLATS_F = [(7.772, 8.363, 3.728, 4.150, 12), (8.496, 9.134, 3.732, 4.164, 13)]        # その格子（…, 縦の羽根の数）
NO_F, NOSMOKE_F, JR_F = (9.590, 9.703, 3.015, 3.145), (9.780, 3.089), (7.684, 7.798, 1.410, 1.480)
# 屋根の前の方 [写真 D]: 四角い蓋（ねじ止め）、すべり止めの枠、冷房の格子、横帯
LID_F = (6.300, 7.400, 1.110)
LID_LINE = [(6.300, 0), (6.320, .600), (6.390, 1.040), (6.470, 1.100), (7.240, 1.100), (7.350, 1.060), (7.400, .910), (7.400, 0)]
DARK_F = (7.400, 9.850, 1.180)                             # 灰色の枠の外形 d, |y|
LIGHT_F = (8.830, 9.330, 1.020)                            # その中の、塗っていない板
AC_F = (7.850, 8.760, .040, .905, 3, 2)                    # 格子 d, |y| の範囲、横・前後のますの数（左右に 1 組ずつ）

# ==== 車端部。中心を台車に置いた位置 b（車端へ向かって正）で書く ====
E_DOOR = (-1.496, -.426, 1.391, 3.198, .100)               # [写真]
E_DOOR_WIN = (-1.189, -.736, 2.113, 2.850, .140)
E_DRIP = (-1.570, -.352, 3.275)
DOOR_SILL = (1.324, 1.386)                                 # 客用扉の下の銀色の敷居 z [写真]
E_NO, E_NOSMOKE = (-.316, -.203, 3.015, 3.145), (-.126, 3.089)       # 号車（青地に白）、禁煙マーク
E_NUMBER = (-.330, .150, 1.352, 1.420)                     # 車両番号
E_ARCH = [(-1.830, .26), (-1.760, .470), (-1.680, .720), (-1.580, .900), (-1.440, 1.030), (-1.280, 1.072), (1.050, 1.072), (1.230, 1.030), (1.400, .900), (1.530, .720), (1.670, .470), (1.760, .26)]
E_SEAM = (1.480, B_END, 1.084)                             # 裾のカバーの上縁
E_SQUARE_MARK = (-2.750, -1.900, 1.360, 1.570)             # 扉のわきの破線の四角
E_AC = (.470, .550, 1.590, 1.700)                          # 屋根の冷房 [模型]: 枠の始まり、格子の両端、枠の終わり
E_AC_Y = .900
E_SHOULDER = (0, 0, 0, 3.720)                              # 屋根肩のボルト止めパネルの下縁の高さ [写真]
E_PANEL = [(.200, 3.720), (-.800, 3.875), (-.945, 3.930), (-1.010, 4.030)]     # 下縁の続き（客室側で斜めに上がって屋根へ）
E_PANEL_V = (1.650, 2.980)                                 # その縦の継ぎ目
E_GRILLES = {"T": [(-.650, .010), (.130, .690), (.730, 1.330)], "N": [(-.700, .200), (.280, .900), (.970, 1.550)]}   # 屋根肩の格子 3 枚（東京方・新潟方の車端）
E_GRILLE_Z = (3.805, 4.125)
E_FLAT = [(.380, 2.030), (2.370, 3.000)]                   # 平屋の広い窓と狭い窓
E_FLAT_Z = (2.130, 2.750)
E_BIG = (1.130, 3.449, 1.316, 3.541, .120)                 # 新潟方の機器室の大扉（無地）
E_BIG1 = (1.285, 3.360, 1.316, 3.541, .120)                # 東京方（2・6・10 号車）の 1 枚扉と、上下の通風口
E_BIG1_VENTS = [(2.240, 3.250, 2.960, 3.310), (2.270, 3.320, 1.530, 1.870)]
E_BIG2 = (.200, 3.410, 1.316, 3.541, .120)                 # 東京方（3・7・11 号車）の両開きの大扉
E_BIG2_POST, E_BIG2_VENTS = (1.710, 1.910), [(2.180, 3.120, 2.380, 3.190), (.470, 1.410, 2.380, 3.190)]
E_SKIRT_VENT = (2.400, 3.200, .500, .930)                  # 大扉の下の床下ルーバー
E_LID_SKIRT = [(2.450, 2.840, .420, .800), (2.870, 3.160, .420, .800)]         # 裾の小さなふた
E_BLACK = (1.640, 1.870, 3.755, 3.865)                     # 黒い四角窓
E_PIT = (1.720, 1.270, 3.970)                              # パンタグラフの落とし込み: 始まり、半幅、床の高さ [模型。床は推]
E_PANTA = 2.600                                            # パンタグラフの中心 [模型]
E_WELL = (3.500, .500, .360, 3.230)                        # ケーブルの頭のくぼみ: 中心 b、上と底の半径、碍子の b [模型]
E_LID = (1.740, 3.110, .930)                               # 3・7・11 号車の東京方の屋根のふた: b の範囲、半幅 [模型]
E_PLATE = (2.790, .450)                                    # 屋根板の継ぎ目 [推]
H_LIDS = [(1.740, 2.560, .620)]                            # 先頭車の後ろのふた [模型]
H_ANT = (2.930, 3.370, .135)                               # 検電アンテナのくぼみ: b の範囲、半幅 [模型]

# ---- 屋根の塗り分け [模型。写真 fun/01・fun/03 とも合う] -----------------------------------------
STRIPE = (.240, .720)                                      # 全長に通る 2 本のすべり止め |y|
E_BAR = (-.970, -.560)                                     # 冷房の内側の横帯 b
E_WALK, E_YELLOW = (.960, 1.240), 3.130                    # 車端部の帯 |y|、黄色になる b [推 E4 系と同じ]
BAR_Y = 1.240                                              # 横帯の外の端
ROOF_SOIL = (.42, 1.46, 1.63)                              # 使い込まれた屋根の汚れ: 濃さ、弱まり始める |y|、消える |y|
SOIL_BACK = .32                                            # 先頭車の白い部分の後ろの縁は、肩へ向かってこれだけ後ろへ回り込む [写真 D]
SOIL_F = (6.300, 9.420, 1.130)                             # 先頭部の屋根: 汚れの始まる d、全幅になる d、それまでの |y|
NOSE_BAR = (9.400, 9.850, BAR_Y)
ROOF_Y, ROOF_PANEL_Y = 1.430, 1.430                        # 屋根の縁の溝。屋根肩のパネルはここまで
ROOF_GUTTER = .016
LINES = []

# ---- 窓 [写真] --------------------------------------------------------------------
WIN_UP_Z, WIN_LOW_Z, WIN_R = (3.125, 3.745), (1.325, 1.875), .115
_W = [(7.295, 7.908, 0)] + [(8.364 + 1.968 * i, 9.944 + 1.968 * i, 1) for i in range(5)]     # 中間車（1 = 縦桟あり）
_WG = [(7.506, 8.203, 0)] + [(8.676 + 2.328 * i, 10.535 + 2.328 * i, 1) for i in range(4)]   # グリーン車の 2 階
_WH = [(11.400 + 1.968 * i, 12.980 + 1.968 * i, 1) for i in range(4)]                        # 先頭車

# ---- 室内 [推] --------------------------------------------------------------------
Z_FLOOR_ENT = 1.33                                         # 出入り台・平屋の床
Z_FLOOR_UP, Z_FLOOR_LOW = 2.42, .56                        # 2 階・1 階の床
WALL = .055                                                # 外板から内張りまで

# ==== 号車ごと ===================================================================
# nii / tyo = 新潟方・東京方の車端の作り。
#   big  "plain" 無地の大扉  "one" 通風口つきの 1 枚扉（a 側）  "two" 両開きの大扉（a 側）
#   flat 平屋客室            window 狭い窓のある小部屋（値 = 窓のある側）
#   pit  パンタグラフの落とし込み   panta パンタグラフ   lid 屋根の四角いふた
#   cable 特高圧ケーブルの頭（円いくぼみの中）   well くぼみだけ   logo Max のマーク
#   skirt 裾の小さなふた
# seats = 定員 [公]
_N = dict(big="plain", cable=True)
CARS = {
    1: dict(form="E153-100", head=True, num="E153-10{:d}", seats=86, power=False, up3=True, nii=dict(logo=True, skirt=True)),
    2: dict(form="E155-100", num="E155-10{:d}", seats=121, power=True, up3=True, nii=_N, tyo=dict(big="one", pit=True)),
    3: dict(form="E156-100", num="E156-10{:d}", seats=121, power=True, up3=True, nii=_N, tyo=dict(big="two", lid=True, cable=True)),
    4: dict(form="E158-100", num="E158-10{:d}", seats=135, power=False, up3=True, nii=dict(flat=True, cable=True), tyo=dict(cable=True, skirt=True)),
    5: dict(form="E159", num="E159-{:d}", seats=124, power=False, nii=dict(cable=True, logo=True, skirt=True), tyo=dict(flat=True, cable=True)),
    6: dict(form="E155", num="E155-{:d}", seats=110, power=True, nii=_N, tyo=dict(big="one", pit=True, panta=True, cable=True)),
    7: dict(form="E156", num="E156-{:d}", seats=110, power=True, nii=_N, tyo=dict(big="two", lid=True, cable=True)),
    8: dict(form="E158-200", num="E158-20{:d}", seats=91, power=False, nii=dict(cable=True, skirt=True), tyo=dict(cable=True, skirt=True)),
    9: dict(form="E148", num="E148-{:d}", seats=75, power=False, green=True, nii=dict(cable=True, skirt=True), tyo=dict(window="*", cable=True, skirt=True, black="a")),
    10: dict(form="E145", num="E145-{:d}", seats=91, power=True, green=True, nii=_N, tyo=dict(big="one", window="b", pit=True, panta=True, cable=True)),
    11: dict(form="E146", num="E146-{:d}", seats=91, power=True, green=True, nii=dict(big="plain", well=True), tyo=dict(big="two", lid=True, cable=True)),
    12: dict(form="E154", head=True, num="E154-{:d}", seats=80, power=False, tyo=dict(logo=True, skirt=True)),
}
FREE = (1, 2, 3, 4)                                        # [推] 表示器に「自由席」と出す号車
KEY = {no: c["form"].replace("-", "_") for no, c in CARS.items()}


def number(no, variant):
    return CARS[no]["num"].format(VARIANTS[variant]["n"])


def _iv(a, b):
    return (min(a, b), max(a, b))


def use(no):
    """号車 no の寸法を、このモジュールの変数に入れる"""
    c = CARS[no]
    g = {}
    g["NO"], g["CAR"], g["HEAD"], g["GREEN"] = no, c, bool(c.get("head")), bool(c.get("green"))
    g["LEFT"] = "a" if no == 1 else "b"                    # 自分の左側（+y）が編成のどちら側か
    head = g["HEAD"]
    g["LENGTH"] = L = 26.05 if head else 25.00             # [公] 連結面間
    g["X_TIP"] = L / 2
    g["BOGIE_D"] = bd = (4.80, 22.30) if head else (3.75, 21.25)     # [写真] 台車中心
    g["D_END"] = bd[1] + B_END
    g["D0"] = 0.0 if head else bd[0] - B_END               # 車体の始まり

    # 車端: (b を d に直す関数, 車端の作り, 向き)。1 号車だけは、自分の後ろが新潟方
    ends = [(lambda b: bd[1] + b, {**c.get("nii" if no == 1 else "tyo", {}), "type": "N" if no == 1 else "T"}, 1)]
    if not head:
        ends.insert(0, (lambda b: bd[0] - b, {**c["nii"], "type": "N"}, -1))
    g["ENDS"] = ends
    box = lambda f, q: (*_iv(f(q[0]), f(q[1])), *q[2:])
    k = {n: [] for n in ("DOORS DRIPS CARNO NOSMOKE SEAMS SLOTS SQUARES MARKS ARCHES BIG VENTS SKIRT BLACK PITS PANELS WELLS LIDS BARS WINDOWS LOGOS "
                         "GRILLES3 AIRCONS").split()}
    for f, e, s in ends:
        k["DOORS"].append((box(f, E_DOOR), box(f, E_DOOR_WIN)))
        k["DRIPS"].append(box(f, E_DRIP))
        k["CARNO"].append(box(f, E_NO))
        k["NOSMOKE"].append((f(E_NOSMOKE[0]), E_NOSMOKE[1]))
        k["SEAMS"].append([(f(E_SEAM[0]), E_SEAM[2]), (f(E_SEAM[1] - .030), E_SEAM[2])][::s])
        k["MARKS"].append(box(f, E_SQUARE_MARK))
        k["ARCHES"].append([(f(b), z) for b, z in E_ARCH][::s])
        k["BARS"].append((f(E_BAR[0]), f(E_BAR[1])))
        k["AIRCONS"].append(tuple(f(b) for b in E_AC))
        k["GRILLES3"].append((f, s, E_GRILLES[e["type"]]))
        flat, win = e.get("flat"), e.get("window")
        if flat:
            k["WINDOWS"] += [(*_iv(f(a), f(b)), *E_FLAT_Z, .130, i == 0, "*") for i, (a, b) in enumerate(E_FLAT)]
            k["DRIPS"] += [(*_iv(f(a - .06), f(b + .06)), E_FLAT_Z[1] + .075) for a, b in E_FLAT]
        elif win:
            a, b = (.640, 1.220) if win == "*" else (2.420, 3.020)
            k["WINDOWS"].append((*_iv(f(a), f(b)), *E_FLAT_Z, .130, 0, win))
        big = e.get("big")
        if big == "plain":
            k["BIG"].append((box(f, E_BIG), [], "*"))
            k["SKIRT"].append((box(f, E_SKIRT_VENT), "a"))
        elif big == "one":
            k["BIG"].append((box(f, E_BIG1), [], "a"))
            k["VENTS"] += [(box(f, q), "a") for q in E_BIG1_VENTS]
            k["PANELS"] += [(box(f, (*q, .020)), "*", None) for q in E_LID_SKIRT]
        elif big == "two":
            k["BIG"].append((box(f, E_BIG2), [f(b) for b in E_BIG2_POST], "a"))
            k["VENTS"] += [(box(f, q), "a") for q in E_BIG2_VENTS]
            k["SKIRT"].append((box(f, E_SKIRT_VENT), "a"))
        if e.get("skirt"):
            k["PANELS"] += [(box(f, (*q, .020)), "*", None) for q in E_LID_SKIRT]
        if big == "one" or e.get("black"):
            k["BLACK"].append((box(f, E_BLACK), "a"))
        if e.get("pit"):
            k["PITS"].append((f(E_PIT[0]), f(B_END), s))
        elif e.get("cable") or e.get("well"):
            k["WELLS"].append((f, s))
        if e.get("lid"):
            k["LIDS"].append((*_iv(f(E_LID[0]), f(E_LID[1])), E_LID[2]))
        if e.get("logo"):
            k["LOGOS"].append(f)
        if head:
            k["LIDS"] += [(*_iv(f(a), f(b)), y) for a, b, y in H_LIDS]
    if head:
        k["DOORS"][:0] = [(CREW_DOOR, CREW_WIN), (DOOR_F, DOOR_F_WIN)]
        k["DRIPS"][:0] = [(8.376, 9.576, 3.270)]
        k["CARNO"].insert(0, NO_F)
        k["NOSMOKE"].insert(0, NOSMOKE_F)
        k["ARCHES"].insert(0, ARCH_F)
        k["MARKS"].insert(0, (9.730, 10.560, 1.360, 1.570))
        k["SEAMS"].insert(0, SKIRT_F)
        k["SQUARES"] += [(*q, .012) for q in HOLES_F]
        k["SLOTS"] += [(*q, .011) for q in SLOTS_F]
    up, low = {9: (_WG, [(a + 1.968 * (not m), b + 1.968 * (not m), m) for a, b, m in (_W[0], *_W[2:])]), 10: (_WG, _W), 11: (_WG, _W),
               8: (_W, _W[:5]), 1: (_WH, _WH), 12: (_WH, _WH)}.get(no, (_W, _W))
    k["WINDOWS"][:0] = [(a, b, *WIN_UP_Z, WIN_R, m, "*") for a, b, m in up] + [(a, b, *WIN_LOW_Z, WIN_R, m, "*") for a, b, m in low]
    # 行先・座席の表示器（大きい方は東京方の端、小さい方は新潟方の端。先頭車は大きい方が運転台側）、車側灯 [写真]
    dest, small, lamp = ((11.680, 12.140), (18.580, 18.800), 15.170) if head else ((17.100, 17.550), (7.390, 7.610), 12.050)
    if g["GREEN"]:
        dest, small = (16.900, 17.350), (7.740, 7.960)
    g["LEDS"] = [(*dest, 2.780, 2.930, .022, "led", .016), (*small, 2.810, 2.900, .010, "led_small", .008)]
    g["SIDE_LAMP"] = (lamp, 2.775)
    n = [(a + b) / 2 for a, b, m in low if m]              # 裾の留め金（窓の間の下）[写真]
    g["LATCHES"] = [((p + q) / 2, 1.084) for p, q in zip(n, n[1:])]
    g["NUMBER"] = box(ends[0][0] if not head else ends[-1][0], E_NUMBER)
    # グリーン車のマーク: 両端の扉の客室側 [写真]
    g["CLOVER"] = [f(-2.700) for f, _e, _s in ends] if g["GREEN"] else []
    g["COVER"] = (g["D0"] + 1.26, g["D_END"] - 1.29) if not head else None       # b 側の屋根肩を通るケーブルの覆い [模型]

    # 屋根のすべり止め（左半分。y = 0 は中心線）
    (s0, s1), bars = STRIPE, k["BARS"]
    p0, p1 = bars[-1]
    if head:
        d0, d1, y = DARK_F
        q1 = d1
        a0, a1, ya = LIGHT_F
        front = [(d0, 0), (d0, y - .07), (d0 + .5, y - .02), (NOSE_BAR[0], y), (NOSE_BAR[0], BAR_Y), (d1, BAR_Y), (d1, s1)]
        light = [([(a0, 0), (a0, ya), (a1, ya), (a1, 0)], "roof_plate"), (LID_LINE, "roof_plate")]
    else:
        q1, q0 = bars[0]
        front, light = [(q0, 0), (q0, BAR_Y), (q1, BAR_Y), (q1, s1)], []
    mid = front + [(p0, s1), (p0, BAR_Y), (p1, BAR_Y), (p1, 0), (p0, 0), (p0, s0), (q1, s0), (q1, 0)]
    walks = []
    for f, e, s in ends:
        (y0, y1), b0, b1 = E_WALK, E_BAR[1], E_PIT[0] - .02 if e.get("pit") else B_END + .01
        by = min(E_YELLOW, b1)
        walks.append(([(f(b), y) for b, y in ((b0, y0), (b0, y1), (by, y1), (by, y0))], "antislip"))
        if b1 > by:
            walks.append(([(f(b), y) for b, y in ((by, y0), (by, y1), (b1, y1), (b1, y0))], "yellow_roof"))
    g["ANTISLIP"] = [(mid, "antislip")] + light + walks
    g["ROOF_EDGE"] = (NOSE_BAR[0] if head else D0_(bd), g["D_END"])
    g["ROOF_INNER"] = (q1, p0)                             # 中央の屋根板の縁の細い線
    g.update(k)
    # e4 のモジュールが参照するが、E1 系では使わないもの
    g.update(HATCHES=[], GRILLES=[], SHOULDERS=[], ACS=[], FLOORS=[], LOUVERS=[])
    sys.modules[__name__].__dict__.update(g)
    return c


def D0_(bd):
    return bd[0] - B_END


# 新塗装の「Max」のマーク: 車端からの位置 b、全幅、帯の上端からの高さ（写真 rk/2 の 1 画素の大きさ）[写真]
LOGO_B, LOGO_PX = (.800, 2.270), 1.46 / 874
# 画像の上の端（写真の画素の y。846 が帯の上端の高さ）。登場時のマークは帯の下まで届き、その間は帯が切れる [写真 jt]
LOGO_Y = {"toki": 300.0, "green": 488.0}
LOGO_GAP = (.680, 2.400)

use(12)
