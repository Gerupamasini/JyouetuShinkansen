"""北陸新幹線 安中榛名〜敦賀の 18 駅の寸法（高崎は models/joetsu の joetsu_takasaki を使う）。

座標の取り方は blender/joetsu/stations_spec.py と同じ: x は駅の中心（tools/hokuriku/yards.py の CENTER）からの下り線の距離、o は下り線から右への距離、z はレール面からの高さ (m)。
[写] 屋根の範囲と色は空中写真から。高い高架の駅は写真が傾いて写るので、幅は写真、左右の位置は線路とホームに合わせた。
[推] 屋根の高さ、柱の間隔、外壁の窓割り、1 階の外壁、駅舎の高さ。
ホームの縁の位置は tracks.json の platform（yards.py の PLATFORM）を使う。
"""
# 側壁: 雪国の駅（上下 2 段の窓）、ガラスの多い壁、低い壁と窓の帯、木目の帯、れんが色の帯
SNOW = [(-1.2, 2.3, "wall"), (2.3, 4.6, "glass", (1.8, 2)), (4.6, 6.2, "wall"), (6.2, 7.6, "glass", (1.8, 1)), (7.6, None, "wall")]
CLEAR = [(-1.2, 1.5, "panelgray"), (1.5, 7.4, "glass", (2.25, 3)), (7.4, None, "panelgray")]
WALL = [(-1.2, .9, "wall"), (.9, 2.1, "wall"), (2.1, 5.2, "glass", (2.2, 2)), (5.2, None, "panel")]
WOOD = [(-1.2, 1.8, "timber"), (1.8, 4.4, "glass", (1.5, 2)), (4.4, 6.4, "timber"), (6.4, 7.8, "glass", (1.5, 1)), (7.8, None, "timber")]
BRICK = [(-1.2, 1.8, "brick"), (1.8, 7.0, "glass", (2.25, 2)), (7.0, None, "panelgray")]
SCREEN = [(-1.2, 1.6, "concrete"), (1.6, 6.0, "panel")]


def hall(x, l, r, mat, side, ze=8.8, zr=10.4, flat=.3, cols=(), **o):
    """線路もホームもおおう大屋根。l〜r: 左右の壁の位置、ze・zr: 軒と棟の高さ、flat: 平らな部分の割合"""
    w = (r - l) * (1 - flat) / 2
    return dict(kind="full", x=x, prof=[(l, ze), (l + w, zr), (r - w, zr), (r, ze)], mat=mat, cols=cols, left=side, right=side, **o)


def two(l, r):
    """相対式ホームの、ホーム上の柱の位置。"""
    return (l + 2.2, r - 2.2)


EAST, WEST = dict(west=False), dict(west=True)
LED_EAST = (("あさま 6 1 1 号   長 野", "自由席  1 〜 4 号車"), ("はくたか 5 5 7 号  敦 賀", "自由席  1 〜 4 号車"))
LED_WEST = (("かがやき 5 0 9 号  敦 賀", "全車指定席"), ("はくたか 5 6 2 号  東 京", "自由席  1 〜 4 号車"))

