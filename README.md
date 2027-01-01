# 上越・北陸新幹線シミュレーター

ブラウザで運転できるシミュレーターです。画面の上の一覧で、走る路線を選びます。

- **上越新幹線**: 全線（大宮〜新潟、269.4 km）とガーラ湯沢支線、越後湯沢〜浦佐で並んで走る上越線
- **北陸新幹線**: 高崎〜敦賀（19 駅、470.7 km）。碓氷峠の 30‰ の坂、斜張橋の第2千曲川橋りょうなども入っています

[Gerupamasini/Train-](https://github.com/Gerupamasini/Train-) から、上越新幹線に関係するものだけを移しました。

| | |
| --- | --- |
| ![全体マップ](models/joetsu/renders/sim_map.jpg) | ![大宮駅](models/joetsu/renders/sim_omiya.jpg) |
| ![長岡駅](models/joetsu/renders/sim_nagaoka.jpg) | ![新潟駅](models/joetsu/renders/sim_niigata.jpg) |
| ![防音壁を嵩上げした高架橋（熊谷付近）](models/joetsu/renders/sim_viaduct.jpg) | ![赤谷川橋梁](models/joetsu/renders/sim_akaya.jpg) |
| ![北陸新幹線の全体マップ](models/hokuriku/renders/sim_map.jpg) | ![金沢駅](models/hokuriku/renders/sim_kanazawa.jpg) |
| ![敦賀駅](models/hokuriku/renders/sim_tsuruga.jpg) | ![第2千曲川橋りょう](models/hokuriku/renders/sim_chikuma.jpg) |

## 動かす

Python 3 だけで動きます（three.js は CDN から読むので、ネットワーク接続が要ります）。

```bash
python3 tools/build_site.py --out _site
```

```bash
python3 -m http.server -d _site 8000
```

http://localhost:8000/ を開きます。

GitHub Pages で公開するときは、リポジトリの Settings → Pages → Source を「GitHub Actions」にします。既定ブランチへの push のたびに `.github/workflows/pages.yml` がテストと公開をします。

テスト（Node.js 22）:

```bash
node --test tests/sim/*.test.mjs
```

## 列車

### 上越新幹線

| 形式 | 両数 | 塗装 | 走る線路 |
| --- | --- | --- | --- |
| E4 系「Max」 | 8・16 | 朱鷺色の帯、山吹色の帯 | 新幹線（はじめに 8 本） |
| E1 系「Max」 | 12 | 朱鷺色の帯（M4 編成）、登場時のピーコックグリーンの帯（M1 編成） | 新幹線（はじめに 1 本、新潟発のとき） |
| E2 系 0 番台 | N 編成 8、J 編成 10 | N 編成は真紅の帯、J 編成はつつじピンクの帯 | 新幹線（はじめに 5 本） |
| E5 系 | 10 | 常盤グリーン・飛雲ホワイト（U 編成） | 新幹線（はじめに 1 本、臨時） |
| E6 系 | 7 | 茜色・飛雲ホワイト（Z 編成） | 新幹線（はじめに 1 本、臨時） |
| 115 系 1000 番台 | 3・6 | 1 次・2 次・3 次新潟色、懐かしの新潟色 | 上越線 越後湯沢〜浦佐（はじめに 1 本、普通） |

### 北陸新幹線

はじめに 18 本が走ります。いまの北陸新幹線は E7 系・W7 系ですが、このリポジトリに車両がないので、かつて「あさま」で走った E2 系 N 編成（8 両）が、いまの列車の名前と停車駅で走ります。

| 列車 | 区間 | 停まる駅 |
| --- | --- | --- |
| かがやき（7 本） | 高崎〜敦賀 | 長野・富山・金沢・福井 |
| はくたか（6 本） | 高崎〜敦賀 | 安中榛名・佐久平・上田のほかのすべて |
| あさま（2 本） | 高崎〜長野 | 各駅（長野で折り返し） |
| つるぎ（3 本） | 富山〜敦賀 | 各駅、または小松・越前たけふを通過（富山で折り返し） |

E2 系の最高速度は、上越新幹線では 240 km/h、北陸新幹線では 260 km/h です。

### 切り替えと性能

- 運転画面の「乗る列車」で乗り換え、「塗装」「両数」で切り替えます。
- 全体マップ（`M`）の列車の一覧には、列車名の下に使用車両と両数が出ます。E1 系・E4 系の列車名には「Max」が付きます（Maxとき・Maxたにがわ）。
- E2 系は塗装と両数が組になっていて、片方を替えるともう片方も替わります。
- 性能の値は `site/sim/js/vehicles.js` に **[公]**（公表値）と **[推]**（推定値）を分けて書いています。
- E1 系は、質量・出力・起動加速度と常用ブレーキは公表値、非常ブレーキと走行抵抗は推定値です。走行音は GTO サイリスタの音を再現していません。
- E5 系・E6 系は、この路線の定期列車としてではなく、走らせて楽しむために入れています。質量・出力・起動加速度は公表値、減速度と走行抵抗は推定値です。最高速度は 320 km/h ですが、線路の制限速度までしか出しません。
- 115 系の 6 両は、同じ 3 両編成を 2 本つないだものです。車番は 2 本とも同じです。

## 操作

| キー | 動作 |
| --- | --- |
| `W` / `S` | 力行側 / ブレーキ側へ 1 段 |
| `X` / `Space` | 切 / 非常ブレーキ |
| `T` | 自動運転の入・切 |
| `D` / `R` / `H` | 戸 / 折り返し / 警笛 |
| `Q` | 前方の分岐を切り替える |
| `1`〜`5` | カメラ（運転台・追跡・沿線・客室・自由） |
| `M` / `N` / `V` | 全体マップ / ミニマップ / 音 |
| `B` | 運転と線路の編集を切り替える |

## 容量

リポジトリのファイルは約 951 MB、公開するサイトは約 915 MB です（GitHub Pages の上限は 1 GB。1 MB = 100 万バイト）。

| 内容 | 場所 | 大きさ |
| --- | --- | ---: |
| E4 系（2 塗装 × 8・16 両、詳細版と軽量版） | `models/e4/game` | 175.2 MB |
| 駅・高架橋・街並み（駅 53.4、街並み 30.7、高架橋など 29.9） | `models/joetsu/game` | 114.0 MB |
| 北陸新幹線の 18 駅 | `models/hokuriku/game` | 57.6 MB |
| E1 系（2 塗装 × 12 両、詳細版と軽量版） | `models/e1/game` | 109.5 MB |
| E2 系（N 編成 8 両・J 編成 10 両、詳細版と軽量版） | `models/e2/game` | 102.1 MB |
| E5 系（10 両、詳細版と軽量版） | `models/e5/game` | 45.7 MB |
| E6 系（7 両、詳細版と軽量版） | `models/e6/game` | 39.6 MB |
| 115 系（4 塗装、詳細版と軽量版） | `models/ec115/game` | 86.1 MB |
| 沿線の空中写真 | `site/sim/routes/joetsu/photo` | 43.4 MB |
| 地形（標高・土地利用） | `site/sim/routes/joetsu/land` | 18.9 MB |
| 北陸新幹線の空中写真 / 地形 | `site/sim/routes/hokuriku/photo`・`land` | 63.2 / 33.0 MB |
| 線路・設備・建物・樹木の部品 | `models/{track,wayside,building,tree}/game` | 10.3 MB |
| 空（HDRI） | `models/shared/hdri` | 5.5 MB |
| 地図・建物の輪郭・線形など | `site/sim/routes/` のほか | 9.3 MB |
| プログラムと地面の画像 | `site/sim/js`・`assets` | 1.2 MB |
| Blender で作り直すための素材とスクリプト（サイトには載らない） | `models/*/textures`・`blender`・`tools` | 約 30 MB |

車両は、塗装・両数ごとに編成全体の形を別々のファイルに持つので大きくなっています。地形・写真・建物と詳細版の車両は、近くに来たものだけを順に読みます。

## 構成

| 場所 | 内容 |
| --- | --- |
| `site/sim/` | シミュレーター本体（`js/`）と路線データ（`routes/joetsu/`・`routes/hokuriku/`） |
| `site/catalog.json` | 車両・部品の表示名と塗装名 |
| `models/<id>/game/` | GLB。`<id>_<種類>.glb` が詳細版、`_lod1` が軽量版 |
| `models/<id>/REFERENCES.md` | 資料・測り方・推定した値 |
| `blender/<id>/` | GLB を作る Blender のスクリプト（`pip install bpy`、`python3 blender/<id>/export.py`） |
| `tools/joetsu/` | 路線・地形・写真のデータを作るスクリプト（約 1.2 GB を取得します） |
| `tools/hokuriku/` | 北陸新幹線のデータを作るスクリプト。共通の処理は `tools/joetsu/` のものを使う |
| `tests/sim/` | 走行計算と路線データのテスト |

編集用の `.blend` は `.gitignore` に入れています。`export.py` で作り直せます。

路線データを作り直すとき:

```bash
pip install numpy scipy pillow pyproj shapely rasterio mapbox-vector-tile
```

```bash
python3 tools/joetsu/fetch.py && python3 tools/joetsu/route.py
```

```bash
python3 tools/joetsu/land.py tone && python3 tools/joetsu/land.py photo && python3 tools/joetsu/land.py far && python3 tools/joetsu/land.py near && python3 tools/joetsu/land.py index
```

```bash
python3 tools/joetsu/town.py && python3 tools/joetsu/city.py && python3 tools/joetsu/map.py
```

```bash
node tools/joetsu/viaducts.mjs
```

北陸新幹線（駅のモデルは、`scene.py far` のあとに作ります）:

```bash
pip install osmium && python3 tools/hokuriku/fetch.py && python3 tools/hokuriku/plane.py && python3 tools/hokuriku/vertical.py && python3 tools/hokuriku/route.py
```

```bash
python3 tools/hokuriku/scene.py tone && python3 tools/hokuriku/scene.py photo && python3 tools/hokuriku/scene.py far index && python3 tools/hokuriku/scene.py near
```

```bash
python3 tools/hokuriku/homes.py && python3 tools/hokuriku/atlas.py && node tools/joetsu/viaducts.mjs hokuriku
```

```bash
python3 blender/hokuriku/export.py
```

## 出典

- 地形・写真: 国土地理院（基盤地図情報・地理院タイル）を加工
- 線路・建物: © OpenStreetMap contributors (ODbL)
- 土地利用: © ESA WorldCover 2021 (CC BY 4.0)
- 空の HDRI と地面のテクスチャ: [Poly Haven](https://polyhaven.com/)（CC0）
