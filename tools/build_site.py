#!/usr/bin/env python3
"""GitHub Pages 用に、シミュレーターを組み立てます。

- `site/` の静的ファイルを出力先にコピーします。
- `models/<id>/game/*.glb` を集めて `models/<id>/` に置き、一覧を `models.json` に書きます。
  `<id>_<種類>.glb` が詳細版、`<id>_<種類>_lod1.glb` が軽量版です。
- 表示名・塗装名は `site/catalog.json` で決めます。

使い方:
    python3 tools/build_site.py --out _site
    python3 -m http.server -d _site
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
GLB_RE = re.compile(r"^models/([^/]+)/game/([^/]+)\.glb$")
LOD1_SUFFIX = "_lod1"
# site/ のうち出力しないファイル
SITE_EXCLUDE = {"catalog.json"}
# GitHub Pages のサイトの大きさの上限
SITE_LIMIT = 1_000_000_000


def build(out: Path) -> dict:
    catalog = json.loads((SITE / "catalog.json").read_text(encoding="utf-8"))
    files: dict[str, dict[str, Path]] = {}  # id -> ファイル名 -> パス
    for p in sorted((ROOT / "models").glob("*/game/*.glb")):
        m = GLB_RE.match(p.relative_to(ROOT).as_posix())
        files.setdefault(m[1], {})[m[2]] = p

    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(SITE, out, ignore=lambda d, names: [n for n in names if Path(d) == SITE and n in SITE_EXCLUDE])

    models = []
    for meta in catalog["models"]:
        model = meta["id"]
        own = files.get(model)
        if not own:
            raise SystemExit(f"models/{model}/game/ に GLB がありません")
        names = {v["key"]: v for v in meta.get("variants", [])}
        keyed = {s.removeprefix(model + "_"): s for s in own if not s.endswith(LOD1_SUFFIX)}
        variants = []
        for key in [k for k in names if k in keyed] + sorted(k for k in keyed if k not in names):
            v = {"key": key, "name": names.get(key, {}).get("name", key)}
            if names.get(key, {}).get("layout"):
                v["layout"] = names[key]["layout"]
            for lod, stem in (("full", keyed[key]), ("lite", keyed[key] + LOD1_SUFFIX)):
                if stem in own:
                    url = f"models/{model}/{stem}.glb"
                    (out / url).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(own[stem], out / url)
                    v[lod] = {"url": url, "bytes": own[stem].stat().st_size}
            variants.append(v)
        models.append({"id": model, "name": meta.get("name", model), "variants": variants})

    hdr = ROOT / catalog["environment"]
    (out / "assets").mkdir(exist_ok=True)
    shutil.copyfile(hdr, out / "assets" / hdr.name)
    data = {"title": catalog.get("title"), "environment": f"assets/{hdr.name}", "models": models}
    (out / "models.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return data


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "_site", help="出力先（既存の中身は消します）")
    args = ap.parse_args()

    data = build(args.out.resolve())
    total = 0
    for m in data["models"]:
        size = sum(f["bytes"] for v in m["variants"] for f in (v.get("full"), v.get("lite")) if f)
        total += size
        print(f"{m['id']:<10} {len(m['variants']):>3} 種  {size / 1e6:7.1f} MB")
    site = sum(p.stat().st_size for p in args.out.rglob("*") if p.is_file())
    print(f"モデル {total / 1e6:.1f} MB、サイト全体 {site / 1e6:.1f} MB -> {args.out}")
    if site > SITE_LIMIT:
        head = "::warning title=サイトの大きさ::" if os.environ.get("GITHUB_ACTIONS") else "警告: "
        print(f"{head}サイト全体が {site / 1e6:.0f} MB で、GitHub Pages の上限（{SITE_LIMIT / 1e6:.0f} MB）を超えています")
    return 0


if __name__ == "__main__":
    sys.exit(main())