STATIONS = {
    "annaka": dict(
        name="安中榛名", kana="あんなかはるな", en="Annaka-Haruna", prev="高 崎  Takasaki", nxt="軽井沢  Karuizawa", **EAST,
        roofs=[   # [写] 両端が白、中ほどは灰褐色、2 か所に黒い帯
            *[dict(kind="canopy", x=x, o=o, z=(7.0, 6.6), mat=m, cols=1, **{k: WALL}) for o, k in (((-7.3, -1.3), "left"), ((5.7, 11.7), "right"))
              for x, m in (((-154, -104), "roofwhite"), ((-104, -24), "rooftaupe"), ((-24, -14), "roofdark"), ((-14, 6), "rooftaupe"), ((6, 16), "roofdark"), ((16, 106), "rooftaupe"), ((106, 154), "roofwhite"))],
        ],
        base=dict(x=(-20, 20), left=-7.3, right=11.7, rows="glass", sign=(0, -1)),
        blocks=[dict(x=(-52, -12), o=(-29, -7.6), z=7.5, rows="glass", roof="roofgreen", sign=(-32, "x")), dict(x=(-12, 16), o=(-27, -7.6), z=9.5, rows="civic", roof="roofwhite")],   # [写] 左側の駅舎
        stairs=(), waiting=(-60, 52),
    ),
    "karuizawa": dict(
        name="軽井沢", kana="かるいざわ", en="Karuizawa", prev="安中榛名  Annaka-Haruna", nxt="佐久平  Sakudaira", **EAST,
        roofs=[
            *[dict(kind="canopy", x=x, o=o, z=(7.0, 6.6), mat=m, cols=1) for o in ((-10.0, -.9), (5.2, 14.3)) for x, m in (((-154, -101), "roofwhite"), ((-101, -41), "roofgray"), ((8, 101), "roofgray"), ((101, 154), "roofwhite"))],
            dict(kind="over", x=(-29, 7), o=(-14, 20), z=(7.3, 13.5), mat="roofgray", rows="lodge"),             # [写] 橋上駅舎
            dict(kind="over", x=(-41, -29), o=(-34, 50), z=(7.3, 12.0), mat="roofwhite", rows="lodge", sign=True),   # [写] 北口と南口を結ぶ通路
        ],
        base=dict(x=(-20, 20), left=-15, right=20, rows="glass", sign=(0, -1)),
        stairs=(), up=(-25,), waiting=(-75, 50),
    ),
    "sakudaira": dict(
        name="佐久平", kana="さくだいら", en="Sakudaira", prev="軽井沢  Karuizawa", nxt="上 田  Ueda", **EAST,
        roofs=[   # [写] うすい緑の屋根。中央に黒い屋根の橋上駅舎
            *[dict(kind="canopy", x=x, o=o, z=(7.0, 6.6), mat="roofmint", cols=1, **{k: WALL}) for x in ((-152, -20), (24, 152)) for o, k in (((-7.5, -1.3), "left"), ((5.7, 11.3), "right"))],
            dict(kind="over", x=(-20, 24), o=(-20, 16), z=(7.3, 14.0), mat="roofdark", rows="lodge"),
        ],
        base=dict(x=(-20, 20), left=-7.5, right=11.3, rows="glass", sign=(0, -1)),
        blocks=[dict(x=(-47, 40), o=(-34, -20), z=10.0, rows="lodge", roof="roofdark", sign=(0, "x"))],
        stairs=(), up=(-16,), waiting=(-70, 60),
    ),
    "ueda": dict(
        name="上田", kana="うえだ", en="Ueda", prev="佐久平  Sakudaira", nxt="長 野  Nagano", **EAST,
        roofs=[   # [写] 青灰色の屋根。中ほどは幅が広い
            *[dict(kind="canopy", x=x, o=o, z=(7.1, 6.6), mat="roofslate", cols=1, **{k: WALL}) for o, k in (((-8.4, -1.3), "left"), ((5.7, 12.3), "right")) for x in ((-132, 80),)],
        ],
        walls=[((-155, -132), -8.4, SCREEN), ((80, 155), -8.4, SCREEN), ((-155, -132), 12.3, SCREEN), ((80, 155), 12.3, SCREEN)],
        base=dict(x=(-52, 46), left=-8.2, right=12.1, rows="glass", sign=(0, 1)),
        blocks=[dict(x=(10, 38), o=(-34, -8.8), z=12.0, rows="civic", roof="roofwhite", sign=(24, "x"))],          # [写] しなの鉄道との橋上の通路
        stairs=(-45, 25), waiting=(-80, 50),
    ),
    "nagano": dict(
        name="長野", kana="ながの", en="Nagano", prev="上 田  Ueda", nxt="飯 山  Iiyama", **EAST,
        roofs=[   # [写] 黒い屋根のホームと、線路をまたぐ大きな橋上駅舎
            *[dict(kind="canopy", x=x, o=o, z=(7.1, 6.6), mat="roofbrown", cols=1) for o in ((-10.6, -.9), (5.2, 15.0)) for x in ((-154, -20), (62, 154))],
            dict(kind="over", x=(-20, 62), o=(-38, 30), z=(7.4, 16.5), mat="roofdark", rows="lodge", sign=True),
        ],
        base=dict(x=(-20, 20), left=-15, right=20, rows="glass", sign=(0, -1)),
        blocks=[dict(x=(-62, -20), o=(20, 46), z=24.0, rows="mall", roof="roofgray", sign=(-41, "x"))],             # [写] 善光寺口の駅ビル
        stairs=(), up=(-16, 40), waiting=(-75, 90),
    ),
    "iiyama": dict(
        name="飯山", kana="いいやま", en="Iiyama", prev="長 野  Nagano", nxt="上越妙高  Joetsumyoko", **EAST,
        roofs=[   # [写] 青みのある灰色の屋根。中ほどは幅が広い
            hall((-173, -48), -7.6, 11.9, "roofslate", WOOD, cols=two(-7.6, 11.9)), hall((-48, 80), -10.4, 14.7, "roofslate", WOOD, 9.2, 11.2, cols=two(-7.6, 11.9)), hall((80, 151), -7.6, 11.9, "roofslate", WOOD, cols=two(-7.6, 11.9)),
        ],
        base=dict(x=(-48, 80), left=-10.2, right=14.5, rows="lodge", sign=(14, 1)),
        blocks=[dict(x=(-20, 42), o=(14.8, 24), z=7.5, rows="glass", roof="roofwhite")],
        stairs=(-35, 30), waiting=(-75, 60),
    ),
    "myoko": dict(
        name="上越妙高", kana="じょうえつみょうこう", en="Joetsumyoko", prev="飯 山  Iiyama", nxt="糸魚川  Itoigawa", **EAST,
        roofs=[hall((-148, 165), -15.6, 20.0, "roofwhite", SNOW, 9.0, 12.4, .55, cols=(-4.9, 9.3), bumps=[((-100, -24), (-6.0, 10.3)), ((77, 115), (-6.0, 10.3))])],   # [写] 明かり取りの出っ張りが 2 か所
        base=dict(x=(-40, 110), left=-15.4, right=19.8, rows="civic", sign=(40, 1)),
        extra=[dict(kind="rotunda", c=(72, 38), r=12.5, z=11.0)],                                                  # [写] 東口の八角形の「もてなしドーム」
        blocks=[dict(x=(40, 100), o=(-46, -36), z=9.0, rows="civic", roof="roofdark", sign=(70, "x"))],            # [写] えちごトキめき鉄道の駅舎
        stairs=(-60, 20, 90), waiting=(-100, 60),
    ),
    "itoigawa": dict(
        name="糸魚川", kana="いといがわ", en="Itoigawa", prev="上越妙高  Joetsumyoko", nxt="黒部宇奈月温泉  Kurobe-Unazukionsen", **WEST,
        roofs=[   # [写] うすい水色の屋根。中ほどに三角の明かり取りが 4 つ並ぶ
            hall((-174, -68), -6.3, 10.7, "roofsky", SNOW, cols=two(-6.3, 10.7)), hall((-68, 11), -8.6, 13.0, "roofsky", SNOW, 9.2, 10.8, .6, cols=two(-6.3, 10.7), peaks=[(-59, 4), (-3.4, 7.8), 4]),
            hall((11, 141), -6.3, 10.7, "roofsky", SNOW, cols=two(-6.3, 10.7)),
        ],
        base=dict(x=(-70, 40), left=-8.4, right=12.8, rows="civic", sign=(-30, -1)),
        blocks=[dict(x=(-72, 2), o=(-17, -8.8), z=8.0, rows="glass", roof="roofwhite"), dict(x=(-72, -57), o=(13.2, 58), z=13.0, rows="lodge", roof="roofgray")],   # [写] 南口のひさしと、在来線をまたぐ自由通路
        stairs=(-50, 20), waiting=(-90, 60),
    ),
    "kurobe": dict(
        name="黒部宇奈月温泉", kana="くろべうなづきおんせん", en="Kurobe-Unazukionsen", prev="糸魚川  Itoigawa", nxt="富 山  Toyama", **WEST,
        roofs=[   # [写] 濃い紺色の屋根
            hall((-147, -49), -7.2, 11.5, "roofnavy", SNOW, cols=two(-7.2, 11.5)), hall((-49, 27), -9.4, 13.7, "roofnavy", CLEAR, 9.2, 11.0, cols=two(-7.2, 11.5)), hall((27, 168), -7.2, 11.5, "roofnavy", SNOW, cols=two(-7.2, 11.5)),
        ],
        base=dict(x=(-49, 60), left=-9.2, right=13.5, rows="glass", sign=(-10, -1)),
        blocks=[dict(x=(-16, 28), o=(13.8, 23), z=8.0, rows="civic", roof="roofgray")],
        stairs=(-40, 15), waiting=(-85, 50),
    ),
    "toyama": dict(
        name="富山", kana="とやま", en="Toyama", prev="黒部宇奈月温泉  Kurobe-Unazukionsen", nxt="新高岡  Shin-Takaoka", **WEST,
        roofs=[hall((-158, 154), -15.4, 19.6, "roofwhite", CLEAR, 9.0, 12.0, .5, cols=(-4.9, 9.3), bumps=[((-58, -52), (-3.5, 7.8)), ((-33, -27), (-3.5, 7.8)), ((30, 36), (-3.5, 7.8)), ((55, 61), (-3.5, 7.8))])],
        base=dict(x=(-120, 110), left=-15.2, right=19.4, rows="glass", sign=(0, -1)),
        shed=dict(x=(-80, 203), o=(23.5, 55), z=(8.8, 11.2)),                                                       # [写] 在来線（あいの風とやま鉄道・高山本線）の高架駅
        blocks=[dict(x=(-52, 42), o=(-27, -15.8), z=8.5, rows="glass", roof="roofwhite")],                          # [写] 路面電車の入る南口のひさし
        stairs=(-90, -30, 40, 90), waiting=(-60, 65),
    ),
    "shintakaoka": dict(
        name="新高岡", kana="しんたかおか", en="Shin-Takaoka", prev="富 山  Toyama", nxt="金 沢  Kanazawa", **WEST,
        roofs=[   # [写] 白に近いうすい緑の屋根。中ほどは幅が広い
            hall((-157, -45), -8.0, 12.1, "roofpale", CLEAR, cols=two(-8.0, 12.1)), hall((-45, 52), -10.4, 14.5, "roofpale", CLEAR, 9.2, 11.4, cols=two(-8.0, 12.1)), hall((52, 157), -8.0, 12.1, "roofpale", CLEAR, cols=two(-8.0, 12.1)),
        ],
        base=dict(x=(-45, 52), left=-10.2, right=14.3, rows="glass", sign=(4, -1)),
        blocks=[dict(x=(-40, 52), o=(-18, -10.8), z=7.0, rows="glass", roof="beige"), dict(x=(-40, 84), o=(14.9, 21), z=7.0, rows="glass", roof="beige")],
        stairs=(-35, 20), waiting=(-80, 62),
    ),
    "kanazawa": dict(
        name="金沢", kana="かなざわ", en="Kanazawa", prev="新高岡  Shin-Takaoka", nxt="小 松  Komatsu", **WEST,
        roofs=[hall((-197, 123), -16.0, 20.2, "roofwhite", CLEAR, 9.0, 12.4, .5, cols=(-4.9, 9.3), bumps=[((-177, -105), (-2.5, 6.8)), ((-81, -37), (-2.5, 6.8)), ((12, 103), (-2.5, 6.8))])],
        base=dict(x=(-180, 110), left=-15.8, right=20.0, rows="shop", sign=(-20, -1)),
        extra=[dict(kind="dome", x=(-130, -42), o=(-93, -22), waist=34.0, z=29.5), dict(kind="gate", c=(-86, -101)),       # [写] 兼六園口の「もてなしドーム」と鼓門
               dict(kind="deck", x=(-200, 72), o=(21.5, 68.5), z=9.0, t=1.2, cols=(33.0, 45.0, 57.0), left=WALL, right=WALL)],   # [写] 在来線の上の駐車場
        stairs=(-130, -60, 30, 80), waiting=(-90, 55),
    ),
    "komatsu": dict(
        name="小松", kana="こまつ", en="Komatsu", prev="金 沢  Kanazawa", nxt="加賀温泉  Kagaonsen", **WEST,
        roofs=[   # [写] 空色の屋根。中ほどは幅が広い
            hall((-158, -57), -6.3, 10.5, "roofsky", CLEAR, cols=two(-6.3, 10.5)), hall((-57, 35), -9.0, 11.6, "roofsky", CLEAR, 9.2, 10.8, cols=two(-6.3, 10.5)), hall((35, 157), -6.3, 10.5, "roofsky", CLEAR, cols=two(-6.3, 10.5)),
        ],
        base=dict(x=(-57, 60), left=-8.8, right=11.4, rows="lodge", sign=(0, -1)),
        shed=dict(x=(-108, 126), o=(15.0, 41.0), z=(8.4, 10.4), mat="roofgray"),                                    # [写] 在来線（IRいしかわ鉄道）の高架駅
        stairs=(-45, 15), waiting=(-85, 50),
    ),
    "kaga": dict(
        name="加賀温泉", kana="かがおんせん", en="Kagaonsen", prev="小 松  Komatsu", nxt="芦原温泉  Awaraonsen", **WEST,
        roofs=[
            hall((-155, -35), -10.2, 14.7, "roofgray", WOOD, 9.0, 11.2, cols=two(-10.2, 14.7)), hall((-35, 34), -12.8, 17.3, "roofgray", WOOD, 9.4, 12.0, cols=two(-10.2, 14.7), bumps=[((-27, 24), (-2.0, 6.3))]),
            hall((34, 163), -10.2, 14.7, "roofgray", WOOD, 9.0, 11.2, cols=two(-10.2, 14.7)),
        ],
        base=dict(x=(-45, 45), left=-12.6, right=17.1, rows="lodge", sign=(0, -1)),
        blocks=[dict(x=(-40, 40), o=(-24, -13.2), z=8.0, rows="lodge", roof="roofred")],                            # 赤瓦の回廊（加賀市の資料）
        stairs=(-30, 15), waiting=(-75, 50),
    ),
    "awara": dict(
        name="芦原温泉", kana="あわらおんせん", en="Awaraonsen", prev="加賀温泉  Kagaonsen", nxt="福 井  Fukui", **WEST,
        roofs=[   # 空中写真は建設前のもの。上屋の長さと段の付き方は、ほかの相対式の駅と同じとした [推]
            hall((-157, -40), -6.3, 10.5, "roofgray", WOOD, cols=two(-6.3, 10.5)), hall((-40, 42), -8.8, 13.0, "roofgray", WOOD, 9.2, 10.8, cols=two(-6.3, 10.5)), hall((42, 157), -6.3, 10.5, "roofgray", WOOD, cols=two(-6.3, 10.5)),
        ],
        base=dict(x=(-40, 60), left=-8.6, right=12.8, rows="lodge", sign=(0, -1)),
        blocks=[dict(x=(76, 100), o=(13.4, 52), z=12.0, rows="civic", roof="roofwhite")],                          # [写] 在来線の橋上駅舎
        stairs=(-30, 20), waiting=(-75, 55),
    ),
    "fukui": dict(
        name="福井", kana="ふくい", en="Fukui", prev="芦原温泉  Awaraonsen", nxt="越前たけふ  Echizen-Takefu", **WEST,
        roofs=[hall((-128, 187), -4.2, 17.1, "roofwhite", CLEAR, 9.0, 10.8, .4, cols=(6.45,))],                     # [写] 島式ホーム 1 面の、細長い白い屋根
        base=dict(x=(-120, 100), left=-4.0, right=16.9, rows="glass", sign=(-10, -1)),
        shed=dict(x=(-170, 133), o=(20.5, 52.0), z=(8.8, 10.6)),                                                    # [写] 在来線（ハピラインふくい）の高架駅
        blocks=[dict(x=(-123, -14), o=(-24, -9.5), z=15.0, rows="rail", roof="roofwhite")],                         # [写] えちぜん鉄道の高架駅
        stairs=(-80, -10, 60), waiting=(-45, 30),
    ),
    "takefu": dict(
        name="越前たけふ", kana="えちぜんたけふ", en="Echizen-Takefu", prev="福 井  Fukui", nxt="敦 賀  Tsuruga", **WEST,
        roofs=[   # [写] 灰緑色の屋根
            hall((-155, -33), -10.8, 15.0, "roofsage", SNOW, 9.0, 11.2, cols=two(-10.8, 15.0)), hall((-33, 43), -13.4, 17.6, "roofsage", CLEAR, 9.4, 12.0, cols=two(-10.8, 15.0), bumps=[((-20, 31), (-1.5, 5.8))]),
            hall((43, 160), -10.8, 15.0, "roofsage", SNOW, 9.0, 11.2, cols=two(-10.8, 15.0)),
        ],
        base=dict(x=(-33, 60), left=-13.2, right=17.4, rows="lodge", sign=(4, 1)),
        blocks=[dict(x=(-18, 34), o=(18.0, 27), z=7.5, rows="glass", roof="roofwhite")],
        stairs=(-25, 20), waiting=(-75, 55),
    ),
    "tsuruga": dict(
        name="敦賀", kana="つるが", en="Tsuruga", prev="越前たけふ  Echizen-Takefu", nxt="", **WEST,
        roofs=[hall((-195, 122), -17.0, 21.4, "roofsky", BRICK, 9.2, 12.6, .5, cols=(-6.6, 10.9), boat=dict(x=(-78, 45), half=12.5, h=4.2))],   # [写] 中央に舟の形をした黒い明かり取り
        base=dict(x=(-180, 110), left=-16.8, right=21.2, rows="glass", sign=(-10, -1)),
        blocks=[dict(x=(-30, 34), o=(-25, -17.2), z=12.0, rows="glass", roof="roofwhite"), dict(x=(98, 110), o=(21.8, 74), z=13.0, rows="lodge", roof="roofwhite"),     # [写] やまなみ口と、在来線への通路
                dict(x=(-109, 92), o=(23.0, 32.0), z=6.5, rows="rail", roof="roofslate")],                         # [写] 特急ホームの上屋
        stairs=(-140, -70, 20, 75), waiting=(-100, 50),
    ),
}
# 1 階（高架下）と駅舎の外壁: (地面から上への高さ m, 材質, 窓割り)。None は上端まで
BASE = dict(
    shop=[(0, .5, "concrete"), (.5, 3.6, "glassdark", (2.4, 1)), (3.6, 4.6, "dark"), (4.6, None, "panelgray")],
    glass=[(0, .4, "concrete"), (.4, 6.2, "glassdark", (1.8, 3)), (6.2, None, "wall")],
    civic=[(0, .6, "concrete"), (.6, 3.4, "glassdark", (1.8, 1)), (3.4, 4.2, "wall"), (4.2, None, "wall")],
    lodge=[(0, .5, "concrete"), (.5, 3.8, "glassdark", (1.5, 1)), (3.8, 4.6, "timber"), (4.6, 5.9, "glassdark", (1.5, 1)), (5.9, None, "timber")],
    rail=[(0, 4.6, "concrete"), (4.6, 5.6, "panelgray"), (5.6, None, "panelgray")],
    mall=[(0, .4, "concrete"), (.4, 4.4, "glassdark", (2.6, 1)), (4.4, 5.6, "beige"), (5.6, 7.4, "glassdark", (1.6, 1)), (7.4, 9.2, "beige"), (9.2, 11.0, "glassdark", (1.6, 1)), (11.0, None, "beige")],
)
# 塗装の色（画像に掛ける。blender/joetsu/materials.py の PAINT に足す）
PAINT = dict(rooftaupe=(.66, .61, .58), roofmint=(.58, .76, .70), roofslate=(.45, .52, .60), roofsky=(.70, .80, .86), roofnavy=(.22, .26, .38), roofpale=(.82, .88, .87), roofsage=(.60, .67, .67), panelgray=(.74, .76, .77),
             timber=(.62, .46, .33), brick=(.58, .33, .26))
