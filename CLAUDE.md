# このリポジトリでの作業ルール

[Gerupamasini/Train-](https://github.com/Gerupamasini/Train-) のルールのうち、ここに関係するものです。

## 3D モデルの作り方（ユーザーの指示がないかぎり変えない）

- 形は `blender/<id>/` の Python スクリプトで組み立てる（`pip install bpy`、Blender 5.x / Python 3.13）。画面での手作業、Blender MCP の対話操作、AI 生成では作らない。
- 共通の処理は `blender/lib/` を使う。
- `python3 blender/<id>/export.py` で `models/<id>/game/` に書き出す。`<id>_<塗装>.glb` が詳細版、`<id>_<塗装>_lod1.glb` が軽量版。
- 表示名・塗装名は `site/catalog.json`、性能・台車・運転台の位置は `site/sim/js/vehicles.js` に書く。推定値には [推] を付ける。

## 確認

```bash
node --test tests/sim/*.test.mjs
```

```bash
python3 tools/build_site.py --out _site
```

## Windows

- 準備・起動・バックアップの手順は `docs/windows.md`。`python3` は `python` と読み替える。
- スクリプトは Windows でも動くように書く: 文字の読み書きには `encoding="utf-8"` を付ける。画像に描く文字の書体は `blender/lib/fonts.py` を使う。`multiprocessing` では親の変数が子に引き継がれない。
