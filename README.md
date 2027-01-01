# 上越新幹線シミュレーター

上越新幹線の列車が走る東京〜新潟の全線（300.8 km。東京〜大宮は東北新幹線の線路）とガーラ湯沢支線、越後湯沢〜浦佐で並んで走る上越線を、ブラウザで運転できるシミュレーターです。
[Gerupamasini/Train-](https://github.com/Gerupamasini/Train-) から、上越新幹線に関係するものだけを移しました。

| | |
| --- | --- |
| ![東京駅](models/joetsu/renders/sim_tokyo.jpg) | ![上野駅の地下ホーム](models/joetsu/renders/sim_ueno.jpg) |
| ![全体マップ](models/joetsu/renders/sim_map.jpg) | ![大宮駅](models/joetsu/renders/sim_omiya.jpg) |
| ![長岡駅](models/joetsu/renders/sim_nagaoka.jpg) | ![新潟駅](models/joetsu/renders/sim_niigata.jpg) |
| ![防音壁を嵩上げした高架橋（熊谷付近）](models/joetsu/renders/sim_viaduct.jpg) | ![赤谷川橋梁](models/joetsu/renders/sim_akaya.jpg) |

## 動かす

Python 3 だけで動きます（three.js は `site/sim/vendor/three/` に同梱しています）。

```bash
python3 tools/serve.py
```

http://localhost:8000/ を開きます。`--lan` を付けると、同じ Wi-Fi のスマホからも開けます。

Windows の PC だけで開発するときの準備、車両の作り直し、バックアップは [docs/windows.md](docs/windows.md) にまとめています。

GitHub Pages で公開するときは、リポジトリの Settings → Pages → Source を「GitHub Actions」にします。既定ブランチへの push のたびに `.github/workflows/pages.yml` がテストと公開をします。

テスト（Node.js 22）:

```bash
node --test tests/sim/*.test.mjs
```

## 列車

| 形式 | 両数 | 塗装 | 走る線路 |
| --- | --- | --- | --- |
| E4 系「Max」 | 8・16 | 朱鷺色の帯、山吹色の帯 | 新幹線（はじめに 10 本） |
| E1 系「Max」 | 12 | 朱鷺色の帯（M4 編成）、登場時のピーコックグリーンの帯（M1 編成） | 新幹線（はじめに 1 本、新潟発のとき） |
| 200 系 | F 編成 12、K 編成 10 | 国鉄色（クリームと緑 14 号、F3 編成）、更新車（飛雲ホワイトと紫苑ブルー、K43 編成） | 新幹線（はじめに 1 本、新潟発のとき） |
| E2 系 0 番台 | N 編成 8、J 編成 10 | N 編成は真紅の帯、J 編成はつつじピンクの帯 | 新幹線（はじめに 6 本） |
| E5 系 | 10 | 常盤グリーン・飛雲ホワイト（U 編成） | 新幹線（はじめに 1 本、臨時） |
| E6 系 | 7 | 茜色・飛雲ホワイト（Z 編成） | 新幹線（はじめに 1 本、臨時） |
| 115 系 1000 番台 | 3・6 | 1 次・2 次・3 次新潟色、懐かしの新潟色 | 上越線 越後湯沢〜浦佐（はじめに 1 本、普通） |
| E129 系 | A 編成 2、B 編成 4 | 黄色と朱鷺色の帯 | 上越線 越後湯沢〜浦佐（はじめに 1 本、普通） |

- 運転画面の「乗る列車」で乗り換え、「塗装」「両数」で切り替えます。
- 全体マップ（`M`）の列車の一覧には、列車名の下に使用車両と両数が出ます。E1 系・E4 系の列車名には「Max」が付きます（Maxとき・Maxたにがわ）。
- 路線と列車はブラウザに保存されます。あとから加わった形式の列車は、保存した路線を開いたときに 1 度だけ自動で足されます（撤去すれば、そのあとは出ません）。
- 200 系・E2 系・E129 系は塗装（編成の種類）と両数が組になっていて、片方を替えるともう片方も替わります。
- 性能の値は `site/sim/js/vehicles.js` に **[公]**（公表値）と **[推]**（推定値）を分けて書いています。
- E1 系は、質量・出力・起動加速度と常用ブレーキは公表値、非常ブレーキと走行抵抗は推定値です。走行音は GTO サイリスタの音を再現していません。
- 200 系は、質量・出力・起動加速度と 70 km/h までのブレーキは公表値、それより上のブレーキと走行抵抗は推定値です。走行音は共通の音で、直流電動機の音は再現していません。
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

リポジトリのファイルは約 1,003 MB、公開するサイトは約 953 MB です（GitHub Pages の上限は 1 GB。1 MB = 100 万バイト）。上限までの残りは約 47 MB です。

| 内容 | 場所 | 大きさ |
| --- | --- | ---: |
| E4 系（2 塗装 × 8・16 両、詳細版と軽量版） | `models/e4/game` | 175.2 MB |
| 駅・高架橋・街並み（駅 69.4、街並み 30.7、高架橋など 29.9） | `models/joetsu/game` | 130.0 MB |
| 200 系（F 編成 12 両・K 編成 10 両、詳細版と軽量版） | `models/s200/game` | 113.7 MB |
| E1 系（2 塗装 × 12 両、詳細版と軽量版） | `models/e1/game` | 109.5 MB |
| E2 系（N 編成 8 両・J 編成 10 両、詳細版と軽量版） | `models/e2/game` | 102.1 MB |
| E5 系（10 両、詳細版と軽量版） | `models/e5/game` | 45.7 MB |
| E6 系（7 両、詳細版と軽量版） | `models/e6/game` | 39.6 MB |
| 115 系（4 塗装、詳細版と軽量版） | `models/ec115/game` | 86.1 MB |
| E129 系（A 編成 2 両・B 編成 4 両、詳細版と軽量版） | `models/e129/game` | 54.5 MB |
| 沿線の空中写真 | `site/sim/routes/joetsu/photo` | 51.4 MB |
| 地形（標高・土地利用） | `site/sim/routes/joetsu/land` | 20.8 MB |
| 線路・設備・建物・樹木の部品 | `models/{track,wayside,building,tree}/game` | 10.3 MB |
| 空（HDRI） | `models/shared/hdri` | 5.5 MB |
| 地図・建物の輪郭・線形など | `site/sim/routes/joetsu` のほか | 5.2 MB |
| プログラムと地面の画像、three.js | `site/sim/js`・`assets`・`vendor` | 3.6 MB |
| Blender で作り直すための素材とスクリプト（サイトには載らない） | `models/*/textures`・`blender`・`tools` | 約 46 MB |

車両は、塗装・両数ごとに編成全体の形を別々のファイルに持つので大きくなっています。地形・写真・建物と詳細版の車両は、近くに来たものだけを順に読みます。

## 構成

| 場所 | 内容 |
| --- | --- |
| `site/sim/` | シミュレーター本体（`js/`）と路線データ（`routes/joetsu/`） |
| `site/catalog.json` | 車両・部品の表示名と塗装名 |
| `models/<id>/game/` | GLB。`<id>_<種類>.glb` が詳細版、`_lod1` が軽量版 |
| `models/<id>/REFERENCES.md` | 資料・測り方・推定した値 |
| `blender/<id>/` | GLB を作る Blender のスクリプト（`pip install bpy`、`python3 blender/<id>/export.py`） |
| `tools/joetsu/` | 路線・地形・写真のデータを作るスクリプト（約 1.2 GB を取得します） |
| `tests/sim/` | 走行計算と路線データのテスト |

編集用の `.blend` は `.gitignore` に入れています。`export.py` で作り直せます。

路線データを作り直すとき:

```bash
pip install numpy scipy pillow pyproj shapely rasterio mapbox-vector-tile
```

```bash
python3 tools/joetsu/fetch.py && python3 tools/joetsu/route.py && python3 tools/joetsu/tokyo.py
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

## 出典

- 地形・写真: 国土地理院（基盤地図情報・地理院タイル）を加工
- 線路・建物: © OpenStreetMap contributors (ODbL)
- 土地利用: © ESA WorldCover 2021 (CC BY 4.0)
- 空の HDRI と地面のテクスチャ: [Poly Haven](https://polyhaven.com/)（CC0）
